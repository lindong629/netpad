import AppKit

/// 原生行号栏：独立视图，不占用 NSScrollView 的 ruler 通道，避免覆盖正文。
final class LineNumberRulerView: NSView {
    weak var codeView: CodeTextView?
    weak var scrollView: NSScrollView?
    var theme: EditorTheme = .light {
        didSet {
            layer?.backgroundColor = theme.gutterBackground.cgColor
            needsDisplay = true
        }
    }
    var ruleThickness: CGFloat = 48

    init(codeView: CodeTextView, scrollView: NSScrollView) {
        self.codeView = codeView
        self.scrollView = scrollView
        super.init(frame: .zero)
        wantsLayer = true
        layerContentsRedrawPolicy = .onSetNeedsDisplay
        layer?.backgroundColor = theme.gutterBackground.cgColor
    }

    required init?(coder: NSCoder) {
        super.init(coder: coder)
    }

    override var isFlipped: Bool { true }

    override func draw(_ dirtyRect: NSRect) {
        theme.gutterBackground.setFill()
        bounds.fill()
        layer?.backgroundColor = theme.gutterBackground.cgColor

        guard let codeView, let layoutManager = codeView.layoutManager, let scrollView else { return }

        let lineHeight = layoutManager.defaultLineHeight(for: codeView.font ?? theme.editorFont) + 1
        let lineCount = codeView.lineNumber(at: (codeView.string as NSString).length)
        let currentLine = codeView.lineNumber(at: codeView.selectedRange().location)
        let font = NSFont.monospacedDigitSystemFont(ofSize: 10.5, weight: .regular)
        let paragraph = NSMutableParagraphStyle()
        paragraph.alignment = .right
        let inset = codeView.textContainerInset.height
        let offset = scrollView.contentView.bounds.minY
        let first = max(0, Int(floor((offset - inset) / lineHeight)))
        let last = min(lineCount - 1, Int(ceil((offset + bounds.height - inset) / lineHeight)) + 1)


        guard first <= last else { return }
        for index in first...last {
            let y = inset + CGFloat(index) * lineHeight - offset
            guard y > -lineHeight && y < bounds.height + lineHeight else { continue }
            let line = index + 1
            let number = "\(line)" as NSString
            let color = line == currentLine ? theme.gutterCurrent : theme.gutterText
            number.draw(
                in: NSRect(x: 2, y: y, width: ruleThickness - 10, height: 15),
                withAttributes: [.font: font, .foregroundColor: color, .paragraphStyle: paragraph]
            )
        }

        theme.gutterText.withAlphaComponent(0.3).setStroke()
        let path = NSBezierPath()
        path.move(to: NSPoint(x: ruleThickness - 0.5, y: bounds.minY))
        path.line(to: NSPoint(x: ruleThickness - 0.5, y: bounds.maxY))
        path.lineWidth = 1
        path.stroke()
    }

    override func mouseDown(with event: NSEvent) {
        guard let codeView else { return }
        let point = convert(event.locationInWindow, from: nil)
        let textPoint = codeView.convert(point, from: self)
        let index = codeView.characterIndexForInsertion(at: textPoint)
        let line = codeView.lineNumber(at: index) - 1
        let range = codeView.lineRange(forLine: line)
        codeView.setSelectedRange(range)
        codeView.window?.makeFirstResponder(codeView)
        needsDisplay = true
    }
}
