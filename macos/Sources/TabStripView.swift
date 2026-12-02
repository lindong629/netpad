import AppKit

/// 自绘标签栏：每个标签带关闭按钮与右键菜单，替代 NSTabView 自带的页签。
final class TabStripView: NSView {
    var onSelect: ((Int) -> Void)?
    var onClose: ((Int) -> Void)?
    var onMenu: ((Int) -> NSMenu?)?

    private let scrollView = NSScrollView()
    private let stack = NSStackView()
    private var chips: [TabChipView] = []

    override init(frame frameRect: NSRect) {
        super.init(frame: frameRect)
        setup()
    }

    required init?(coder: NSCoder) {
        super.init(coder: coder)
        setup()
    }

    private func setup() {
        wantsLayer = true
        layer?.backgroundColor = NSColor.windowBackgroundColor.cgColor

        scrollView.drawsBackground = false
        scrollView.hasHorizontalScroller = false
        scrollView.hasVerticalScroller = false
        scrollView.horizontalScrollElasticity = .allowed
        scrollView.translatesAutoresizingMaskIntoConstraints = false

        stack.orientation = .horizontal
        stack.spacing = 2
        stack.alignment = .centerY
        stack.edgeInsets = NSEdgeInsets(top: 3, left: 8, bottom: 3, right: 8)
        stack.translatesAutoresizingMaskIntoConstraints = false

        let clip = NSView()
        clip.translatesAutoresizingMaskIntoConstraints = false
        clip.addSubview(stack)
        NSLayoutConstraint.activate([
            stack.leadingAnchor.constraint(equalTo: clip.leadingAnchor),
            stack.topAnchor.constraint(equalTo: clip.topAnchor),
            stack.bottomAnchor.constraint(equalTo: clip.bottomAnchor),
            stack.heightAnchor.constraint(equalTo: clip.heightAnchor),
            clip.widthAnchor.constraint(greaterThanOrEqualTo: stack.widthAnchor)
        ])
        scrollView.documentView = clip
        addSubview(scrollView)
        NSLayoutConstraint.activate([
            scrollView.leadingAnchor.constraint(equalTo: leadingAnchor),
            scrollView.trailingAnchor.constraint(equalTo: trailingAnchor),
            scrollView.topAnchor.constraint(equalTo: topAnchor),
            scrollView.bottomAnchor.constraint(equalTo: bottomAnchor)
        ])
    }

    func reload(labels: [String], selected: Int, enabledPaths: [Bool]) {
        for chip in chips { stack.removeArrangedSubview(chip); chip.removeFromSuperview() }
        chips.removeAll()

        for index in labels.indices {
            let chip = TabChipView(title: labels[index], index: index, enabled: enabledPaths[index])
            chip.onSelect = { [weak self] in self?.onSelect?($0) }
            chip.onClose = { [weak self] in self?.onClose?($0) }
            chip.onMenu = { [weak self] in self?.onMenu?($0) }
            chip.isSelected = index == selected
            chips.append(chip)
            stack.addArrangedSubview(chip)
        }
        layoutSubtreeIfNeeded()
    }
}

final class TabChipView: NSView {
    let index: Int
    let hasPath: Bool
    var onSelect: ((Int) -> Void)?
    var onClose: ((Int) -> Void)?
    var onMenu: ((Int) -> NSMenu?)?
    var isSelected = false {
        didSet {
            needsDisplay = true
            label.textColor = isSelected ? .white : .labelColor
            label.font = .systemFont(ofSize: 12, weight: isSelected ? .medium : .regular)
            close.contentTintColor = isSelected ? .white : .secondaryLabelColor
        }
    }

    private let label = NSTextField(labelWithString: "")
    private let close = NSButton()

    init(title: String, index: Int, enabled: Bool) {
        self.index = index
        self.hasPath = enabled
        super.init(frame: .zero)
        translatesAutoresizingMaskIntoConstraints = false
        wantsLayer = true
        layer?.cornerRadius = 6
        layer?.borderWidth = 1

        label.stringValue = title
        label.font = .systemFont(ofSize: 12, weight: isSelected ? .medium : .regular)
        label.lineBreakMode = .byTruncatingMiddle
        label.maximumNumberOfLines = 1
        label.translatesAutoresizingMaskIntoConstraints = false
        label.setContentCompressionResistancePriority(.defaultLow, for: .horizontal)
        label.widthAnchor.constraint(lessThanOrEqualToConstant: 220).isActive = true

        close.isBordered = false
        close.image = NSImage(systemSymbolName: "xmark", accessibilityDescription: "关闭标签页")
        close.imagePosition = .imageOnly
        close.contentTintColor = .secondaryLabelColor
        close.target = self
        close.action = #selector(closePressed)
        close.toolTip = "关闭标签页"
        close.translatesAutoresizingMaskIntoConstraints = false

        addSubview(label)
        addSubview(close)
        NSLayoutConstraint.activate([
            label.leadingAnchor.constraint(equalTo: leadingAnchor, constant: 10),
            label.centerYAnchor.constraint(equalTo: centerYAnchor),
            label.trailingAnchor.constraint(lessThanOrEqualTo: close.leadingAnchor, constant: -4),
            close.trailingAnchor.constraint(equalTo: trailingAnchor, constant: -5),
            close.centerYAnchor.constraint(equalTo: centerYAnchor),
            close.widthAnchor.constraint(equalToConstant: 15),
            close.heightAnchor.constraint(equalToConstant: 15),
            heightAnchor.constraint(equalToConstant: 24)
        ])
        label.widthAnchor.constraint(greaterThanOrEqualToConstant: 52).isActive = true
        setAccessibilityLabel(title)
        setAccessibilityRole(.button)
    }

    required init?(coder: NSCoder) { fatalError("init(coder:) has not been implemented") }

    override func mouseDown(with event: NSEvent) {
        onSelect?(index)
        super.mouseDown(with: event)
    }

    override func menu(for event: NSEvent) -> NSMenu? {
        onSelect?(index)
        return onMenu?(index)
    }

    @objc private func closePressed() {
        onClose?(index)
    }

    override func draw(_ dirtyRect: NSRect) {
        let path = NSBezierPath(roundedRect: bounds.insetBy(dx: 0.5, dy: 0.5), xRadius: 6, yRadius: 6)
        if isSelected {
            // 固定品牌蓝，避免窗口失焦时被系统降为灰色
            let accent = NSColor(srgbRed: 52.0 / 255.0, green: 120.0 / 255.0, blue: 246.0 / 255.0, alpha: 1)
            accent.setFill()
            path.fill()
            accent.setStroke()
        } else {
            NSColor.controlBackgroundColor.setFill()
            path.fill()
            NSColor.separatorColor.withAlphaComponent(0.65).setStroke()
        }
        path.stroke()
    }
}
