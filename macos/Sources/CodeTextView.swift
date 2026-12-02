import AppKit


/// 支持 Option 拖动矩形选区、多光标、按行粘贴的 NSTextView。
final class CodeTextView: NSTextView {
    var columnModeEnabled = false
    var tabWidth: CGFloat = 4
    var theme: EditorTheme = .light {
        didSet { applyTheme() }
    }
    var lineIndex = LineIndex(text: "")
    var onTextChange: (() -> Void)?
    var onSelectionChange: (() -> Void)?
    var onScroll: (() -> Void)?
    /// 拖入一批文件时一次性交给窗口处理，避免只打开第一个。
    var onDropFiles: (([URL]) -> Void)?
    /// 在系统默认右键菜单后追加 NetPad 专属项。
    var contextMenuExtra: (() -> [NSMenuItem])?

    private var rectAnchor: NSPoint?
    private var rectDragging = false
    private var rectMoved = false
    private var optionClick = false
    private var isApplyingMultiEdit = false
    /// 主光标若位于行尾之外的虚拟列，记录目标显示列。
    private var mainVirtualColumn: Int?
    /// 额外光标所在虚拟列（仅列块竖直选择/行尾点击时需要）。
    private var extraColumns: [Int: Int] = [:]
    /// 额外光标：AppKit 不允许保留多个零长度选区，故多光标位置由自己维护并绘制。
    var extraCursors: [Int] = [] {
        didSet { needsDisplay = true }
    }

    override init(frame frameRect: NSRect) {
        super.init(frame: frameRect)
        setup()
    }

    override init(frame frameRect: NSRect, textContainer container: NSTextContainer?) {
        super.init(frame: frameRect, textContainer: container)
        setup()
    }

    required init?(coder: NSCoder) {
        super.init(coder: coder)
        setup()
    }

    private func setup() {
        isRichText = false
        allowsUndo = true
        isEditable = true
        isSelectable = true
        usesFindPanel = false
        isAutomaticQuoteSubstitutionEnabled = false
        isAutomaticDashSubstitutionEnabled = false
        isAutomaticTextReplacementEnabled = false
        isAutomaticSpellingCorrectionEnabled = false
        isContinuousSpellCheckingEnabled = false
        smartInsertDeleteEnabled = false
        textContainerInset = NSSize(width: 6, height: 8)
        registerForDraggedTypes([.fileURL])
        insertionPointColor = .controlAccentColor
        font = theme.editorFont
        drawsBackground = true
        backgroundColor = theme.background
        textColor = theme.foreground
        typingAttributes = [
            .font: theme.editorFont,
            .foregroundColor: theme.foreground
        ]
    }

    override var acceptsFirstResponder: Bool { true }

    func applyTheme() {
        backgroundColor = theme.background
        textColor = theme.foreground
        insertionPointColor = theme.caret
        selectedTextAttributes = [
            .backgroundColor: theme.selection,
            .foregroundColor: theme.foreground
        ]
        typingAttributes = [
            .font: theme.editorFont,
            .foregroundColor: theme.foreground
        ]
        font = theme.editorFont
        needsDisplay = true
    }

    // MARK: - 行索引

    func rebuildLineIndex() {
        lineIndex = LineIndex(text: string)
        needsDisplay = true
    }

    func lineNumber(at location: Int) -> Int {
        lineIndex.lineNumber(at: location)
    }

    func lineRange(forLine line: Int) -> NSRange {
        lineIndex.lineRange(forLine: line)
    }

    // MARK: - 矩形选区

    override func mouseDown(with event: NSEvent) {
        window?.makeFirstResponder(self)
        let point = convert(event.locationInWindow, from: nil)
        let option = event.modifierFlags.contains(.option)
        if !columnModeEnabled && !option {
            clearMultiCarets()
        }
        if option || columnModeEnabled {
            rectAnchor = point
            rectDragging = true
            rectMoved = false
            optionClick = option && !columnModeEnabled
            onSelectionChange?()
            return
        }
        rectAnchor = nil
        rectDragging = false
        optionClick = false
        mainVirtualColumn = nil
        super.mouseDown(with: event)
    }

    override func mouseDragged(with event: NSEvent) {
        guard rectDragging, let anchor = rectAnchor else {
            super.mouseDragged(with: event)
            return
        }
        let current = convert(event.locationInWindow, from: nil)
        if abs(current.x - anchor.x) > 2 || abs(current.y - anchor.y) > 2 { rectMoved = true }
        if rectMoved { updateRectSelection(anchor: anchor, current: current) }
    }

    override func mouseUp(with event: NSEvent) {
        if rectDragging {
            let current = convert(event.locationInWindow, from: nil)
            rectDragging = false
            if !rectMoved {
                if optionClick {
                    addCaret(at: current)
                } else if columnModeEnabled {
                    setCaretAtColumn(point: current)
                }
            } else if let anchor = rectAnchor {
                updateRectSelection(anchor: anchor, current: current)
            }
            rectAnchor = nil
            rectMoved = false
            optionClick = false
            onSelectionChange?()
            return
        }
        super.mouseUp(with: event)
    }

    private func updateRectSelection(anchor: NSPoint, current: NSPoint) {
        let anchorIndex = characterIndexForInsertion(at: anchor)
        let currentIndex = characterIndexForInsertion(at: current)
        let firstLine = lineIndex.lineNumber(at: anchorIndex) - 1
        let lastLine = lineIndex.lineNumber(at: currentIndex) - 1
        let lowLine = min(firstLine, lastLine)
        let highLine = max(firstLine, lastLine)
        let startColumn = min(visualColumn(atX: anchor.x), visualColumn(atX: current.x))
        let endColumn = max(visualColumn(atX: anchor.x), visualColumn(atX: current.x))

        var ranges: [NSRange] = []
        var zeroColumns: [Int: Int] = [:]
        for line in lowLine...highLine {
            let lineRange = lineIndex.lineRange(forLine: line)
            let start = indexAndPad(forColumn: startColumn, lineRange: lineRange)
            let finish = indexAndPad(forColumn: endColumn, lineRange: lineRange)
            if endColumn > startColumn && finish.index > start.index {
                ranges.append(NSRange(location: start.index, length: finish.index - start.index))
            } else {
                ranges.append(NSRange(location: start.index, length: 0))
                if start.pad > 0 || endColumn > startColumn { zeroColumns[start.index] = startColumn }
            }
        }
        if !ranges.isEmpty {
            if ranges.allSatisfy({ $0.length == 0 }) {
                extraCursors = Array(ranges.dropFirst().map { $0.location })
                extraColumns = zeroColumns
                mainVirtualColumn = zeroColumns[ranges[0].location]
                super.setSelectedRanges([NSValue(range: ranges[0])], affinity: .downstream, stillSelecting: false)
            } else {
                extraCursors.removeAll()
                extraColumns.removeAll()
                mainVirtualColumn = nil
                super.setSelectedRanges(ranges.map { NSValue(range: $0) }, affinity: .downstream, stillSelecting: false)
            }
            scrollRangeToVisible(ranges.last ?? NSRange(location: currentIndex, length: 0))
            onSelectionChange?()
        }
    }

    // MARK: - 列坐标 / 虚拟光标

    private func charWidth() -> CGFloat {
        ("M" as NSString).size(withAttributes: [.font: font ?? theme.editorFont]).width
    }

    private func visualColumn(atX x: CGFloat) -> Int {
        let width = max(1, charWidth())
        return max(0, Int(round((x - textContainerOrigin.x) / width)))
    }

    /// 显示列 -> 字符下标；超出该行时返回行末与需要补齐的空格数。
    private func indexAndPad(forColumn column: Int, lineRange: NSRange) -> (index: Int, pad: Int) {
        let text = string as NSString
        let lineLength = max(0, lineRange.length)
        var visual = 0
        var offset = 0
        while offset < lineLength {
            if visual >= column { return (lineRange.location + offset, 0) }
            let ch = text.character(at: lineRange.location + offset)
            let step = ch == 9 ? max(1, Int(tabWidth) - (visual % max(1, Int(tabWidth)))) : 1
            visual += step
            offset += 1
        }
        return (lineRange.location + lineLength, max(0, column - visual))
    }

    private func setCaretAtColumn(point: NSPoint) {
        let index = characterIndexForInsertion(at: point)
        let line = lineIndex.lineNumber(at: index) - 1
        let lineRange = lineIndex.lineRange(forLine: line)
        let column = visualColumn(atX: point.x)
        let target = indexAndPad(forColumn: column, lineRange: lineRange)
        clearMultiCarets()
        mainVirtualColumn = target.pad > 0 ? column : nil
        super.setSelectedRange(NSRange(location: target.index, length: 0))
        onSelectionChange?()
    }

    private func addCaret(at point: NSPoint) {
        let index = characterIndexForInsertion(at: point)
        let line = lineIndex.lineNumber(at: index) - 1
        let lineRange = lineIndex.lineRange(forLine: line)
        let column = visualColumn(atX: point.x)
        let target = indexAndPad(forColumn: column, lineRange: lineRange)
        if target.index == selectedRange().location {
            // 主光标已经在该行末时，Option 点击空白区要停在点击列，而不是退回行末。
            if target.pad > 0 {
                mainVirtualColumn = column
                needsDisplay = true
            }
            return
        }
        if let existing = extraCursors.firstIndex(of: target.index) {
            if target.pad > 0 { extraColumns[extraCursors[existing]] = column }
            needsDisplay = true
            return
        }
        extraCursors.append(target.index)
        if target.pad > 0 { extraColumns[target.index] = column }
        mainVirtualColumn = nil
        needsDisplay = true
    }

    var logicalRanges: [NSRange] { activeSelections() }

    func clearMultiCarets() {
        extraCursors.removeAll()
        extraColumns.removeAll()
        mainVirtualColumn = nil
        needsDisplay = true
    }

    // MARK: - 多光标输入

    override func didChangeText() {
        super.didChangeText()
        onTextChange?()
    }

    override func insertText(_ insertString: Any) {
        guard selectedRanges.count > 1 || !extraCursors.isEmpty || mainVirtualColumn != nil else {
            super.insertText(insertString)
            return
        }
        let replacement: String
        if let attr = insertString as? NSAttributedString { replacement = attr.string }
        else if let string = insertString as? String { replacement = string }
        else { replacement = "\(insertString)" }
        applyToMultipleSelections(replacement)
    }

    override func insertText(_ insertString: Any, replacementRange: NSRange) {
        guard replacementRange.location == NSNotFound else {
            super.insertText(insertString, replacementRange: replacementRange)
            return
        }
        guard selectedRanges.count > 1 || !extraCursors.isEmpty || mainVirtualColumn != nil else {
            super.insertText(insertString, replacementRange: replacementRange)
            return
        }
        let replacement: String
        if let attr = insertString as? NSAttributedString {
            replacement = attr.string
        } else if let string = insertString as? String {
            replacement = string
        } else {
            replacement = "\(insertString)"
        }
        applyToMultipleSelections(replacement)
    }

    override func paste(_ sender: Any?) {
        guard selectedRanges.count > 1 || !extraCursors.isEmpty || mainVirtualColumn != nil else {
            super.paste(sender)
            return
        }
        let text = NSPasteboard.general.string(forType: .string) ?? ""
        let normalized = text.replacingOccurrences(of: "\r\n", with: "\n")
            .replacingOccurrences(of: "\r", with: "\n")
        var lines = normalized.components(separatedBy: "\n")
        if lines.last == "" { lines.removeLast() }
        guard !lines.isEmpty else { return }
        let selections = activeSelections()
        if lines.count == 1 || selections.count == 1 {
            applyToMultipleSelections(normalized.trimmingCharacters(in: .newlines), selections: selections)
            return
        }
        applyLinesToSelections(lines: lines, selections: selections)
    }

    override func deleteBackward(_ sender: Any?) {
        guard selectedRanges.count > 1 || !extraCursors.isEmpty else {
            super.deleteBackward(sender)
            return
        }
        let selections = activeSelections()
        var ranges: [NSRange] = []
        for range in selections {
            if range.length > 0 {
                ranges.append(range)
            } else if range.location > 0 {
                ranges.append(NSRange(location: range.location - 1, length: 1))
            } else {
                ranges.append(NSRange(location: 0, length: 0))
            }
        }
        applyRanges("", ranges: ranges)
    }

    override func deleteForward(_ sender: Any?) {
        guard selectedRanges.count > 1 || !extraCursors.isEmpty else {
            super.deleteForward(sender)
            return
        }
        let selections = activeSelections()
        var ranges: [NSRange] = []
        for range in selections {
            if range.length > 0 {
                ranges.append(range)
            } else if range.location < (string as NSString).length {
                ranges.append(NSRange(location: range.location, length: 1))
            }
        }
        applyRanges("", ranges: ranges)
    }

    private func activeSelections() -> [NSRange] {
        if extraCursors.isEmpty && selectedRanges.count > 1 {
            return selectedRanges.map { $0.rangeValue }.sorted { $0.location < $1.location }
        }
        let main = selectedRange()
        var values: [NSRange] = []
        if main.length > 0 || extraCursors.isEmpty {
            values.append(main)
        } else {
            values.append(NSRange(location: main.location, length: 0))
        }
        for caret in extraCursors where caret != main.location {
            values.append(NSRange(location: caret, length: 0))
        }
        return values.sorted { $0.location < $1.location }
    }

    private func desiredColumn(for location: Int) -> Int? {
        if location == selectedRange().location { return mainVirtualColumn }
        return extraColumns[location]
    }

    private func spacesForVirtualColumn(at location: Int) -> Int {
        guard let column = desiredColumn(for: location) else { return 0 }
        let line = lineIndex.lineNumber(at: location) - 1
        let lineRange = lineIndex.lineRange(forLine: line)
        let maxEnd = min(location, lineRange.location + lineRange.length)
        let prefix = (string as NSString).substring(with: NSRange(location: lineRange.location, length: max(0, maxEnd - lineRange.location)))
        var visual = 0
        for ch in prefix {
            visual += ch == "\t" ? max(1, Int(tabWidth) - (visual % max(1, Int(tabWidth)))) : 1
        }
        return max(0, column - visual)
    }

    private func applyToMultipleSelections(_ replacement: String, selections: [NSRange]? = nil) {
        let ranges = selections ?? activeSelections()
        applyRanges(replacement, ranges: ranges)
    }

    private func applyLinesToSelections(lines: [String], selections: [NSRange]) {
        var ranges: [(range: NSRange, text: String)] = []
        for (i, selection) in selections.enumerated() {
            let text = i < lines.count ? lines[i] : ""
            ranges.append((selection, text))
        }
        applyRangesWithText(ranges)
    }

    private func applyRanges(_ replacement: String, ranges: [NSRange]) {
        applyRangesWithText(ranges.map { ($0, replacement) })
    }

    private func textVisualWidth(_ text: String, startingAt column: Int = 0, tabWidth: Int) -> Int {
        var visual = column
        for ch in text {
            if ch == "\t" { visual += max(1, tabWidth - (visual % max(1, tabWidth))) } else { visual += 1 }
        }
        return visual - column
    }

    private func applyRangesWithText(_ edits: [(range: NSRange, text: String)]) {
        guard !isApplyingMultiEdit, !edits.isEmpty else { return }
        isApplyingMultiEdit = true
        var prepared: [(range: NSRange, text: String, column: Int?)] = []
        for edit in edits {
            var text = edit.text
            var column: Int? = nil
            if edit.range.length == 0 {
                let pad = spacesForVirtualColumn(at: edit.range.location)
                if pad > 0 { text = String(repeating: " ", count: pad) + text }
                if let desired = desiredColumn(for: edit.range.location) {
                    let advance = textVisualWidth(edit.text, startingAt: desired, tabWidth: Int(tabWidth))
                    column = desired + advance
                }
            }
            prepared.append((edit.range, text, column))
        }
        let descending = prepared.sorted { $0.range.location > $1.range.location }
        let ascending = prepared.sorted { $0.range.location < $1.range.location }
        undoManager?.beginUndoGrouping()
        for edit in descending {
            super.insertText(edit.text, replacementRange: edit.range)
        }
        undoManager?.endUndoGrouping()

        var running = 0
        var offsets: [Int] = []
        var columns: [Int: Int] = [:]
        for edit in ascending {
            let finalLocation = edit.range.location + running
            let finalEnd = finalLocation + (edit.text as NSString).length
            offsets.append(finalEnd)
            if let col = edit.column { columns[finalEnd] = col }
            running += (edit.text as NSString).length - edit.range.length
        }
        extraCursors.removeAll()
        extraColumns.removeAll()
        mainVirtualColumn = nil
        if let first = offsets.first {
            setSelectedRange(NSRange(location: first, length: 0))
            mainVirtualColumn = columns[first]
            extraCursors = Array(offsets.dropFirst())
            for caret in extraCursors { if let col = columns[caret] { extraColumns[caret] = col } }
        }
        isApplyingMultiEdit = false
        didChangeText()
        onSelectionChange?()
    }

    // MARK: - 选择变化 / 滚动

    override func draw(_ dirtyRect: NSRect) {
        super.draw(dirtyRect)
        guard let layoutManager, let textContainer else { return }
        let total = (string as NSString).length
        let glyphCount = layoutManager.numberOfGlyphs

        func caretRect(at location: Int, virtualColumn: Int?) -> NSRect {
            let safeLocation = min(max(0, location), total)
            let glyph = layoutManager.glyphIndexForCharacter(at: safeLocation)
            let fragGlyph = min(max(0, glyph), max(0, glyphCount - 1))
            let fragment: NSRect
            if glyphCount > 0 {
                fragment = layoutManager.lineFragmentRect(forGlyphAt: fragGlyph, effectiveRange: nil)
            } else {
                fragment = NSRect(x: 0, y: 0, width: 1, height: font?.pointSize ?? 13)
            }
            let x: CGFloat
            if let column = virtualColumn {
                x = textContainerOrigin.x + CGFloat(column) * charWidth()
            } else if glyph < glyphCount {
                x = layoutManager.boundingRect(forGlyphRange: NSRange(location: glyph, length: 1), in: textContainer).minX + textContainerOrigin.x
            } else {
                x = textContainerOrigin.x
            }
            return NSRect(x: x, y: fragment.minY + textContainerOrigin.y,
                          width: 1.5, height: max(13, fragment.height))
        }

        // 虚拟列：系统插入点会画在行末，这里隐藏它，改画在鼠标点击的列位置。
        if let column = mainVirtualColumn, selectedRange().length == 0 {
            insertionPointColor.setFill()
            caretRect(at: selectedRange().location, virtualColumn: column).fill()
        }
        if !extraCursors.isEmpty {
            NSColor.controlAccentColor.withAlphaComponent(0.9).setFill()
            for pos in extraCursors {
                caretRect(at: pos, virtualColumn: extraColumns[pos]).fill()
            }
        }
    }

    override func drawInsertionPoint(in rect: NSRect, color: NSColor, turnedOn flag: Bool) {
        if mainVirtualColumn != nil, selectedRange().length == 0 { return }
        super.drawInsertionPoint(in: rect, color: color, turnedOn: flag)
    }

    private var hasMultiCursors: Bool {
        selectedRanges.count > 1 || !extraCursors.isEmpty || mainVirtualColumn != nil
    }

    override func keyDown(with event: NSEvent) {
        let flags = event.modifierFlags.intersection([.command, .control, .option])
        if hasMultiCursors && !hasMarkedText() && flags.isEmpty {
            switch Int(event.keyCode) {
            case 36: // Return
                applyToMultipleSelections("\n")
                clearVirtualColumnsAfterNewline()
                return
            case 48: // Tab
                applyToMultipleSelections("\t")
                return
            case 51, 117: // Delete backward / forward
                if event.keyCode == 51 { deleteBackward(nil) } else { deleteForward(nil) }
                return
            case 53, 123, 124, 125, 126: // Esc / arrows
                clearMultiCarets()
            default:
                if let chars = event.characters, !chars.isEmpty, chars.unicodeScalars.allSatisfy({ $0.value >= 32 && $0.value != 127 }) {
                    applyToMultipleSelections(chars)
                    return
                }
            }
        }
        if [123, 124, 125, 126, 53].contains(Int(event.keyCode)) { clearMultiCarets() }
        super.keyDown(with: event)
    }

    private func clearVirtualColumnsAfterNewline() {
        extraColumns.removeAll()
        mainVirtualColumn = nil
    }

    override func setSelectedRanges(_ ranges: [NSValue], affinity: NSSelectionAffinity, stillSelecting stillSelectingFlag: Bool) {
        if !isApplyingMultiEdit && ranges.count > 1 && ranges.allSatisfy({ $0.rangeValue.length == 0 }) {
            let locations = ranges.map { $0.rangeValue.location }
            extraCursors = Array(locations.dropFirst())
            extraColumns.removeAll()
            mainVirtualColumn = nil
            super.setSelectedRanges([NSValue(range: NSRange(location: locations[0], length: 0))],
                                    affinity: affinity, stillSelecting: stillSelectingFlag)
        } else {
            super.setSelectedRanges(ranges, affinity: affinity, stillSelecting: stillSelectingFlag)
            if !isApplyingMultiEdit && ranges.count > 1 && ranges.allSatisfy({ $0.rangeValue.length > 0 }) {
                extraCursors.removeAll()
                extraColumns.removeAll()
                mainVirtualColumn = nil
            }
        }
        if !stillSelectingFlag { onSelectionChange?() }
    }

    // MARK: - 文件拖放

    private func draggedFiles(_ sender: NSDraggingInfo) -> [URL] {
        let pasteboard = sender.draggingPasteboard
        if let urls = pasteboard.readObjects(forClasses: [NSURL.self],
                                              options: [.urlReadingFileURLsOnly: true]) as? [URL],
           !urls.isEmpty {
            return urls
        }
        if let value = pasteboard.string(forType: .fileURL),
           let url = URL(string: value), url.isFileURL {
            return [url]
        }
        if let value = pasteboard.propertyList(forType: .fileURL) as? String {
            return [URL(fileURLWithPath: value)]
        }
        return []
    }

    override func draggingEntered(_ sender: NSDraggingInfo) -> NSDragOperation {
        !draggedFiles(sender).isEmpty ? .copy : super.draggingEntered(sender)
    }

    override func draggingUpdated(_ sender: NSDraggingInfo) -> NSDragOperation {
        !draggedFiles(sender).isEmpty ? .copy : super.draggingUpdated(sender)
    }

    override func performDragOperation(_ sender: NSDraggingInfo) -> Bool {
        let urls = draggedFiles(sender)
        if !urls.isEmpty {
            onDropFiles?(urls)
            return true
        }
        return super.performDragOperation(sender)
    }

    override func menu(for event: NSEvent) -> NSMenu? {
        let menu = super.menu(for: event) ?? NSMenu()
        let extras = contextMenuExtra?() ?? []
        guard !extras.isEmpty else { return menu }
        // NetPad 专属项放在最上面，避免被系统“查询/翻译”等长菜单压到最底部。
        for (index, item) in extras.enumerated() {
            menu.insertItem(item, at: index)
        }
        if !menu.items.isEmpty { menu.insertItem(.separator(), at: extras.count) }
        return menu
    }

    override func scrollWheel(with event: NSEvent) {
        super.scrollWheel(with: event)
        onScroll?()
    }

    override func viewDidMoveToSuperview() {
        super.viewDidMoveToSuperview()
        onScroll?()
    }
}

/// 行号与字符位置索引，矩形选区和行号尺共用。
struct LineIndex {
    private(set) var newlines: [Int] = []
    private(set) var length: Int = 0

    init(text: String) {
        length = (text as NSString).length
        let ns = text as NSString
        var location = 0
        while location < ns.length {
            let range = ns.range(of: "\n", options: [], range: NSRange(location: location, length: ns.length - location))
            if range.location == NSNotFound { break }
            newlines.append(range.location)
            location = range.location + 1
        }
    }

    func lineNumber(at location: Int) -> Int {
        var low = 0
        var high = newlines.count
        while low < high {
            let mid = (low + high) / 2
            if newlines[mid] < location { low = mid + 1 } else { high = mid }
        }
        return low + 1
    }

    func lineRange(forLine line: Int) -> NSRange {
        let index = max(0, line)
        let start = index == 0 ? 0 : (index <= newlines.count ? newlines[index - 1] + 1 : length)
        let end = index < newlines.count ? newlines[index] : length
        return NSRange(location: min(start, length), length: max(0, end - start))
    }
}
