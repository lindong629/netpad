import AppKit

final class MainWindowController: NSWindowController, NSTabViewDelegate, NSToolbarDelegate, NSWindowDelegate {
    static let newTabID = NSToolbarItem.Identifier("netpad.newTab")
    static let openID = NSToolbarItem.Identifier("netpad.open")
    static let saveID = NSToolbarItem.Identifier("netpad.save")
    static let languageID = NSToolbarItem.Identifier("netpad.language")
    static let upperID = NSToolbarItem.Identifier("netpad.upper")
    static let lowerID = NSToolbarItem.Identifier("netpad.lower")
    static let columnID = NSToolbarItem.Identifier("netpad.column")
    static let wrapID = NSToolbarItem.Identifier("netpad.wrap")
    static let findID = NSToolbarItem.Identifier("netpad.find")

    let tabView = NSTabView()
    let tabStrip = TabStripView()
    let findBar = FindBar()
    let statusBar = NSView()
    private let statusLine = NSTextField(labelWithString: "行 1，列 1")
    private let statusEncoding = NSTextField(labelWithString: "UTF-8")
    private let statusEnding = NSTextField(labelWithString: "LF")
    private let statusLanguage = NSPopUpButton(frame: .zero, pullsDown: false)
    private let statusLength = NSTextField(labelWithString: "0 字符")
    private let statusPath = NSTextField(labelWithString: "未命名")
    private var statusRightStack: NSStackView!
    private var panes: [EditorPane] = []
    private var languagePopup: NSPopUpButton?
    private var columnButton: NSButton?
    private var wrapButton: NSButton?
    private weak var appDelegate: AppDelegate?
    private weak var activeFilePanel: NSSavePanel?

    var currentPane: EditorPane? {
        guard let item = tabView.selectedTabViewItem else { return panes.first }
        let index = tabView.indexOfTabViewItem(item)
        guard index >= 0, index < panes.count else { return panes.first }
        return panes[index]
    }

    init(appDelegate: AppDelegate) {
        self.appDelegate = appDelegate
        let window = NSWindow(
            contentRect: NSRect(x: 0, y: 0, width: 1280, height: 860),
            styleMask: [.titled, .closable, .miniaturizable, .resizable],
            backing: .buffered,
            defer: false
        )
        super.init(window: window)
        window.title = "NetPad"
        window.titlebarAppearsTransparent = false
        window.toolbarStyle = .unified
        window.minSize = NSSize(width: 860, height: 520)
        window.delegate = self
        window.setFrameAutosaveName("NetPadMainWindow")
        setupContent()
        setupToolbar()
        wireFindBar()
        wireTabStrip()
        newTab()
        window.center()
    }

    required init?(coder: NSCoder) { fatalError("init(coder:) has not been implemented") }

    // MARK: - 界面

    private func setupContent() {
        let contentRect = window?.contentRect(forFrameRect: window?.frame ?? .zero) ?? .zero
        let root = NSView(frame: contentRect)
        root.autoresizingMask = [.width, .height]
        window?.contentView = root

        tabView.translatesAutoresizingMaskIntoConstraints = false
        tabView.tabViewType = .noTabsNoBorder
        tabView.drawsBackground = true
        tabView.delegate = self

        findBar.isHidden = true

        buildStatusBar()

        tabStrip.translatesAutoresizingMaskIntoConstraints = false
        let stack = NSStackView(views: [tabStrip, tabView, findBar, statusBar])
        stack.orientation = .vertical
        stack.alignment = .width
        stack.spacing = 0
        stack.translatesAutoresizingMaskIntoConstraints = false
        root.addSubview(stack)
        NSLayoutConstraint.activate([
            stack.leadingAnchor.constraint(equalTo: root.leadingAnchor),
            stack.trailingAnchor.constraint(equalTo: root.trailingAnchor),
            stack.topAnchor.constraint(equalTo: root.topAnchor),
            stack.bottomAnchor.constraint(equalTo: root.bottomAnchor),
            tabStrip.widthAnchor.constraint(equalTo: stack.widthAnchor),
            tabStrip.heightAnchor.constraint(equalToConstant: 30),
            tabView.widthAnchor.constraint(equalTo: stack.widthAnchor),
            findBar.widthAnchor.constraint(equalTo: stack.widthAnchor),
            statusBar.widthAnchor.constraint(equalTo: stack.widthAnchor),
            statusBar.heightAnchor.constraint(equalToConstant: 24)
        ])
    }

    private func buildStatusBar() {
        statusBar.translatesAutoresizingMaskIntoConstraints = false
        statusBar.wantsLayer = true
        statusBar.layer?.backgroundColor = NSColor.windowBackgroundColor.cgColor

        for label in [statusLine, statusEncoding, statusEnding, statusLength, statusPath] {
            label.font = .monospacedDigitSystemFont(ofSize: 10.5, weight: .regular)
            label.textColor = .secondaryLabelColor
            label.setContentHuggingPriority(.required, for: .horizontal)
        }
        statusLanguage.controlSize = .mini
        statusLanguage.bezelStyle = .inline
        statusLanguage.font = .systemFont(ofSize: 10.5)
        statusLanguage.setContentHuggingPriority(.required, for: .horizontal)
        statusLanguage.removeAllItems()
        for language in Language.allCases {
            statusLanguage.addItem(withTitle: language.displayName)
            statusLanguage.lastItem?.representedObject = language.rawValue
        }
        statusLanguage.target = self
        statusLanguage.action = #selector(statusLanguageChanged(_:))
        statusPath.lineBreakMode = .byTruncatingMiddle
        statusPath.setContentHuggingPriority(.defaultLow, for: .horizontal)
        statusPath.setContentCompressionResistancePriority(.defaultLow, for: .horizontal)
        statusPath.maximumNumberOfLines = 1
        statusRightStack = NSStackView(views: [statusEncoding, statusEnding, statusLanguage, statusLength])
        statusRightStack.orientation = .horizontal
        statusRightStack.spacing = 14
        statusRightStack.setHuggingPriority(.required, for: .horizontal)

        let leftStack = NSStackView(views: [statusLine, statusPath])
        leftStack.orientation = .horizontal
        leftStack.spacing = 14
        let spacer = NSView()
        spacer.setContentHuggingPriority(.defaultLow, for: .horizontal)
        let row = NSStackView(views: [leftStack, spacer, statusRightStack])
        row.orientation = .horizontal
        row.spacing = 8
        row.translatesAutoresizingMaskIntoConstraints = false
        statusBar.addSubview(row)
        NSLayoutConstraint.activate([
            row.leadingAnchor.constraint(equalTo: statusBar.leadingAnchor, constant: 10),
            row.trailingAnchor.constraint(equalTo: statusBar.trailingAnchor, constant: -10),
            row.topAnchor.constraint(equalTo: statusBar.topAnchor, constant: 4),
            row.bottomAnchor.constraint(equalTo: statusBar.bottomAnchor, constant: -4)
        ])
    }

    private func setupToolbar() {
        let toolbar = NSToolbar(identifier: "NetPadToolbar")
        toolbar.delegate = self
        toolbar.displayMode = .iconAndLabel
        toolbar.allowsUserCustomization = true
        toolbar.autosavesConfiguration = true
        window?.toolbar = toolbar
    }

    func toolbarAllowedItemIdentifiers(_ toolbar: NSToolbar) -> [NSToolbarItem.Identifier] {
        [Self.newTabID, Self.openID, Self.saveID, .flexibleSpace, Self.languageID,
         Self.upperID, Self.lowerID, Self.columnID, Self.wrapID, Self.findID]
    }

    func toolbarDefaultItemIdentifiers(_ toolbar: NSToolbar) -> [NSToolbarItem.Identifier] {
        [Self.newTabID, Self.openID, Self.saveID, .flexibleSpace, Self.languageID,
         Self.upperID, Self.lowerID, Self.columnID, Self.wrapID, Self.findID]
    }

    func toolbar(_ toolbar: NSToolbar, itemForItemIdentifier itemIdentifier: NSToolbarItem.Identifier,
                 willBeInsertedIntoToolbar flag: Bool) -> NSToolbarItem? {
        let item = NSToolbarItem(itemIdentifier: itemIdentifier)
        switch itemIdentifier {
        case Self.newTabID:
            item.label = "新建"
            item.view = toolbarButton("doc.badge.plus", action: #selector(newTabAction(_:)), tip: "新建标签页")
        case Self.openID:
            item.label = "打开"
            item.view = toolbarButton("folder", action: #selector(openAction(_:)), tip: "打开文件")
        case Self.saveID:
            item.label = "保存"
            item.view = toolbarButton("square.and.arrow.down", action: #selector(saveAction(_:)), tip: "保存")
        case Self.upperID:
            item.label = "转大写"
            item.view = textToolbarButton("AA", action: #selector(uppercaseAction(_:)), tip: "选中文字转大写")
        case Self.lowerID:
            item.label = "转小写"
            item.view = textToolbarButton("aa", action: #selector(lowercaseAction(_:)), tip: "选中文字转小写")
        case Self.columnID:
            item.label = "列块"
            let button = NSButton(image: NSImage(systemSymbolName: "rectangle.split.3x1", accessibilityDescription: "列块")!, target: self, action: #selector(toggleColumnMode(_:)))
            button.setButtonType(.toggle)
            button.bezelStyle = .texturedRounded
            button.toolTip = "列块模式：开启后拖动鼠标即可选择矩形区域，也可 Option+拖动"
            columnButton = button
            item.view = button
        case Self.wrapID:
            item.label = "换行"
            let button = NSButton(image: NSImage(systemSymbolName: "text.word.spacing", accessibilityDescription: "自动换行")!, target: self, action: #selector(toggleWrap(_:)))
            button.setButtonType(.toggle)
            button.bezelStyle = .texturedRounded
            button.state = .on
            wrapButton = button
            item.view = button
        case Self.findID:
            item.label = "查找"
            item.view = toolbarButton("magnifyingglass", action: #selector(showFindAction(_:)), tip: "查找")
        case Self.languageID:
            item.label = "语法"
            let popup = NSPopUpButton(frame: NSRect(x: 0, y: 0, width: 150, height: 26), pullsDown: false)
            popup.controlSize = .small
            popup.font = .systemFont(ofSize: 11)
            for language in Language.allCases {
                popup.addItem(withTitle: language.displayName)
                popup.lastItem?.representedObject = language.rawValue
            }
            popup.target = self
            popup.action = #selector(languageChanged(_:))
            popup.widthAnchor.constraint(equalToConstant: 150).isActive = true
            languagePopup = popup
            item.view = popup
        default:
            return nil
        }
        return item
    }

    private func textToolbarButton(_ title: String, action: Selector, tip: String) -> NSButton {
        let button = NSButton(title: title, target: self, action: action)
        button.bezelStyle = .texturedRounded
        button.font = .systemFont(ofSize: 12, weight: .semibold)
        button.toolTip = tip
        button.widthAnchor.constraint(equalToConstant: 38).isActive = true
        return button
    }

    private func toolbarButton(_ symbol: String, action: Selector, tip: String) -> NSButton {
        let image = NSImage(systemSymbolName: symbol, accessibilityDescription: tip) ?? NSImage()
        let button = NSButton(image: image, target: self, action: action)
        button.bezelStyle = .texturedRounded
        button.toolTip = tip
        return button
    }

    // MARK: - 标签

    @discardableResult
    func newTab(url: URL? = nil) -> EditorPane {
        if let pane = currentPane, pane.url == nil, !pane.isDirty, pane.textView.string.isEmpty, url == nil {
            window?.makeFirstResponder(pane.textView)
            return pane
        }
        let pane = EditorPane()
        pane.tabWidth = appDelegate?.tabWidth ?? 4
        pane.wrapLines = appDelegate?.wrapLines ?? true
        pane.showLineNumbers = appDelegate?.showLineNumbers ?? true
        pane.onStateChange = { [weak self] in self?.paneStateChanged() }
        pane.onSelectionChange = { [weak self] in self?.updateStatus() }
        pane.onDropFiles = { [weak self] urls in self?.openURLs(urls) }
        pane.onContextMenuExtra = { [weak self] in self?.editorContextMenuItems() ?? [] }
        let item = NSTabViewItem(identifier: pane)
        item.label = pane.displayName
        item.view = pane.container
        tabView.addTabViewItem(item)
        panes.append(pane)
        tabView.selectTabViewItem(item)
        if let url {
            do { try pane.load(url: url) } catch { showError(error) }
        }
        window?.makeFirstResponder(pane.textView)
        paneStateChanged()
        return pane
    }

    private func wireTabStrip() {
        tabStrip.onSelect = { [weak self] index in
            guard let self, index >= 0, index < self.tabView.numberOfTabViewItems else { return }
            self.tabView.selectTabViewItem(at: index)
            self.paneStateChanged()
            if let pane = self.currentPane { self.window?.makeFirstResponder(pane.textView) }
        }
        tabStrip.onClose = { [weak self] index in
            guard let self, index >= 0, index < self.panes.count else { return }
            self.removePane(self.panes[index])
        }
        tabStrip.onMenu = { [weak self] index in self?.tabContextMenu(index: index) }
    }

    func selectNextTab() {
        let count = tabView.numberOfTabViewItems
        guard count > 0 else { return }
        let current = tabView.indexOfTabViewItem(tabView.selectedTabViewItem ?? NSTabViewItem())
        selectTab(at: (max(0, current) + 1) % count)
    }

    func selectPreviousTab() {
        let count = tabView.numberOfTabViewItems
        guard count > 0 else { return }
        let current = tabView.indexOfTabViewItem(tabView.selectedTabViewItem ?? NSTabViewItem())
        selectTab(at: (max(0, current) - 1 + count) % count)
    }

    func selectTab(at index: Int) {
        guard index >= 0, index < tabView.numberOfTabViewItems else { return }
        tabView.selectTabViewItem(at: index)
        if let pane = currentPane { window?.makeFirstResponder(pane.textView) }
        paneStateChanged()
    }

    func tabContextMenu(index: Int) -> NSMenu? {
        guard index >= 0, index < panes.count else { return nil }
        let pane = panes[index]
        let menu = NSMenu(title: "标签页")
        let rename = NSMenuItem(title: "重命名…", action: #selector(renameTabAction(_:)), keyEquivalent: "")
        rename.target = self
        rename.representedObject = index
        rename.isEnabled = pane.url != nil
        menu.addItem(rename)

        let directory = NSMenuItem(title: "打开当前目录", action: #selector(openTabDirectoryAction(_:)), keyEquivalent: "")
        directory.target = self
        directory.representedObject = index
        directory.isEnabled = pane.url != nil
        menu.addItem(directory)

        let copy = NSMenuItem(title: "复制文件路径", action: #selector(copyTabPathAction(_:)), keyEquivalent: "")
        copy.target = self
        copy.representedObject = index
        copy.isEnabled = pane.url != nil
        menu.addItem(copy)

        menu.addItem(NSMenuItem.separator())
        let close = NSMenuItem(title: "关闭标签页", action: #selector(closeTabIndexAction(_:)), keyEquivalent: "")
        close.target = self
        close.representedObject = index
        menu.addItem(close)
        return menu
    }

    @objc private func renameTabAction(_ sender: NSMenuItem) {
        guard let index = sender.representedObject as? Int, index < panes.count,
              let oldURL = panes[index].url else { return }
        let alert = NSAlert()
        alert.messageText = "重命名文件"
        alert.informativeText = "文件会在磁盘上同步改名。"
        let field = NSTextField(string: oldURL.lastPathComponent)
        field.frame = NSRect(x: 0, y: 0, width: 300, height: 24)
        alert.accessoryView = field
        alert.addButton(withTitle: "重命名")
        alert.addButton(withTitle: "取消")
        guard alert.runModal() == .alertFirstButtonReturn else { return }
        let name = field.stringValue.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !name.isEmpty, name != oldURL.lastPathComponent else { return }
        let newURL = oldURL.deletingLastPathComponent().appendingPathComponent(name)
        guard !FileManager.default.fileExists(atPath: newURL.path) else {
            showInlineError("目标文件已存在")
            return
        }
        do {
            try FileManager.default.moveItem(at: oldURL, to: newURL)
            panes[index].url = newURL
            paneStateChanged()
        } catch { showError(error) }
    }

    @objc private func openTabDirectoryAction(_ sender: NSMenuItem) {
        guard let index = sender.representedObject as? Int, index < panes.count,
              let url = panes[index].url else { return }
        NSWorkspace.shared.open(url.deletingLastPathComponent())
    }

    @objc private func copyTabPathAction(_ sender: NSMenuItem) {
        guard let index = sender.representedObject as? Int, index < panes.count,
              let url = panes[index].url else { return }
        NSPasteboard.general.clearContents()
        NSPasteboard.general.setString(url.path, forType: .string)
    }

    @objc private func closeTabIndexAction(_ sender: NSMenuItem) {
        guard let index = sender.representedObject as? Int, index < panes.count else { return }
        removePane(panes[index])
    }

    func openDroppedFile(_ url: URL) {
        guard let pane = currentPane else { _ = newTab(url: url); return }
        if pane.url == nil && !pane.isDirty && pane.textView.string.isEmpty {
            do {
                try pane.load(url: url)
                paneStateChanged()
            } catch { showError(error) }
        } else {
            _ = newTab(url: url)
        }
    }

    private func removePane(_ pane: EditorPane) {
        guard let index = panes.firstIndex(of: pane) else { return }
        if pane.isDirty {
            let alert = NSAlert()
            alert.messageText = "“\(pane.displayName)”有未保存的修改"
            alert.informativeText = "关闭前是否保存？"
            alert.addButton(withTitle: "保存")
            alert.addButton(withTitle: "不保存")
            alert.addButton(withTitle: "取消")
            let response = alert.runModal()
            if response == .alertFirstButtonReturn {
                if !save(pane: pane, saveAs: false) { return }
            } else if response == .alertThirdButtonReturn {
                return
            }
        }
        tabView.removeTabViewItem(tabView.tabViewItem(at: index))
        panes.remove(at: index)
        if panes.isEmpty { _ = newTab() }
        paneStateChanged()
    }

    func focusCurrentEditor() {
        if let pane = currentPane {
            window?.makeFirstResponder(pane.textView)
        }
    }

    func closeCurrentTab() {
        if let pane = currentPane { removePane(pane) }
    }

    func tabView(_ tabView: NSTabView, didSelect tabViewItem: NSTabViewItem?) {
        paneStateChanged()
        if let pane = currentPane { window?.makeFirstResponder(pane.textView) }
    }

    private func paneStateChanged() {
        guard let pane = currentPane else { return }
        for (index, item) in (0..<tabView.numberOfTabViewItems).map({ ($0, tabView.tabViewItem(at: $0)) }) {
            guard index < panes.count else { continue }
            let state = panes[index]
            item.label = state.displayName + (state.isDirty ? " •" : "")
        }
        window?.title = pane.url?.lastPathComponent ?? "NetPad — 未命名"
        window?.representedURL = pane.url
        window?.isDocumentEdited = pane.isDirty
        if let popup = languagePopup,
           let item = popup.itemArray.first(where: { ($0.representedObject as? String) == pane.language.rawValue }) {
            popup.select(item)
        }
        let selected = tabView.indexOfTabViewItem(tabView.selectedTabViewItem ?? NSTabViewItem())
        tabStrip.reload(labels: panes.map { $0.displayName + ($0.isDirty ? " •" : "") },
                        selected: max(0, selected),
                        enabledPaths: panes.map { $0.url != nil })
        columnButton?.state = pane.textView.columnModeEnabled ? .on : .off
        wrapButton?.state = pane.wrapLines ? .on : .off
        updateStatus()
    }

    private func updateStatus() {
        guard let pane = currentPane else { return }
        let (line, column) = pane.caretLineColumn
        statusLine.stringValue = "行 \(line)，列 \(column)"
        statusEncoding.stringValue = pane.encodingName
        statusEnding.stringValue = pane.lineEnding == "\r\n" ? "CRLF" : (pane.lineEnding == "\r" ? "CR" : "LF")
        if let item = statusLanguage.itemArray.first(where: { ($0.representedObject as? String) == pane.language.rawValue }) {
            statusLanguage.select(item)
        }
        statusLength.stringValue = "\((pane.textView.string as NSString).length) 字符"
        statusPath.stringValue = pane.url?.path ?? "未命名"
        statusPath.toolTip = pane.url?.path
    }

    // MARK: - 文件

    @objc func newTabAction(_ sender: Any?) { _ = newTab() }

    /// 统一弹出文件面板：先激活应用并让主窗口成为 key window，
    /// 避免应用处于后台时弹出的面板永远拿不到键盘焦点（表现为“卡死”）。
    /// 同一时间只允许一个面板存在，重复触发时把已有面板拉到前面。
    private func present(_ panel: NSSavePanel, completion: @escaping (NSApplication.ModalResponse) -> Void) {
        if activeFilePanel != nil {
            // 已有面板在显示：直接忽略，任何激活/置前操作都会结束模态会话。
            return
        }
        guard let window else { return }
        activeFilePanel = panel
        panel.directoryURL = panel.directoryURL ?? Self.lastDirectory()
        NSApp.activate(ignoringOtherApps: true)
        window.makeKeyAndOrderFront(nil)
        panel.begin { [weak self] response in
            self?.activeFilePanel = nil
            if response == .OK, let url = panel.url {
                UserDefaults.standard.set(url.deletingLastPathComponent().path, forKey: "NetPadLastDirectory")
            }
            completion(response)
        }
    }

    /// 上次保存/打开的目录；没有记录时落到桌面或用户主目录，避免默认到只读的根卷。
    private static func lastDirectory() -> URL? {
        let fm = FileManager.default
        if let path = UserDefaults.standard.string(forKey: "NetPadLastDirectory"),
           fm.fileExists(atPath: path) {
            return URL(fileURLWithPath: path, isDirectory: true)
        }
        let desktop = fm.homeDirectoryForCurrentUser.appendingPathComponent("Desktop", isDirectory: true)
        if fm.fileExists(atPath: desktop.path) { return desktop }
        return fm.homeDirectoryForCurrentUser
    }

    @objc func openAction(_ sender: Any?) {
        guard activeFilePanel == nil else { return }
        let panel = NSOpenPanel()
        panel.canChooseFiles = true
        panel.canChooseDirectories = false
        panel.allowsMultipleSelection = true
        present(panel) { [weak self] response in
            guard response == .OK else { return }
            self?.openURLs(panel.urls)
        }
    }

    func openURLs(_ urls: [URL]) {
        for url in urls {
            if let pane = currentPane, pane.url == nil, !pane.isDirty, pane.textView.string.isEmpty {
                do { try pane.load(url: url) } catch { showError(error) }
            } else {
                _ = newTab(url: url)
            }
        }
        paneStateChanged()
    }

    @objc func saveAction(_ sender: Any?) {
        guard activeFilePanel == nil, let pane = currentPane else { return }
        _ = save(pane: pane, saveAs: false)
    }

    @objc func saveAsAction(_ sender: Any?) {
        guard activeFilePanel == nil, let pane = currentPane else { return }
        _ = save(pane: pane, saveAs: true)
    }

    @discardableResult
    func save(pane: EditorPane, saveAs: Bool) -> Bool {
        if pane.url == nil || saveAs {
            let panel = NSSavePanel()
            panel.canCreateDirectories = true
            panel.nameFieldStringValue = pane.url?.lastPathComponent ?? "未命名.txt"
            if let dir = pane.url?.deletingLastPathComponent() { panel.directoryURL = dir }
            present(panel) { [weak self] response in
                guard response == .OK, let url = panel.url else { return }
                do {
                    try pane.save(to: url)
                    pane.setLanguage(Language.detect(url: url, text: pane.textView.string), force: false)
                    self?.paneStateChanged()
                } catch { self?.showError(error) }
            }
            return true
        }
        do {
            try pane.save(to: pane.url!)
            paneStateChanged()
            return true
        } catch {
            showError(error)
            return false
        }
    }

    @objc func printAction(_ sender: Any?) {
        guard let pane = currentPane else { return }
        let info = NSPrintInfo.shared
        info.horizontalPagination = .fit
        info.verticalPagination = .automatic
        let operation = NSPrintOperation(view: pane.textView, printInfo: info)
        operation.runModal(for: window!, delegate: nil, didRun: nil, contextInfo: nil)
    }

    // MARK: - 查找 / 替换

    private func wireFindBar() {
        findBar.onNext = { [weak self] in self?.findNext(backwards: false) }
        findBar.onPrevious = { [weak self] in self?.findNext(backwards: true) }
        findBar.onReplace = { [weak self] in self?.replaceCurrent() }
        findBar.onReplaceAll = { [weak self] in self?.replaceAll() }
        findBar.onClose = { [weak self] in
            self?.findBar.isHidden = true
            if let pane = self?.currentPane { self?.window?.makeFirstResponder(pane.textView) }
        }
        for control in [findBar.searchField, findBar.replaceField] {
            control.target = self
            control.action = #selector(findFieldChanged(_:))
        }
    }

    @objc func showFindAction(_ sender: Any?) { showFind(replace: false) }
    @objc func showReplaceAction(_ sender: Any?) { showFind(replace: true) }

    func showFind(replace: Bool) {
        findBar.isHidden = false
        findBar.replaceField.isHidden = !replace
        findBar.replaceButton.isHidden = !replace
        findBar.replaceAllButton.isHidden = !replace
        findBar.setReplaceMode(replace)
        window?.makeFirstResponder(findBar.searchField)
        updateFindCount()
    }

    @objc private func findFieldChanged(_ sender: Any?) { updateFindCount() }

    private func searchRegex() -> NSRegularExpression? {
        var pattern = findBar.query
        guard !pattern.isEmpty else { return nil }
        if findBar.wholeWord {
            pattern = "\\b\(NSRegularExpression.escapedPattern(for: pattern))\\b"
        }
        var options: NSRegularExpression.Options = []
        if !findBar.caseSensitive { options.insert(.caseInsensitive) }
        return try? NSRegularExpression(pattern: pattern, options: options)
    }

    private func simpleOptions() -> NSString.CompareOptions {
        var options: NSString.CompareOptions = []
        if !findBar.caseSensitive { options.insert(.caseInsensitive) }
        if findBar.wholeWord { options.insert(.regularExpression) }
        return options
    }

    private func findRange(backwards: Bool) -> NSRange? {
        guard let pane = currentPane else { return nil }
        let text = pane.textView.string
        let ns = text as NSString
        let full = NSRange(location: 0, length: ns.length)
        let selection = pane.textView.selectedRange()
        let query = findBar.query
        guard !query.isEmpty else { return nil }

        if findBar.usesRegex || findBar.wholeWord {
            guard let regex = searchRegex() else { return nil }
            let matches = regex.matches(in: text, range: full)
            if backwards {
                if let match = matches.last(where: { $0.range.location < selection.location }) { return match.range }
                if let match = matches.last, selection.location == 0 { return match.range }
                return matches.last?.range
            }
            if let match = matches.first(where: { $0.range.location >= selection.location + selection.length }) { return match.range }
            return matches.first?.range
        }

        if backwards {
            let start = min(selection.location, ns.length)
            let before = ns.range(of: query, options: simpleOptions(), range: NSRange(location: 0, length: start))
            if before.location != NSNotFound { return before }
            return ns.range(of: query, options: simpleOptions(), range: full)
        }
        let start = min(selection.location + selection.length, ns.length)
        let after = ns.range(of: query, options: simpleOptions(), range: NSRange(location: start, length: ns.length - start))
        if after.location != NSNotFound { return after }
        return ns.range(of: query, options: simpleOptions(), range: full)
    }

    func findNext(backwards: Bool = false) {
        guard let pane = currentPane else { return }
        if findBar.isHidden { showFind(replace: false) }
        guard let range = findRange(backwards: backwards) else {
            findBar.statusLabel.stringValue = "未找到"
            NSSound.beep()
            return
        }
        pane.textView.setSelectedRange(range)
        pane.textView.scrollRangeToVisible(range)
        window?.makeFirstResponder(pane.textView)
        updateFindCount()
    }

    @objc func findNextAction(_ sender: Any?) { findNext(backwards: false) }
    @objc func findPreviousAction(_ sender: Any?) { findNext(backwards: true) }

    func editorContextMenuItems() -> [NSMenuItem] {
        func make(_ title: String, _ action: Selector) -> NSMenuItem {
            let item = NSMenuItem(title: title, action: action, keyEquivalent: "")
            item.target = self
            return item
        }
        return [
            make("在选中行末追加…", #selector(appendToLinesAction(_:))),
            make("过滤选中行…", #selector(filterLinesAction(_:))),
            make("反转选中行", #selector(reverseLinesAction(_:))),
            make("转为大写", #selector(uppercaseAction(_:))),
            make("转为小写", #selector(lowercaseAction(_:)))
        ]
    }

    func currentFindCount() -> Int {
        guard let pane = currentPane, !findBar.query.isEmpty else { return 0 }
        let text = pane.textView.string
        let full = NSRange(location: 0, length: (text as NSString).length)
        if findBar.usesRegex || findBar.wholeWord, let regex = searchRegex() {
            return regex.numberOfMatches(in: text, range: full)
        }
        var count = 0
        var range = full
        while range.length > 0 {
            let found = (text as NSString).range(of: findBar.query, options: simpleOptions(), range: range)
            if found.location == NSNotFound { break }
            count += 1
            let next = found.location + max(1, found.length)
            if next >= full.length { break }
            range = NSRange(location: next, length: full.length - next)
        }
        return count
    }

    private func updateFindCount() {
        guard let pane = currentPane, !findBar.query.isEmpty else {
            findBar.statusLabel.stringValue = ""
            return
        }
        let text = pane.textView.string
        let full = NSRange(location: 0, length: (text as NSString).length)
        var count = 0
        if findBar.usesRegex || findBar.wholeWord, let regex = searchRegex() {
            count = regex.numberOfMatches(in: text, range: full)
        } else {
            var range = full
            while range.length > 0 {
                let found = (text as NSString).range(of: findBar.query, options: simpleOptions(), range: range)
                if found.location == NSNotFound { break }
                count += 1
                let next = found.location + max(1, found.length)
                if next >= full.length { break }
                range = NSRange(location: next, length: full.length - next)
            }
        }
        findBar.statusLabel.stringValue = count == 0 ? "无匹配" : "\(count) 处"
    }

    private func replaceCurrent() {
        guard let pane = currentPane, let range = findRange(backwards: false) else { return }
        let text = pane.textView.string as NSString
        let replacement: String
        if findBar.usesRegex, let regex = searchRegex() {
            let match = regex.firstMatch(in: pane.textView.string, range: range)
            replacement = match.map { regex.replacementString(for: $0, in: pane.textView.string, offset: 0, template: findBar.replacement) } ?? findBar.replacement
        } else {
            replacement = findBar.replacement
        }
        pane.textView.insertText(replacement, replacementRange: range)
        findNext(backwards: false)
        _ = text
        updateFindCount()
    }

    private func replaceAll() {
        guard let pane = currentPane, !findBar.query.isEmpty else { return }
        let text = pane.textView.string
        let full = NSRange(location: 0, length: (text as NSString).length)
        var matches: [NSRange] = []
        if findBar.usesRegex || findBar.wholeWord, let regex = searchRegex() {
            matches = regex.matches(in: text, range: full).map { $0.range }
        } else {
            var range = full
            while range.length > 0 {
                let found = (text as NSString).range(of: findBar.query, options: simpleOptions(), range: range)
                if found.location == NSNotFound { break }
                matches.append(found)
                let next = found.location + max(1, found.length)
                if next >= full.length { break }
                range = NSRange(location: next, length: full.length - next)
            }
        }
        guard !matches.isEmpty else { findBar.statusLabel.stringValue = "无匹配"; return }
        for match in matches.reversed() {
            let replacement: String
            if findBar.usesRegex, let regex = searchRegex() {
                let result = regex.firstMatch(in: text, range: match)
                replacement = result.map { regex.replacementString(for: $0, in: text, offset: 0, template: findBar.replacement) } ?? findBar.replacement
            } else {
                replacement = findBar.replacement
            }
            pane.textView.insertText(replacement, replacementRange: match)
        }
        updateFindCount()
    }

    // MARK: - 语言 / 视图

    @objc private func statusLanguageChanged(_ sender: NSPopUpButton) {
        guard let raw = sender.selectedItem?.representedObject as? String,
              let language = Language(rawValue: raw),
              let pane = currentPane else { return }
        pane.setLanguage(language, force: true)
        paneStateChanged()
    }

    @objc private func languageChanged(_ sender: NSPopUpButton) {
        guard let raw = sender.selectedItem?.representedObject as? String,
              let language = Language(rawValue: raw), let pane = currentPane else { return }
        pane.setLanguage(language)
        paneStateChanged()
    }

    func setLanguage(_ language: Language) {
        currentPane?.setLanguage(language)
        paneStateChanged()
    }

    @objc private func toggleColumnMode(_ sender: NSButton) {
        guard let pane = currentPane else { return }
        pane.textView.columnModeEnabled.toggle()
        sender.state = pane.textView.columnModeEnabled ? .on : .off
    }

    func toggleColumnMode() {
        guard let pane = currentPane else { return }
        pane.textView.columnModeEnabled.toggle()
        let selected = tabView.indexOfTabViewItem(tabView.selectedTabViewItem ?? NSTabViewItem())
        tabStrip.reload(labels: panes.map { $0.displayName + ($0.isDirty ? " •" : "") },
                        selected: max(0, selected),
                        enabledPaths: panes.map { $0.url != nil })
        columnButton?.state = pane.textView.columnModeEnabled ? .on : .off
    }

    @objc private func toggleWrap(_ sender: NSButton) {
        guard let pane = currentPane else { return }
        pane.wrapLines.toggle()
        sender.state = pane.wrapLines ? .on : .off
    }

    func toggleWrap() {
        guard let pane = currentPane else { return }
        pane.wrapLines.toggle()
        wrapButton?.state = pane.wrapLines ? .on : .off
    }

    func toggleLineNumbers() {
        guard let pane = currentPane else { return }
        pane.showLineNumbers.toggle()
    }

    func changeFontSize(delta: CGFloat) {
        guard let pane = currentPane else { return }
        let size = max(8, min(32, pane.textView.theme.editorFont.pointSize + delta))
        let font = NSFont(name: pane.textView.theme.editorFont.fontName, size: size) ?? NSFont.monospacedSystemFont(ofSize: size, weight: .regular)
        let theme = pane.textView.theme
        // 主题字体只影响当前标签，保持配色不变。
        let newTheme = EditorTheme(
            isDark: theme.isDark, background: theme.background, foreground: theme.foreground,
            comment: theme.comment, keyword: theme.keyword, section: theme.section,
            string: theme.string, number: theme.number, ip: theme.ip, function: theme.function,
            selection: theme.selection, caret: theme.caret, currentLine: theme.currentLine,
            gutterBackground: theme.gutterBackground, gutterText: theme.gutterText,
            gutterCurrent: theme.gutterCurrent, editorFont: font
        )
        pane.textView.theme = newTheme
        pane.applyTheme()
    }

    func resetFontSize() {
        guard let pane = currentPane else { return }
        var theme = pane.textView.theme
        let size: CGFloat = theme.isDark ? 13 : 13
        let font = NSFont(name: "SF Mono", size: size) ?? NSFont.monospacedSystemFont(ofSize: size, weight: .regular)
        let newTheme = EditorTheme(
            isDark: theme.isDark, background: theme.background, foreground: theme.foreground,
            comment: theme.comment, keyword: theme.keyword, section: theme.section,
            string: theme.string, number: theme.number, ip: theme.ip, function: theme.function,
            selection: theme.selection, caret: theme.caret, currentLine: theme.currentLine,
            gutterBackground: theme.gutterBackground, gutterText: theme.gutterText,
            gutterCurrent: theme.gutterCurrent, editorFont: font
        )
        theme = newTheme
        pane.textView.theme = theme
        pane.applyTheme()
    }

    // MARK: - 大小写 / 行工具

    func applyAppearanceToPanes() {
        for pane in panes { pane.applyTheme(); pane.textView.needsDisplay = true }
    }

    @objc func uppercaseAction(_ sender: Any?) { currentPane?.convertCase(upper: true) }
    @objc func lowercaseAction(_ sender: Any?) { currentPane?.convertCase(upper: false) }

    @objc func duplicateLineAction(_ sender: Any?) { currentPane?.duplicateLine() }
    @objc func deleteLineAction(_ sender: Any?) { currentPane?.deleteLine() }
    @objc func moveLineUpAction(_ sender: Any?) { currentPane?.moveLine(up: true) }
    @objc func moveLineDownAction(_ sender: Any?) { currentPane?.moveLine(up: false) }
    @objc func joinLinesAction(_ sender: Any?) { currentPane?.joinLines() }
    @objc func sortAscendingAction(_ sender: Any?) { currentPane?.sortLines(ascending: true) }
    @objc func sortDescendingAction(_ sender: Any?) { currentPane?.sortLines(ascending: false) }
    @objc func removeDuplicateLinesAction(_ sender: Any?) { currentPane?.removeDuplicateLines() }
    @objc func removeEmptyLinesAction(_ sender: Any?) { currentPane?.removeEmptyLines() }
    @objc func trimTrailingAction(_ sender: Any?) { currentPane?.trimTrailingWhitespace() }
    @objc func alignEqualsAction(_ sender: Any?) { currentPane?.alignEquals() }
    @objc func toggleCommentAction(_ sender: Any?) { currentPane?.toggleComment() }
    @objc func copyColumnAction(_ sender: Any?) { currentPane?.copyColumn() }
    @objc func convertToMultiCursorAction(_ sender: Any?) { currentPane?.convertToMultiCursor() }

    @objc func titleCaseAction(_ sender: Any?) { currentPane?.convertCase(mode: .title) }

    @objc func appendToLinesAction(_ sender: Any?) {
        let alert = NSAlert()
        alert.messageText = "在选中行末追加"
        alert.informativeText = "对选中的每一行（含当前行）末尾追加文本，空行自动跳过。"
        let field = NSTextField(string: "")
        field.placeholderString = "要追加的内容"
        let space = NSButton(checkboxWithTitle: "自动补一个空格", target: nil, action: nil)
        space.state = .on
        let stack = NSStackView(views: [field, space])
        stack.orientation = .vertical
        stack.spacing = 8
        stack.frame = NSRect(x: 0, y: 0, width: 320, height: 56)
        field.widthAnchor.constraint(equalToConstant: 320).isActive = true
        alert.accessoryView = stack
        alert.addButton(withTitle: "确定")
        alert.addButton(withTitle: "取消")
        guard alert.runModal() == .alertFirstButtonReturn else { return }
        _ = currentPane?.appendToLines(field.stringValue, addSpace: space.state == .on)
        paneStateChanged()
    }

    @objc func filterLinesAction(_ sender: Any?) {
        let alert = NSAlert()
        alert.messageText = "过滤选中行"
        let field = NSTextField(string: "")
        field.placeholderString = "包含的文本或正则"
        let regex = NSButton(checkboxWithTitle: "使用正则", target: nil, action: nil)
        let invert = NSButton(checkboxWithTitle: "反向（删除匹配行）", target: nil, action: nil)
        let stack = NSStackView(views: [field, regex, invert])
        stack.orientation = .vertical
        stack.spacing = 6
        stack.frame = NSRect(x: 0, y: 0, width: 320, height: 76)
        field.widthAnchor.constraint(equalToConstant: 320).isActive = true
        alert.accessoryView = stack
        alert.addButton(withTitle: "确定")
        alert.addButton(withTitle: "取消")
        guard alert.runModal() == .alertFirstButtonReturn else { return }
        currentPane?.filterLines(keyword: field.stringValue, invert: invert.state == .on, regex: regex.state == .on)
        paneStateChanged()
    }

    @objc func reverseLinesAction(_ sender: Any?) { currentPane?.reverseLines(); paneStateChanged() }
    @objc func stripLeadingAction(_ sender: Any?) { currentPane?.stripLeadingWhitespace(); paneStateChanged() }
    @objc func tabsToSpacesAction(_ sender: Any?) { currentPane?.tabsToSpaces(width: appDelegate?.tabWidth ?? 4); paneStateChanged() }
    @objc func spacesToTabsAction(_ sender: Any?) { currentPane?.spacesToTabs(width: appDelegate?.tabWidth ?? 4); paneStateChanged() }

    @objc func columnInsertAction(_ sender: Any?) {
        textPrompt(title: "在列选区插入", message: "文本会插入到每一行选区起点。") { [weak self] value in
            self?.currentPane?.columnInsert(value)
            self?.paneStateChanged()
        }
    }

    @objc func columnDeleteAction(_ sender: Any?) {
        currentPane?.columnDelete()
        paneStateChanged()
    }

    @objc func columnFillAction(_ sender: Any?) {
        textPrompt(title: "填充列选区", message: "用输入文本替换每一行的列选区。") { [weak self] value in
            self?.currentPane?.columnFill(value)
            self?.paneStateChanged()
        }
    }

    private func textPrompt(title: String, message: String, completion: @escaping (String) -> Void) {
        let alert = NSAlert()
        alert.messageText = title
        alert.informativeText = message
        let field = NSTextField(string: "")
        field.frame = NSRect(x: 0, y: 0, width: 280, height: 24)
        alert.accessoryView = field
        alert.addButton(withTitle: "确定")
        alert.addButton(withTitle: "取消")
        guard alert.runModal() == .alertFirstButtonReturn else { return }
        completion(field.stringValue)
    }

    @objc func addLineNumbersAction(_ sender: Any?) {
        let alert = NSAlert()
        alert.messageText = "批量添加行号"
        alert.informativeText = "输入起始编号与补零位数。"
        let start = NSTextField(string: "1")
        let padding = NSTextField(string: "0")
        let stack = NSStackView(views: [NSTextField(labelWithString: "起始"), start,
                                        NSTextField(labelWithString: "补零位数"), padding])
        stack.orientation = .horizontal
        stack.spacing = 8
        stack.frame = NSRect(x: 0, y: 0, width: 260, height: 28)
        start.widthAnchor.constraint(equalToConstant: 60).isActive = true
        padding.widthAnchor.constraint(equalToConstant: 60).isActive = true
        alert.accessoryView = stack
        alert.addButton(withTitle: "确定")
        alert.addButton(withTitle: "取消")
        guard alert.runModal() == .alertFirstButtonReturn else { return }
        currentPane?.addLineNumbers(start: Int(start.stringValue) ?? 1, padding: Int(padding.stringValue) ?? 0)
    }

    @objc func addAffixAction(_ sender: Any?) {
        let alert = NSAlert()
        alert.messageText = "批量添加前缀 / 后缀"
        alert.informativeText = "对选中行（未选中则全文）逐行处理。"
        let prefix = NSTextField(string: "")
        let suffix = NSTextField(string: "")
        let stack = NSStackView(views: [NSTextField(labelWithString: "前缀"), prefix,
                                        NSTextField(labelWithString: "后缀"), suffix])
        stack.orientation = .horizontal
        stack.spacing = 8
        stack.frame = NSRect(x: 0, y: 0, width: 360, height: 28)
        prefix.widthAnchor.constraint(equalToConstant: 100).isActive = true
        suffix.widthAnchor.constraint(equalToConstant: 100).isActive = true
        alert.accessoryView = stack
        alert.addButton(withTitle: "确定")
        alert.addButton(withTitle: "取消")
        guard alert.runModal() == .alertFirstButtonReturn else { return }
        currentPane?.addAffix(prefix: prefix.stringValue, suffix: suffix.stringValue)
    }

    func applyPreferences(tabWidth: Int, wrapLines: Bool, showLineNumbers: Bool) {
        for pane in panes {
            pane.tabWidth = tabWidth
            pane.textView.tabWidth = CGFloat(tabWidth)
            pane.wrapLines = wrapLines
            pane.showLineNumbers = showLineNumbers
            pane.applyTheme()
        }
        wrapButton?.state = wrapLines ? .on : .off
    }

    // MARK: - JSON

    @objc func formatJSONAction(_ sender: Any?) { transformJSON(format: true) }
    @objc func minifyJSONAction(_ sender: Any?) { transformJSON(format: false) }

    private func transformJSON(format: Bool) {
        guard let pane = currentPane else { return }
        let full = NSRange(location: 0, length: (pane.textView.string as NSString).length)
        let selection = pane.textView.selectedRange()
        let range = selection.length > 0 ? selection : full
        let source = (pane.textView.string as NSString).substring(with: range)
        do {
            let result = try format ? JSONTools.format(source, indentWidth: pane.tabWidth) : JSONTools.minify(source)
            pane.textView.insertText(result, replacementRange: range)
            paneStateChanged()
        } catch {
            let alert = NSAlert()
            alert.messageText = "JSON 格式错误"
            alert.informativeText = error.localizedDescription
            alert.addButton(withTitle: "好")
            alert.runModal()
        }
    }

    // MARK: - 导航 / 其他

    @objc func goToLineAction(_ sender: Any?) {
        guard let pane = currentPane else { return }
        let alert = NSAlert()
        alert.messageText = "转到行"
        alert.informativeText = "输入行号（1 开始）。"
        let field = NSTextField(string: "\(pane.caretLineColumn.0)")
        field.frame = NSRect(x: 0, y: 0, width: 180, height: 24)
        alert.accessoryView = field
        alert.addButton(withTitle: "跳转")
        alert.addButton(withTitle: "取消")
        guard alert.runModal() == .alertFirstButtonReturn, let line = Int(field.stringValue), line > 0 else { return }
        let target = pane.textView.lineRange(forLine: line - 1)
        pane.textView.setSelectedRange(NSRange(location: target.location, length: 0))
        pane.textView.scrollRangeToVisible(target)
        window?.makeFirstResponder(pane.textView)
    }

    @objc func selectAllAction(_ sender: Any?) { currentPane?.textView.selectAll(nil) }

    @objc func aboutAction(_ sender: Any?) {
        NSApp.orderFrontStandardAboutPanel(options: [
            .applicationName: "NetPad",
            .applicationVersion: appDelegate?.version ?? "0.9.19",
            .credits: NSAttributedString(string: "NetPad 原生 macOS 版\nSwift + AppKit + NSTextView\n网络工程师的轻量纯文本编辑器")
        ])
    }

    private func showInlineError(_ message: String) {
        let alert = NSAlert()
        alert.messageText = message
        alert.addButton(withTitle: "好")
        if let window { alert.beginSheetModal(for: window) { _ in } } else { alert.runModal() }
    }

    func showError(_ error: Error) {
        let alert = NSAlert()
        alert.messageText = "操作失败"
        alert.informativeText = error.localizedDescription
        alert.addButton(withTitle: "好")
        if let window { alert.beginSheetModal(for: window) { _ in } } else { alert.runModal() }
    }

    // MARK: - 会话

    func sessionSnapshot() -> SessionSnapshot {
        let tabs = panes.map { pane -> SessionTab in
            SessionTab(
                path: pane.url?.path,
                text: (pane.url == nil || pane.isDirty) ? pane.textView.string : nil,
                language: pane.language.rawValue,
                encodingName: pane.encodingName,
                lineEnding: pane.lineEnding,
                dirty: pane.isDirty,
                caret: pane.textView.selectedRange().location
            )
        }
        let index = tabView.indexOfTabViewItem(tabView.selectedTabViewItem ?? NSTabViewItem())
        return SessionSnapshot(tabs: tabs, selected: max(0, index), version: appDelegate?.version ?? "0.9.19")
    }

    func restore(_ snapshot: SessionSnapshot) {
        guard !snapshot.tabs.isEmpty else { return }
        while tabView.numberOfTabViewItems > 0 {
            tabView.removeTabViewItem(tabView.tabViewItem(at: 0))
        }
        panes.removeAll()
        for tab in snapshot.tabs {
            let pane = newTab()
            if let path = tab.path, FileManager.default.fileExists(atPath: path) {
                do { try pane.load(url: URL(fileURLWithPath: path)) } catch { }
            }
            if let text = tab.text {
                pane.textView.string = text
                pane.textView.rebuildLineIndex()
                pane.isDirty = tab.dirty
            }
            if let language = Language(rawValue: tab.language) { pane.setLanguage(language, force: true) }
            pane.encodingName = tab.encodingName
            pane.lineEnding = tab.lineEnding
            pane.textView.setSelectedRange(NSRange(location: min(tab.caret, (pane.textView.string as NSString).length), length: 0))
        }
        let index = min(max(0, snapshot.selected), panes.count - 1)
        tabView.selectTabViewItem(at: index)
        paneStateChanged()
    }

    func saveSession() {
        appDelegate?.saveSession(sessionSnapshot())
    }

    func windowWillClose(_ notification: Notification) {
        saveSession()
        appDelegate?.windowDidClose(self)
    }

    func windowDidBecomeKey(_ notification: Notification) {
        paneStateChanged()
    }
}
