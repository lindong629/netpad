import AppKit

/// 支持 Option 拖动矩形选区、多光标、按行粘贴的 NSTextView。
final class CodeTextView: NSTextView {
    var columnModeEnabled = false
    var theme: EditorTheme = .light {
        didSet { applyTheme() }
    }
    var lineIndex = LineIndex(text: "")
    var onTextChange: (() -> Void)?
    var onSelectionChange: (() -> Void)?
    var onScroll: (() -> Void)?

    private var rectAnchor: NSPoint?
    private var rectDragging = false
    private var isApplyingMultiEdit = false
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
        if !columnModeEnabled && !event.modifierFlags.contains(.option) {
            extraCursors.removeAll()
        }
        let point = convert(event.locationInWindow, from: nil)
        if event.modifierFlags.contains(.option) || columnModeEnabled {
            rectAnchor = point
            rectDragging = true
            let index = characterIndexForInsertion(at: point)
            setSelectedRange(NSRange(location: index, length: 0))
            onSelectionChange?()
            return
        }
        rectAnchor = nil
        rectDragging = false
        super.mouseDown(with: event)
    }

    override func mouseDragged(with event: NSEvent) {
        guard rectDragging, let anchor = rectAnchor else {
            super.mouseDragged(with: event)
            return
        }
        updateRectSelection(anchor: anchor, current: convert(event.locationInWindow, from: nil))
    }

    override func mouseUp(with event: NSEvent) {
        if rectDragging {
            rectDragging = false
            rectAnchor = nil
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
        let x1 = min(anchor.x, current.x)
        let x2 = max(anchor.x, current.x)
        var ranges: [NSRange] = []

        for line in lowLine...highLine {
            let lineRange = lineIndex.lineRange(forLine: line)
            guard lineRange.length > 0 else {
                ranges.append(NSRange(location: lineRange.location, length: 0))
                continue
            }
            let start = characterIndex(atX: x1, lineRange: lineRange)
            var end = characterIndex(atX: x2, lineRange: lineRange)
            if x2 > x1 { end = min(lineRange.location + lineRange.length, end + 1) }
            let lo = min(start, end)
            let hi = max(start, end)
            ranges.append(NSRange(location: lo, length: max(0, hi - lo)))
        }
        if !ranges.isEmpty {
            selectedRanges = ranges.map { NSValue(range: $0) }
            scrollRangeToVisible(ranges.last ?? NSRange(location: currentIndex, length: 0))
            onSelectionChange?()
        }
    }

    private func characterIndex(atX x: CGFloat, lineRange: NSRange) -> Int {
        guard lineRange.length > 0, let layoutManager, let textContainer else {
            return lineRange.location
        }
        let glyphRange = layoutManager.glyphRange(forCharacterRange: lineRange, actualCharacterRange: nil)
        let lineRect = layoutManager.lineFragmentRect(forGlyphAt: glyphRange.location, effectiveRange: nil)
        let point = NSPoint(x: max(0, x - textContainerOrigin.x), y: lineRect.midY)
        let glyph = layoutManager.glyphIndex(for: point, in: textContainer)
        let index = layoutManager.characterIndexForGlyph(at: glyph)
        return min(max(index, lineRange.location), lineRange.location + lineRange.length)
    }

    // MARK: - 多光标输入

    override func insertText(_ insertString: Any, replacementRange: NSRange) {
        guard selectedRanges.count > 1 || !extraCursors.isEmpty else {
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
        guard selectedRanges.count > 1 || !extraCursors.isEmpty else {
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
        if lines.count == 1 {
            applyToMultipleSelections(lines[0], selections: selections)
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
        if !extraCursors.isEmpty {
            return extraCursors.sorted().map { NSRange(location: $0, length: 0) }
        }
        return selectedRanges.map { $0.rangeValue }.sorted { $0.location < $1.location }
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

    private func applyRangesWithText(_ edits: [(range: NSRange, text: String)]) {
        guard !isApplyingMultiEdit else { return }
        isApplyingMultiEdit = true
        let sorted = edits.sorted { lhs, rhs in lhs.range.location > rhs.range.location }
        var offsets: [Int] = edits.map { _ in 0 }
        let original = edits.map { $0.range.location }
        var prefixDelta = 0
        let undo = undoManager
        undo?.beginUndoGrouping()
        for edit in sorted {
            super.insertText(edit.text, replacementRange: edit.range)
        }
        undo?.endUndoGrouping()
        for i in edits.indices {
            let delta = edits[..<i].reduce(0) { $0 + (($1.text as NSString).length - $1.range.length) }
            offsets[i] = original[i] + (edits[i].text as NSString).length + delta
        }
        if offsets.count > 1 {
            extraCursors = offsets
            setSelectedRange(NSRange(location: offsets[0], length: 0))
        } else {
            extraCursors.removeAll()
            setSelectedRange(NSRange(location: offsets.first ?? 0, length: 0))
        }
        isApplyingMultiEdit = false
        didChangeText()
        onSelectionChange?()
    }

    // MARK: - 选择变化 / 滚动

    override func draw(_ dirtyRect: NSRect) {
        super.draw(dirtyRect)
        guard !extraCursors.isEmpty, let layoutManager, let textContainer else { return }
        NSColor.controlAccentColor.withAlphaComponent(0.9).setFill()
        let glyphCount = layoutManager.numberOfGlyphs
        for pos in extraCursors {
            let glyph = layoutManager.glyphIndexForCharacter(at: min(max(0, pos), (string as NSString).length))
            var rect: NSRect
            if glyph < glyphCount {
                rect = layoutManager.boundingRect(forGlyphRange: NSRange(location: glyph, length: 1), in: textContainer)
            } else if glyphCount > 0 {
                let last = layoutManager.boundingRect(forGlyphRange: NSRange(location: glyphCount - 1, length: 1), in: textContainer)
                rect = NSRect(x: last.maxX, y: last.minY, width: 1, height: last.height)
            } else {
                rect = NSRect(x: 0, y: 0, width: 1, height: font?.pointSize ?? 13)
            }
            let caret = NSRect(x: rect.minX + textContainerInset.width, y: rect.minY + textContainerInset.height, width: 1.5, height: max(13, rect.height))
            caret.fill()
        }
    }

    override func keyDown(with event: NSEvent) {
        if [123, 124, 125, 126, 53].contains(Int(event.keyCode)) {
            extraCursors.removeAll()
        }
        super.keyDown(with: event)
    }

    override func setSelectedRanges(_ ranges: [NSValue], affinity: NSSelectionAffinity, stillSelecting stillSelectingFlag: Bool) {
        super.setSelectedRanges(ranges, affinity: affinity, stillSelecting: stillSelectingFlag)
        if !isApplyingMultiEdit && ranges.count > 1 && ranges.allSatisfy({ $0.rangeValue.length > 0 }) {
            extraCursors.removeAll()
        }
        if !stillSelectingFlag { onSelectionChange?() }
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
