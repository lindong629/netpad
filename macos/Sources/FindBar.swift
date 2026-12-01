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

    var onNext: (() -> Void)?
    var onPrevious: (() -> Void)?
    var onReplace: (() -> Void)?
    var onReplaceAll: (() -> Void)?
    var onClose: (() -> Void)?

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
        replaceField.placeholderString = "替换为"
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

        let bottomRow = NSStackView(views: [replaceField, replaceButton, replaceAllButton, options])
        bottomRow.orientation = .horizontal
        bottomRow.spacing = 8
        replaceField.widthAnchor.constraint(greaterThanOrEqualToConstant: 220).isActive = true
        replaceField.setContentHuggingPriority(.defaultLow, for: .horizontal)

        let stack = NSStackView(views: [topRow, bottomRow])
        stack.orientation = .vertical
        stack.spacing = 6
        stack.translatesAutoresizingMaskIntoConstraints = false
        addSubview(stack)
        NSLayoutConstraint.activate([
            stack.leadingAnchor.constraint(equalTo: leadingAnchor, constant: 10),
            stack.trailingAnchor.constraint(equalTo: trailingAnchor, constant: -10),
            stack.topAnchor.constraint(equalTo: topAnchor, constant: 7),
            stack.bottomAnchor.constraint(equalTo: bottomAnchor, constant: -7),
            heightAnchor.constraint(equalToConstant: 72)
        ])
    }

    @objc private func nextPressed() { onNext?() }
    @objc private func previousPressed() { onPrevious?() }
    @objc private func replacePressed() { onReplace?() }
    @objc private func replaceAllPressed() { onReplaceAll?() }
    @objc private func closePressed() { onClose?() }

    var query: String { searchField.stringValue }
    var replacement: String { replaceField.stringValue }
    var caseSensitive: Bool { caseCheck.state == .on }
    var usesRegex: Bool { regexCheck.state == .on }
    var wholeWord: Bool { wordCheck.state == .on }
}
