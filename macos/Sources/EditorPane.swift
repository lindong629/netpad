import AppKit
import CoreFoundation

final class ThemedContainerView: NSView {
    var onAppearanceChange: (() -> Void)?
    var onLayout: (() -> Void)?
    override func viewDidChangeEffectiveAppearance() {
        super.viewDidChangeEffectiveAppearance()
        onAppearanceChange?()
    }
    override func layout() {
        super.layout()
        onLayout?()
    }
    override func viewDidMoveToWindow() {
        super.viewDidMoveToWindow()
        DispatchQueue.main.async { [weak self] in self?.onLayout?() }
    }
}

/// 一个标签页的编辑器，包含 NSTextView、行号尺与文件状态。
final class EditorPane: NSObject, NSTextViewDelegate {
    let container = ThemedContainerView()
    let scrollView: NSScrollView
    let textView: CodeTextView
    let ruler: LineNumberRulerView
    private let highlighter = SyntaxHighlighter()
    private var highlightWork: DispatchWorkItem?
    private var isLoading = false

    var url: URL?
    private var savedText = ""
    var encoding: String.Encoding = .utf8
    var encodingName = "UTF-8"
    var lineEnding = "\n"
    var language: Language = .text
    var isDirty = false {
        didSet { if oldValue != isDirty { onStateChange?() } }
    }
    var onStateChange: (() -> Void)?
    var onSelectionChange: (() -> Void)?
    var onDropFiles: (([URL]) -> Void)?
    var onContextMenuExtra: (() -> [NSMenuItem])?
    var tabWidth = 4
    var showLineNumbers = true {
        didSet {
            scrollView.hasVerticalRuler = false
            scrollView.rulersVisible = false
            ruler.isHidden = !showLineNumbers
            fitTextView()
            ruler.needsDisplay = true
        }
    }
    var wrapLines = true {
        didSet { applyWrap() }
    }

    var displayName: String { url?.lastPathComponent ?? "未命名" }
    var theme: EditorTheme { textView.theme }

    override init() {
        let factory = NSTextView.scrollableTextView()
        scrollView = factory
        let base = factory.documentView as? NSTextView
        textView = CodeTextView(frame: base?.frame ?? NSRect(x: 0, y: 0, width: 1000, height: 700))
        ruler = LineNumberRulerView(codeView: textView, scrollView: scrollView)
        super.init()
        factory.documentView = textView
        setupView()
    }

    private func setupView() {
        container.translatesAutoresizingMaskIntoConstraints = true
        container.autoresizingMask = [.width, .height]
        container.frame = NSRect(x: 0, y: 0, width: 1000, height: 700)
        container.onAppearanceChange = { [weak self] in self?.applyTheme() }
        container.onLayout = { [weak self] in self?.fitTextView() }

        scrollView.translatesAutoresizingMaskIntoConstraints = true
        scrollView.autoresizingMask = [.width, .height]
        scrollView.frame = NSRect(x: 48, y: 0, width: container.bounds.width - 48, height: container.bounds.height)

        textView.delegate = self
        textView.tabWidth = CGFloat(tabWidth)
        textView.minSize = NSSize(width: 0, height: 0)
        textView.maxSize = NSSize(width: CGFloat.greatestFiniteMagnitude, height: CGFloat.greatestFiniteMagnitude)
        textView.isVerticallyResizable = true
        textView.isHorizontallyResizable = false
        textView.autoresizingMask = [.width]
        textView.textContainer?.containerSize = NSSize(width: 0, height: CGFloat.greatestFiniteMagnitude)
        textView.textContainer?.widthTracksTextView = true

        scrollView.hasVerticalRuler = false
        scrollView.rulersVisible = false
        ruler.frame = NSRect(x: 0, y: 0, width: 48, height: container.bounds.height)
        ruler.autoresizingMask = [.height]
        ruler.theme = theme
        ruler.codeView = textView

        container.addSubview(scrollView)
        container.addSubview(ruler)
        container.layoutSubtreeIfNeeded()
        scrollView.documentView = textView
        scrollView.hasVerticalRuler = false
        scrollView.verticalRulerView = nil
        for sub in scrollView.subviews where sub is NSRulerView {
            sub.removeFromSuperview()
        }
        scrollView.tile()
        textView.needsDisplay = true

        textView.onTextChange = { [weak self] in self?.textChanged() }
        textView.onSelectionChange = { [weak self] in
            self?.ruler.needsDisplay = true
            self?.onSelectionChange?()
        }
        textView.onScroll = { [weak self] in self?.ruler.needsDisplay = true }
        textView.onDropFiles = { [weak self] urls in self?.onDropFiles?(urls) }
        textView.contextMenuExtra = { [weak self] in self?.onContextMenuExtra?() ?? [] }
        NotificationCenter.default.addObserver(
            self, selector: #selector(scrollChanged),
            name: NSView.boundsDidChangeNotification, object: scrollView.contentView
        )
        scrollView.contentView.postsBoundsChangedNotifications = true
        applyTheme()
        setLanguage(.text, force: true)
        fitTextView()
    }

    private func fitTextView() {
        let gutterWidth: CGFloat = showLineNumbers ? 48 : 0
        ruler.frame = NSRect(x: 0, y: 0, width: gutterWidth, height: container.bounds.height)
        scrollView.frame = NSRect(x: gutterWidth, y: 0, width: max(1, container.bounds.width - gutterWidth), height: container.bounds.height)
        let content = scrollView.contentSize.width > 1 ? scrollView.contentSize : scrollView.bounds.size
        guard content.width > 1 else { return }
        var frame = textView.frame
        frame.origin = .zero
        if wrapLines {
            frame.size.width = content.width
        } else {
            frame.size.width = max(content.width, textView.intrinsicContentSize.width)
        }
        frame.size.height = max(textView.frame.height, content.height)
        if frame != textView.frame { textView.frame = frame }
    }

    @objc private func scrollChanged() {
        ruler.needsDisplay = true
    }

    deinit {
        NotificationCenter.default.removeObserver(self)
        highlightWork?.cancel()
    }

    // MARK: - 主题 / 语言

    func applyTheme() {
        let theme = EditorTheme.forAppearance(container.effectiveAppearance)
        textView.theme = theme
        ruler.theme = theme
        scrollView.backgroundColor = theme.background
        scheduleHighlight(immediate: true)
        ruler.needsDisplay = true
    }

    func setLanguage(_ lang: Language, force: Bool = false) {
        if !force && language == lang { return }
        language = lang
        scheduleHighlight(immediate: true)
        onStateChange?()
    }

    private func applyWrap() {
        fitTextView()
        textView.isHorizontallyResizable = !wrapLines
        textView.textContainer?.widthTracksTextView = wrapLines
        if wrapLines {
            textView.textContainer?.containerSize = NSSize(width: 0, height: CGFloat.greatestFiniteMagnitude)
            scrollView.hasHorizontalScroller = false
        } else {
            textView.textContainer?.containerSize = NSSize(width: CGFloat.greatestFiniteMagnitude, height: CGFloat.greatestFiniteMagnitude)
            scrollView.hasHorizontalScroller = true
        }
    }

    private func scheduleHighlight(immediate: Bool = false) {
        highlightWork?.cancel()
        guard (textView.string as NSString).length < 2_500_000 else { return }
        let work = DispatchWorkItem { [weak self] in
            guard let self else { return }
            self.ruler.needsDisplay = true
            self.highlighter.highlight(
                self.textView.textStorage!, language: self.language,
                theme: self.theme, tabWidth: self.tabWidth
            )
            self.textView.typingAttributes = [
                .font: self.theme.editorFont,
                .foregroundColor: self.theme.foreground
            ]
        }
        highlightWork = work
        if immediate {
            work.perform()
        } else {
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.12, execute: work)
        }
    }

    // MARK: - 文本变化

    private func textChanged() {
        guard !isLoading else { return }
        textView.rebuildLineIndex()
        isDirty = textView.string != savedText
        scheduleHighlight()
        ruler.needsDisplay = true
        onStateChange?()
    }

    func textDidChange(_ notification: Notification) {
        textChanged()
    }

    func textViewDidChangeSelection(_ notification: Notification) {
        ruler.needsDisplay = true
        onSelectionChange?()
    }

    // MARK: - 文件读写

    func load(url: URL) throws {
        let data = try Data(contentsOf: url)
        let decoded = DocumentCodec.decode(data: data)
        isLoading = true
        self.url = url
        encoding = decoded.encoding
        encodingName = decoded.name
        lineEnding = DocumentCodec.detectLineEnding(decoded.text)
        let normalized = DocumentCodec.normalize(decoded.text)
        textView.string = normalized
        textView.rebuildLineIndex()
        language = Language.detect(url: url, text: normalized)
        textView.setSelectedRange(NSRange(location: 0, length: 0))
        scrollView.contentView.scroll(to: .zero)
        isLoading = false
        savedText = normalized
        isDirty = false
        if let st = textView.textStorage, st.length > 0 {
            st.addAttributes([
                .font: theme.editorFont,
                .foregroundColor: theme.foreground
            ], range: NSRange(location: 0, length: st.length))
        }
        setLanguage(language, force: true)
        textView.undoManager?.removeAllActions()
        onStateChange?()
        DispatchQueue.main.async { [weak self] in self?.fitTextView() }
    }

    func save(to url: URL) throws {
        self.url = url
        let output = textView.string.replacingOccurrences(of: "\n", with: lineEnding)
        let data = try DocumentCodec.encode(output, encoding: encoding)
        try data.write(to: url, options: .atomic)
        savedText = textView.string
        isDirty = false
        onStateChange?()
    }

    func makeEmpty() {
        isLoading = true
        textView.string = ""
        textView.rebuildLineIndex()
        url = nil
        encoding = .utf8
        encodingName = "UTF-8"
        lineEnding = "\n"
        language = .text
        isDirty = false
        isLoading = false
        setLanguage(.text, force: true)
        textView.undoManager?.removeAllActions()
    }

    // MARK: - 选区与行

    var selectedRanges: [NSRange] {
        textView.logicalRanges
    }

    func selectedOrAllRange() -> NSRange {
        let selection = textView.selectedRange()
        if selection.length > 0 { return selection }
        return NSRange(location: 0, length: (textView.string as NSString).length)
    }

    func selectedLineRange() -> NSRange {
        let selections = textView.logicalRanges
        let firstLocation = selections.map { $0.location }.min() ?? textView.selectedRange().location
        let lastLocation = selections.map { $0.length > 0 ? $0.location + $0.length - 1 : $0.location }.max() ?? firstLocation
        let first = textView.lineIndex.lineNumber(at: firstLocation) - 1
        let last = textView.lineIndex.lineNumber(at: max(lastLocation, firstLocation)) - 1
        let start = textView.lineRange(forLine: first)
        let endLine = textView.lineRange(forLine: last)
        var end = endLine.location + endLine.length
        if end < (textView.string as NSString).length { end += 1 }
        return NSRange(location: start.location, length: max(0, end - start.location))
    }

    func replace(_ range: NSRange, with text: String) {
        textView.insertText(text, replacementRange: range)
        textView.rebuildLineIndex()
        textChanged()
    }

    // MARK: - 大小写

    func convertCase(upper: Bool) {
        convertCase(mode: upper ? .upper : .lower)
    }

    enum CaseMode { case upper, lower, title, camel }

    func convertCase(mode: CaseMode) {
        var ranges = selectedRanges
        if ranges.isEmpty || ranges.allSatisfy({ $0.length == 0 }) {
            let line = selectedLineRange()
            if line.length > 0 {
                ranges = [NSRange(location: line.location, length: line.length)]
            }
        }
        guard !ranges.isEmpty else { return }
        let source = textView.string as NSString
        let replacements = ranges.map { range -> (NSRange, String) in
            let value = source.substring(with: range)
            let converted: String
            switch mode {
            case .upper: converted = value.uppercased()
            case .lower: converted = value.lowercased()
            case .title: converted = value.capitalized
            case .camel:
                let parts = value.trimmingCharacters(in: .whitespacesAndNewlines)
                    .components(separatedBy: CharacterSet(charactersIn: "_- ")).filter { !$0.isEmpty }
                converted = parts.isEmpty ? value : parts[0].lowercased() + parts.dropFirst().map { $0.capitalized }.joined()
            }
            return (range, converted)
        }
        applyReplacementTuples(replacements, selectResults: true)
    }

    private func applyReplacementTuples(_ edits: [(NSRange, String)], selectResults: Bool) {
        guard !edits.isEmpty else { return }
        let sorted = edits.sorted { $0.0.location < $1.0.location }
        let original = sorted
        var prefixDelta = 0
        var newRanges: [NSRange] = []
        textView.extraCursors.removeAll()
        textView.setSelectedRange(NSRange(location: 0, length: 0))
        for (range, text) in original.reversed() {
            textView.setSelectedRanges([NSValue(range: range)], affinity: .downstream, stillSelecting: false)
            textView.insertText(text, replacementRange: range)
        }
        for (range, text) in original {
            let newLocation = range.location + prefixDelta
            let length = (text as NSString).length
            newRanges.append(NSRange(location: newLocation, length: length))
            prefixDelta += length - range.length
        }
        if selectResults {
            textView.selectedRanges = newRanges.map { NSValue(range: $0) }
        } else {
            textView.setSelectedRange(NSRange(location: newRanges.last?.location ?? 0, length: 0))
        }
        textView.rebuildLineIndex()
        textChanged()
    }

    // MARK: - 行工具

    func duplicateLine() {
        let range = selectedLineRange()
        let text = (textView.string as NSString).substring(with: range)
        replace(NSRange(location: range.location, length: 0), with: text)
    }

    func deleteLine() {
        replace(selectedLineRange(), with: "")
    }

    func moveLine(up: Bool) {
        let full = textView.string as NSString
        let range = selectedLineRange()
        if up {
            guard range.location > 0 else { return }
            let previousLine = textView.lineIndex.lineNumber(at: range.location - 1) - 1
            let prevRange = textView.lineRange(forLine: previousLine)
            let current = full.substring(with: range)
            let prev = full.substring(with: prevRange)
            replace(NSRange(location: prevRange.location, length: range.location + range.length - prevRange.location), with: current + prev)
        } else {
            let end = range.location + range.length
            guard end < full.length else { return }
            let nextLine = textView.lineIndex.lineNumber(at: end) - 1
            let nextRange = textView.lineRange(forLine: nextLine)
            let current = full.substring(with: range)
            let next = full.substring(with: nextRange)
            replace(NSRange(location: range.location, length: nextRange.location + nextRange.length - range.location), with: next + current)
        }
    }

    func joinLines() {
        let full = textView.string as NSString
        let range = selectedLineRange()
        let value = full.substring(with: range)
            .replacingOccurrences(of: "\n", with: " ")
            .trimmingCharacters(in: .whitespaces)
        replace(range, with: value)
    }

    func sortLines(ascending: Bool) {
        let full = textView.string as NSString
        let range = selectedLineRange()
        var lines = full.substring(with: range).components(separatedBy: "\n")
        let trailing = lines.last == "" ? "\n" : ""
        if lines.last == "" { lines.removeLast() }
        lines.sort { ascending ? $0 < $1 : $0 > $1 }
        replace(range, with: lines.joined(separator: "\n") + trailing)
    }

    func removeDuplicateLines() {
        let full = textView.string as NSString
        let range = selectedLineRange()
        var lines = full.substring(with: range).components(separatedBy: "\n")
        let trailing = lines.last == "" ? "\n" : ""
        if lines.last == "" { lines.removeLast() }
        var seen = Set<String>()
        let unique = lines.filter { seen.insert($0).inserted }
        replace(range, with: unique.joined(separator: "\n") + trailing)
    }

    func removeEmptyLines() {
        let full = textView.string as NSString
        let range = selectedLineRange()
        var lines = full.substring(with: range).components(separatedBy: "\n")
        let trailing = lines.last == "" ? "\n" : ""
        if lines.last == "" { lines.removeLast() }
        let nonEmpty = lines.filter { !$0.trimmingCharacters(in: .whitespaces).isEmpty }
        replace(range, with: nonEmpty.joined(separator: "\n") + trailing)
    }

    func trimTrailingWhitespace() {
        let full = textView.string as NSString
        let range = selectedLineRange()
        let value = full.substring(with: range).components(separatedBy: "\n")
            .map { $0.replacingOccurrences(of: "\\s+$", with: "", options: .regularExpression) }
            .joined(separator: "\n")
        replace(range, with: value)
    }

    func addLineNumbers(start: Int, padding: Int) {
        let full = textView.string as NSString
        let range = selectedLineRange()
        var lines = full.substring(with: range).components(separatedBy: "\n")
        let trailing = lines.last == "" ? "\n" : ""
        if lines.last == "" { lines.removeLast() }
        let numbered = lines.enumerated().map { index, line in
            let number = String(start + index)
            return String(repeating: "0", count: max(0, padding - number.count)) + number + "  " + line
        }
        replace(range, with: numbered.joined(separator: "\n") + trailing)
    }

    func addAffix(prefix: String, suffix: String) {
        let full = textView.string as NSString
        let range = selectedLineRange()
        var lines = full.substring(with: range).components(separatedBy: "\n")
        let trailing = lines.last == "" ? "\n" : ""
        if lines.last == "" { lines.removeLast() }
        lines = lines.map { prefix + $0 + suffix }
        replace(range, with: lines.joined(separator: "\n") + trailing)
    }

    func appendToLines(_ suffix: String, addSpace: Bool) -> Int {
        guard !suffix.isEmpty else { return 0 }
        let full = textView.string as NSString
        let range = selectedLineRange()
        var lines = full.substring(with: range).components(separatedBy: "\n")
        let trailing = lines.last == "" ? "\n" : ""
        if lines.last == "" { lines.removeLast() }
        var count = 0
        let updated = lines.map { line -> String in
            if line.trimmingCharacters(in: .whitespaces).isEmpty { return line }
            count += 1
            let separator = (!addSpace || line.isEmpty || line.hasSuffix(" ") || line.hasSuffix("\t")) ? "" : " "
            return line + separator + suffix
        }
        replace(range, with: updated.joined(separator: "\n") + trailing)
        return count
    }

    func filterLines(keyword: String, invert: Bool = false, regex: Bool = false) {
        guard !keyword.isEmpty else { return }
        let full = textView.string as NSString
        let range = selectedLineRange()
        var lines = full.substring(with: range).components(separatedBy: "\n")
        let trailing = lines.last == "" ? "\n" : ""
        if lines.last == "" { lines.removeLast() }
        let pattern = regex ? try? NSRegularExpression(pattern: keyword) : nil
        let kept = lines.filter { line in
            let hit: Bool
            if let pattern { hit = pattern.firstMatch(in: line, range: NSRange(location: 0, length: (line as NSString).length)) != nil }
            else { hit = line.range(of: keyword, options: .caseInsensitive) != nil }
            return hit != invert
        }
        replace(range, with: kept.joined(separator: "\n") + trailing)
    }

    func stripLeadingWhitespace() {
        let full = textView.string as NSString
        let range = selectedLineRange()
        let lines = full.substring(with: range).components(separatedBy: "\n")
        replace(range, with: lines.map { $0.replacingOccurrences(of: "^\\s+", with: "", options: .regularExpression) }.joined(separator: "\n"))
    }

    func reverseLines() {
        let full = textView.string as NSString
        let range = selectedLineRange()
        var lines = full.substring(with: range).components(separatedBy: "\n")
        let trailing = lines.last == "" ? "\n" : ""
        if lines.last == "" { lines.removeLast() }
        replace(range, with: lines.reversed().joined(separator: "\n") + trailing)
    }

    func tabsToSpaces(width: Int) {
        let text = textView.string
        guard text.contains("\t") else { return }
        let space = String(repeating: " ", count: max(1, width))
        replace(NSRange(location: 0, length: (text as NSString).length), with: text.replacingOccurrences(of: "\t", with: space))
    }

    func spacesToTabs(width: Int) {
        let text = textView.string
        guard !text.contains("\t"), text.contains(" ") else { return }
        let width = max(1, width)
        let lines = text.components(separatedBy: "\n").map { line -> String in
            let leading = String(line.prefix { $0 == " " })
            let tabs = String(repeating: "\t", count: leading.count / width)
            let rest = String(repeating: " ", count: leading.count % width)
            return tabs + rest + line.dropFirst(leading.count)
        }
        replace(NSRange(location: 0, length: (text as NSString).length), with: lines.joined(separator: "\n"))
    }

    // MARK: - 列操作

    func columnInsert(_ text: String) {
        let ranges = selectedRanges
        guard ranges.count > 1 else { return }
        let edits = ranges.map { (NSRange(location: $0.location, length: 0), text) }
        applyReplacementTuples(edits, selectResults: false)
    }

    func columnDelete() {
        let ranges = selectedRanges
        guard ranges.count > 1, ranges.contains(where: { $0.length > 0 }) else { return }
        let edits = ranges.map { ($0, "") }
        applyReplacementTuples(edits, selectResults: false)
    }

    func columnFill(_ text: String) {
        let ranges = selectedRanges
        guard ranges.count > 1, ranges.contains(where: { $0.length > 0 }) else { return }
        let edits = ranges.map { ($0, text) }
        applyReplacementTuples(edits, selectResults: false)
    }

    func toggleComment() {
        let full = textView.string as NSString
        let range = selectedLineRange()
        var lines = full.substring(with: range).components(separatedBy: "\n")
        let trailing = lines.last == "" ? "\n" : ""
        if lines.last == "" { lines.removeLast() }
        let token: String
        if language == .network {
            token = lines.contains { $0.trimmingCharacters(in: .whitespaces).hasPrefix("!") } ? "!" : "#"
        } else {
            token = language.commentToken
        }
        let nonEmpty = lines.filter { !$0.trimmingCharacters(in: .whitespaces).isEmpty }
        let allCommented = !nonEmpty.isEmpty && nonEmpty.allSatisfy {
            $0.trimmingCharacters(in: .whitespaces).hasPrefix(token)
        }
        if allCommented {
            lines = lines.map { line in
                guard let r = line.range(of: "^\\s*\\(NSRegularExpression.escapedPattern(for: token))\\s*", options: .regularExpression) else { return line }
                return line.replacingCharacters(in: r, with: "")
            }
        } else {
            lines = lines.map { line in
                guard !line.isEmpty else { return line }
                let indent = line.prefix { $0 == " " || $0 == "\t" }
                return indent + token + " " + line.dropFirst(indent.count)
            }
        }
        replace(range, with: lines.joined(separator: "\n") + trailing)
    }

    func alignEquals() {
        let full = textView.string as NSString
        let range = selectedLineRange()
        var lines = full.substring(with: range).components(separatedBy: "\n")
        let trailing = lines.last == "" ? "\n" : ""
        if lines.last == "" { lines.removeLast() }
        let parsed = lines.map { line -> (String, String, String) in
            guard let r = line.range(of: "=") else { return (line, "", "") }
            let left = String(line[..<r.lowerBound]).trimmingCharacters(in: .whitespaces)
            let right = String(line[r.upperBound...]).trimmingCharacters(in: .whitespaces)
            return (left, "=", right)
        }
        let width = parsed.map { $0.0.count }.max() ?? 0
        let rebuilt = parsed.map { item -> String in
            if item.1.isEmpty { return item.0 }
            return item.0.padding(toLength: width, withPad: " ", startingAt: 0) + " = " + item.2
        }
        replace(range, with: rebuilt.joined(separator: "\n") + trailing)
    }

    func copyColumn() {
        let ranges = selectedRanges
        guard ranges.count > 1 else {
            textView.copy(nil)
            return
        }
        let source = textView.string as NSString
        let value = ranges.map { source.substring(with: $0) }.joined(separator: "\n")
        let pasteboard = NSPasteboard.general
        pasteboard.clearContents()
        pasteboard.setString(value, forType: .string)
    }

    func convertToMultiCursor() {
        let ranges = selectedRanges
        guard !ranges.isEmpty else { return }
        textView.selectedRanges = ranges.map { NSValue(range: NSRange(location: $0.location, length: 0)) }
        onSelectionChange?()
    }

    // MARK: - 状态

    var caretLineColumn: (Int, Int) {
        let location = textView.selectedRange().location
        let line = textView.lineNumber(at: location) - 1
        let lineRange = textView.lineRange(forLine: line)
        return (line + 1, max(0, location - lineRange.location) + 1)
    }
}

enum DocumentCodec {
    static func decode(data: Data) -> (text: String, encoding: String.Encoding, name: String) {
        if data.starts(with: [0xEF, 0xBB, 0xBF]),
           let text = String(data: data.dropFirst(3), encoding: .utf8) {
            return (text, .utf8, "UTF-8 BOM")
        }
        if let text = String(data: data, encoding: .utf8) {
            return (text, .utf8, "UTF-8")
        }
        if let text = String(data: data, encoding: .utf16) {
            return (text, .utf16, "UTF-16")
        }
        let gb18030 = String.Encoding(rawValue: CFStringConvertEncodingToNSStringEncoding(CFStringEncoding(CFStringEncodings.GB_18030_2000.rawValue)))
        if let text = String(data: data, encoding: gb18030) {
            return (text, gb18030, "GB18030")
        }
        if let text = String(data: data, encoding: .isoLatin1) {
            return (text, .isoLatin1, "Latin-1")
        }
        return ("", .utf8, "UTF-8")
    }

    static func encode(_ text: String, encoding: String.Encoding) throws -> Data {
        guard let data = text.data(using: encoding) else {
            throw NSError(domain: "NetPad", code: 1, userInfo: [NSLocalizedDescriptionKey: "无法按当前编码保存"])
        }
        return data
    }

    static func detectLineEnding(_ text: String) -> String {
        if text.contains("\r\n") { return "\r\n" }
        if text.contains("\r") { return "\r" }
        return "\n"
    }

    static func normalize(_ text: String) -> String {
        text.replacingOccurrences(of: "\r\n", with: "\n").replacingOccurrences(of: "\r", with: "\n")
    }
}
