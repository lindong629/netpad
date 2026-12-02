import AppKit

/// 底部查找 / 替换条，原生控件，不依赖第三方面板。
final class FindBar: NSView {
    let searchField = NSSearchField()
    let replaceField = NSTextField()
    let previousButton = NSButton(title: "上一个", target: nil, action: nil)
    let nextButton = NSButton(title: "下一个", target: nil, action: nil)
    let replaceButton = NSButton(title: "替换", target: nil, action: nil)
    let replaceAllButton = NSButton(title: "全部替换", target: nil, action: nil)
    let closeButton = NSButton(title: "", target: nil, action: nil)
    let statusLabel = NSTextField(labelWithString: "")
    let caseCheck = NSButton(checkboxWithTitle: "区分大小写", target: nil, action: nil)
    let regexCheck = NSButton(checkboxWithTitle: "正则", target: nil, action: nil)
    let wordCheck = NSButton(checkboxWithTitle: "全字匹配", target: nil, action: nil)
    let specialLabel = NSTextField(labelWithString: "特殊替换：\\n 换行（行尾加行）   \\t 制表   \\r 回车   \\\\ 反斜杠    正则：$0 整个匹配   $1 捕获组")

    var onNext: (() -> Void)?
    var onPrevious: (() -> Void)?
    var onReplace: (() -> Void)?
    var onReplaceAll: (() -> Void)?
    var onClose: (() -> Void)?
    private var heightConstraint: NSLayoutConstraint!

    override init(frame frameRect: NSRect) {
        super.init(frame: frameRect)
        setup()
    }

    required init?(coder: NSCoder) {
        super.init(coder: coder)
        setup()
    }

    private func setup() {
        translatesAutoresizingMaskIntoConstraints = false
        wantsLayer = true
        layer?.backgroundColor = NSColor.windowBackgroundColor.cgColor

        searchField.placeholderString = "查找"
        replaceField.placeholderString = "替换为（支持 \\n、\\t 等特殊符）"
        searchField.sendsSearchStringImmediately = true
        searchField.target = self
        searchField.action = #selector(nextPressed)

        for button in [previousButton, nextButton, replaceButton, replaceAllButton, closeButton] {
            button.bezelStyle = .rounded
            button.controlSize = .small
        }
        closeButton.image = NSImage(systemSymbolName: "xmark", accessibilityDescription: "关闭")
        closeButton.isBordered = false
        previousButton.target = self; previousButton.action = #selector(previousPressed)
        nextButton.target = self; nextButton.action = #selector(nextPressed)
        replaceButton.target = self; replaceButton.action = #selector(replacePressed)
        replaceAllButton.target = self; replaceAllButton.action = #selector(replaceAllPressed)
        closeButton.target = self; closeButton.action = #selector(closePressed)
        statusLabel.textColor = .secondaryLabelColor
        statusLabel.font = .systemFont(ofSize: 11)
        statusLabel.alignment = .right

        let topRow = NSStackView(views: [searchField, previousButton, nextButton, statusLabel, closeButton])
        topRow.orientation = .horizontal
        topRow.spacing = 8
        topRow.setHuggingPriority(.defaultLow, for: .horizontal)
        searchField.setContentHuggingPriority(.defaultLow, for: .horizontal)
        searchField.widthAnchor.constraint(greaterThanOrEqualToConstant: 220).isActive = true

        let options = NSStackView(views: [caseCheck, regexCheck, wordCheck])
        options.orientation = .horizontal
        options.spacing = 12
        for check in [caseCheck, regexCheck, wordCheck] {
            check.controlSize = .small
            check.font = .systemFont(ofSize: 11)
        }

        specialLabel.font = .systemFont(ofSize: 10.5)
        specialLabel.textColor = .secondaryLabelColor
        specialLabel.lineBreakMode = .byTruncatingTail
        specialLabel.maximumNumberOfLines = 1
        specialLabel.setContentCompressionResistancePriority(.defaultLow, for: .horizontal)
        specialLabel.toolTip = "\\n 换行，\\t 制表，\\r 回车，\\\\ 反斜杠；正则模式下 $0 为整个匹配，$1 为第一个捕获组"

        let bottomRow = NSStackView(views: [replaceField, replaceButton, replaceAllButton, options])
        bottomRow.orientation = .horizontal
        bottomRow.spacing = 8
        replaceField.widthAnchor.constraint(greaterThanOrEqualToConstant: 220).isActive = true
        replaceField.setContentHuggingPriority(.defaultLow, for: .horizontal)

        let hintRow = NSStackView(views: [specialLabel])
        hintRow.orientation = .horizontal
        hintRow.alignment = .centerY

        heightConstraint = heightAnchor.constraint(equalToConstant: 94)

        let stack = NSStackView(views: [topRow, bottomRow, hintRow])
        stack.orientation = .vertical
        stack.spacing = 4
        stack.translatesAutoresizingMaskIntoConstraints = false
        addSubview(stack)
        NSLayoutConstraint.activate([
            stack.leadingAnchor.constraint(equalTo: leadingAnchor, constant: 10),
            stack.trailingAnchor.constraint(equalTo: trailingAnchor, constant: -10),
            stack.topAnchor.constraint(equalTo: topAnchor, constant: 7),
            stack.bottomAnchor.constraint(equalTo: bottomAnchor, constant: -7),
            heightConstraint
        ])
    }

    func setReplaceMode(_ enabled: Bool) {
        specialLabel.isHidden = !enabled
        heightConstraint.constant = enabled ? 94 : 72
    }

    @objc private func nextPressed() { onNext?() }
    @objc private func previousPressed() { onPrevious?() }
    @objc private func replacePressed() { onReplace?() }
    @objc private func replaceAllPressed() { onReplaceAll?() }
    @objc private func closePressed() { onClose?() }

    var query: String { searchField.stringValue }
    var replacement: String { Self.expandReplacementEscapes(replaceField.stringValue) }

    /// 把替换框中常见的特殊符号转成真实字符；未知转义保持原样。
    static func expandReplacementEscapes(_ input: String) -> String {
        var result = ""
        var index = input.startIndex
        while index < input.endIndex {
            let ch = input[index]
            if ch == "\\" {
                let next = input.index(after: index)
                if next < input.endIndex {
                    let escaped = input[next]
                    switch escaped {
                    case "n": result.append("\n")
                    case "t": result.append("\t")
                    case "r": result.append("\r")
                    case "\\": result.append("\\")
                    default:
                        result.append("\\")
                        result.append(escaped)
                    }
                    index = input.index(after: next)
                    continue
                }
            }
            result.append(ch)
            index = input.index(after: index)
        }
        return result
    }
    var caseSensitive: Bool { caseCheck.state == .on }
    var usesRegex: Bool { regexCheck.state == .on }
    var wholeWord: Bool { wordCheck.state == .on }
}
