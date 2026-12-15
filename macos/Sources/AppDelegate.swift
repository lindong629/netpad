import AppKit

final class AppDelegate: NSObject, NSApplicationDelegate {
    var controllers: [MainWindowController] = []
    let version = Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String ?? "0.9.19"
    var tabWidth = 4
    var wrapLines = true
    var showLineNumbers = true
    private var sessionTimer: Timer?
    private var pendingOpenURLs: [URL] = []

    func applicationDidFinishLaunching(_ notification: Notification) {
        let savedAppearance = UserDefaults.standard.string(forKey: "NetPadAppearance") ?? "light"
        switch savedAppearance {
        case "dark": NSApp.appearance = NSAppearance(named: .darkAqua)
        case "system": NSApp.appearance = nil
        default: NSApp.appearance = NSAppearance(named: .aqua)
        }
        NSApp.setActivationPolicy(.regular)
        loadPreferences()
        buildMenus()
        installModalShortcutGuard()
        let controller = MainWindowController(appDelegate: self)
        controllers.append(controller)
        controller.showWindow(nil)
        controller.window?.makeKeyAndOrderFront(nil)
        controller.focusCurrentEditor()
        for arg in CommandLine.arguments.dropFirst() where !arg.hasPrefix("-") {
            let url = URL(fileURLWithPath: arg)
            if FileManager.default.fileExists(atPath: url.path) { pendingOpenURLs.append(url) }
        }
        if !pendingOpenURLs.isEmpty {
            controller.openURLs(pendingOpenURLs)
            pendingOpenURLs.removeAll()
        } else if let session = SessionStore.load() {
            controller.restore(session)
        }
        NSApp.activate(ignoringOtherApps: true)
        if ProcessInfo.processInfo.environment["NETPAD_AUTOTEST"] == "1" {
            DispatchQueue.main.asyncAfter(deadline: .now() + 1.5) {
                let result = AutoTest.run(controller: controller)
                try? result.write(toFile: "/tmp/netpad_autotest.txt", atomically: true, encoding: .utf8)
                NSApp.terminate(nil)
            }
        }
        sessionTimer = Timer.scheduledTimer(withTimeInterval: 20, repeats: true) { [weak self] _ in
            self?.saveAllSessions()
        }
    }

    func applicationWillTerminate(_ notification: Notification) {
        sessionTimer?.invalidate()
        saveAllSessions()
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }
    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
        saveAllSessions()
        return .terminateNow
    }

    func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows flag: Bool) -> Bool {
        if !flag, let controller = controllers.first {
            controller.showWindow(nil)
            return true
        }
        return false
    }

    func application(_ sender: NSApplication, openFiles filenames: [String]) {
        let urls = filenames.map { URL(fileURLWithPath: $0) }
        if controllers.isEmpty {
            pendingOpenURLs.append(contentsOf: urls)
        } else {
            currentController?.openURLs(urls)
        }
        sender.reply(toOpenOrPrint: .success)
    }

    var currentController: MainWindowController? {
        if let controller = NSApp.keyWindow?.windowController as? MainWindowController {
            return controller
        }
        return controllers.last
    }

    func windowDidClose(_ controller: MainWindowController) {
        controllers.removeAll { $0 === controller }
    }

    func saveAllSessions() {
        guard let controller = controllers.first else {
            SessionStore.save(SessionSnapshot(tabs: [], selected: 0, version: version))
            return
        }
        saveSession(controller.sessionSnapshot())
    }

    func saveSession(_ snapshot: SessionSnapshot) {
        SessionStore.save(snapshot)
    }

    private func loadPreferences() {
        let defaults = UserDefaults.standard
        tabWidth = defaults.object(forKey: "NativeTabWidth") as? Int ?? 4
        wrapLines = defaults.object(forKey: "NativeWrapLines") as? Bool ?? true
        showLineNumbers = defaults.object(forKey: "NativeShowLineNumbers") as? Bool ?? true
    }

    // MARK: - 菜单

    private func buildMenus() {
        let main = NSMenu()
        NSApp.mainMenu = main

        let appItem = NSMenuItem()
        main.addItem(appItem)
        let appMenu = NSMenu()
        appItem.submenu = appMenu
        appMenu.addItem(item("关于 NetPad", #selector(aboutAction(_:)), ""))
        appMenu.addItem(NSMenuItem.separator())
        appMenu.addItem(item("设置…", #selector(showSettingsAction(_:)), ","))
        appMenu.addItem(NSMenuItem.separator())
        let services = NSMenu(title: "服务")
        let servicesItem = NSMenuItem(title: "服务", action: nil, keyEquivalent: "")
        servicesItem.submenu = services
        appMenu.addItem(servicesItem)
        NSApp.servicesMenu = services
        appMenu.addItem(NSMenuItem.separator())
        let hide = item("隐藏 NetPad", #selector(NSApplication.hide(_:)), "h")
        hide.target = NSApp
        appMenu.addItem(hide)
        let hideOthers = item("隐藏其他", #selector(NSApplication.hideOtherApplications(_:)), "H")
        hideOthers.keyEquivalentModifierMask = [.command, .option]
        hideOthers.target = NSApp
        appMenu.addItem(hideOthers)
        let showAll = item("显示全部", #selector(NSApplication.unhideAllApplications(_:)), "")
        showAll.target = NSApp
        appMenu.addItem(showAll)
        appMenu.addItem(NSMenuItem.separator())
        let quit = item("退出 NetPad", #selector(NSApplication.terminate(_:)), "q")
        quit.target = NSApp
        appMenu.addItem(quit)

        let fileItem = NSMenuItem()
        main.addItem(fileItem)
        let fileMenu = NSMenu(title: "文件")
        fileItem.submenu = fileMenu
        fileMenu.addItem(item("新建标签页", #selector(newTabAction(_:)), "n"))
        fileMenu.addItem(item("打开…", #selector(openAction(_:)), "o"))
        fileMenu.addItem(NSMenuItem.separator())
        fileMenu.addItem(item("保存", #selector(saveAction(_:)), "s"))
        fileMenu.addItem(item("另存为…", #selector(saveAsAction(_:)), "S"))
        fileMenu.addItem(NSMenuItem.separator())
        fileMenu.addItem(item("关闭标签页", #selector(closeTabAction(_:)), "w"))
        fileMenu.addItem(item("打印…", #selector(printAction(_:)), "p"))

        let editItem = NSMenuItem()
        main.addItem(editItem)
        let editMenu = NSMenu(title: "编辑")
        editItem.submenu = editMenu
        editMenu.addItem(item("撤销", Selector(("undo:")) , "z", useResponder: true))
        editMenu.addItem(item("重做", Selector(("redo:")), "Z", useResponder: true))
        editMenu.addItem(NSMenuItem.separator())
        editMenu.addItem(item("剪切", Selector(("cut:")), "x", useResponder: true))
        editMenu.addItem(item("复制", Selector(("copy:")), "c", useResponder: true))
        editMenu.addItem(item("粘贴", Selector(("paste:")), "v", useResponder: true))
        editMenu.addItem(item("删除", Selector(("delete:")), "", useResponder: true))
        editMenu.addItem(item("全选", #selector(selectAllAction(_:)), "a"))
        editMenu.addItem(NSMenuItem.separator())
        editMenu.addItem(item("查找…", #selector(showFindAction(_:)), "f"))
        editMenu.addItem(item("替换…", #selector(showReplaceAction(_:)), "F"))
        editMenu.addItem(item("查找下一个", #selector(findNextAction(_:)), ""))
        editMenu.addItem(item("查找上一个", #selector(findPreviousAction(_:)), "F"))
        editMenu.addItem(item("转到行…", #selector(goToLineAction(_:)), "g"))
        editMenu.addItem(NSMenuItem.separator())
        editMenu.addItem(item("转为大写", #selector(uppercaseAction(_:)), "U"))
        editMenu.addItem(item("转为小写", #selector(lowercaseAction(_:)), "u"))
        editMenu.addItem(item("首字母大写", #selector(titleCaseAction(_:)), ""))
        editMenu.addItem(item("在选中行末追加…", #selector(appendToLinesAction(_:)), ""))
        editMenu.addItem(item("切换行注释", #selector(toggleCommentAction(_:)), "/"))

        let viewItem = NSMenuItem()
        main.addItem(viewItem)
        let viewMenu = NSMenu(title: "视图")
        viewItem.submenu = viewMenu
        viewMenu.addItem(item("自动换行", #selector(toggleWrapAction(_:)), "W"))
        viewMenu.addItem(item("显示行号", #selector(toggleLineNumbersAction(_:)), "L"))
        viewMenu.addItem(NSMenuItem.separator())
        viewMenu.addItem(item("放大字号", #selector(zoomInAction(_:)), "="))
        viewMenu.addItem(item("缩小字号", #selector(zoomOutAction(_:)), "-"))
        viewMenu.addItem(item("复位字号", #selector(zoomResetAction(_:)), "0"))
        viewMenu.addItem(NSMenuItem.separator())
        let appearanceItem = NSMenuItem()
        appearanceItem.title = "外观"
        let appearanceMenu = NSMenu(title: "外观")
        appearanceMenu.addItem(item("浅色", #selector(setLightAppearanceAction(_:)), ""))
        appearanceMenu.addItem(item("深色", #selector(setDarkAppearanceAction(_:)), ""))
        appearanceMenu.addItem(item("跟随系统", #selector(setSystemAppearanceAction(_:)), ""))
        appearanceItem.submenu = appearanceMenu
        viewMenu.addItem(appearanceItem)
        viewMenu.addItem(NSMenuItem.separator())
        let full = item("进入全屏", #selector(NSWindow.toggleFullScreen(_:)), "f")
        full.keyEquivalentModifierMask = [.command, .control]
        viewMenu.addItem(full)

        let tabsItem = NSMenuItem(title: "标签页", action: nil, keyEquivalent: "")
        let tabsMenu = NSMenu(title: "标签页")
        tabsMenu.addItem(item("下一个标签页", #selector(nextTabAction(_:)), "\t", modifiers: [.control]))
        tabsMenu.addItem(item("上一个标签页", #selector(previousTabAction(_:)), "\t", modifiers: [.control, .shift]))
        tabsMenu.addItem(NSMenuItem.separator())
        for number in 1...9 {
            let entry = item("标签页 \(number)", #selector(selectTabNumberAction(_:)), "\(number)")
            entry.tag = number
            tabsMenu.addItem(entry)
        }
        tabsItem.submenu = tabsMenu
        viewMenu.addItem(tabsItem)

        let languageItem = NSMenuItem()
        main.addItem(languageItem)
        let languageMenu = NSMenu(title: "语言")
        languageItem.submenu = languageMenu
        for language in Language.allCases {
            let entry = item(language.displayName, #selector(setLanguageAction(_:)), "")
            entry.representedObject = language.rawValue
            languageMenu.addItem(entry)
        }

        let toolsItem = NSMenuItem()
        main.addItem(toolsItem)
        let toolsMenu = NSMenu(title: "工具")
        toolsItem.submenu = toolsMenu
        toolsMenu.addItem(item("格式化 JSON", #selector(formatJSONAction(_:)), "J"))
        toolsMenu.addItem(item("压缩 JSON", #selector(minifyJSONAction(_:)), "M"))
        toolsMenu.addItem(NSMenuItem.separator())
        toolsMenu.addItem(item("复制当前行", #selector(duplicateLineAction(_:)), "d"))
        toolsMenu.addItem(item("删除当前行", #selector(deleteLineAction(_:)), "K"))
        toolsMenu.addItem(item("上移行", #selector(moveLineUpAction(_:)), "↑"))
        toolsMenu.addItem(item("下移行", #selector(moveLineDownAction(_:)), "↓"))
        toolsMenu.addItem(item("合并行", #selector(joinLinesAction(_:)), "j"))
        toolsMenu.addItem(NSMenuItem.separator())
        toolsMenu.addItem(item("排序（升序）", #selector(sortAscendingAction(_:)), "1"))
        toolsMenu.addItem(item("排序（降序）", #selector(sortDescendingAction(_:)), "2"))
        toolsMenu.addItem(item("删除重复行", #selector(removeDuplicateLinesAction(_:)), "3"))
        toolsMenu.addItem(item("删除空行", #selector(removeEmptyLinesAction(_:)), "4"))
        toolsMenu.addItem(item("去除行尾空白", #selector(trimTrailingAction(_:)), "T"))
        toolsMenu.addItem(item("添加行号…", #selector(addLineNumbersAction(_:)), ""))

        toolsMenu.addItem(item("添加前缀 / 后缀…", #selector(addAffixAction(_:)), ""))
        toolsMenu.addItem(item("过滤行…", #selector(filterLinesAction(_:)), ""))
        toolsMenu.addItem(item("反转行", #selector(reverseLinesAction(_:)), ""))
        toolsMenu.addItem(item("去除行首空白", #selector(stripLeadingAction(_:)), ""))
        toolsMenu.addItem(item("Tab 转空格", #selector(tabsToSpacesAction(_:)), ""))
        toolsMenu.addItem(item("空格转 Tab", #selector(spacesToTabsAction(_:)), ""))
        toolsMenu.addItem(item("按等号对齐", #selector(alignEqualsAction(_:)), ""))
        toolsMenu.addItem(NSMenuItem.separator())
        toolsMenu.addItem(item("列块模式", #selector(toggleColumnModeAction(_:)), "A"))
        toolsMenu.addItem(item("在列选区插入…", #selector(columnInsertAction(_:)), ""))
        toolsMenu.addItem(item("删除列选区", #selector(columnDeleteAction(_:)), ""))
        toolsMenu.addItem(item("填充列选区…", #selector(columnFillAction(_:)), ""))
        toolsMenu.addItem(item("复制列选区", #selector(copyColumnAction(_:)), "C"))
        toolsMenu.addItem(item("列选区转多光标", #selector(convertToMultiCursorAction(_:)), "M"))

        let helpItem = NSMenuItem()
        main.addItem(helpItem)
        let helpMenu = NSMenu(title: "帮助")
        helpItem.submenu = helpMenu
        helpMenu.addItem(item("快捷键", #selector(showShortcutsAction(_:)), ""))
        helpMenu.addItem(item("关于 NetPad", #selector(aboutAction(_:)), ""))

        let windowItem = NSMenuItem()
        main.addItem(windowItem)
        let windowMenu = NSMenu(title: "窗口")
        windowItem.submenu = windowMenu
        windowMenu.addItem(item("最小化", #selector(NSWindow.performMiniaturize(_:)), "m"))
        windowMenu.addItem(item("关闭窗口", #selector(NSWindow.performClose(_:)), ""))
        NSApp.windowsMenu = windowMenu
    }

    private func item(_ title: String, _ action: Selector, _ key: String, modifiers: NSEvent.ModifierFlags = [.command], useResponder: Bool = false) -> NSMenuItem {
        let item = NSMenuItem(title: title, action: action, keyEquivalent: key)
        item.keyEquivalentModifierMask = modifiers
        if !useResponder { item.target = self }
        return item
    }

    // MARK: - 快捷键守卫

    /// 文件面板（保存/打开）显示时，吞掉会触发菜单命令的组合键。
    /// 否则在面板里再按一次 ⌘S 会让面板失去输入焦点，看起来像“卡死”。
    private func installModalShortcutGuard() {
        NSEvent.addLocalMonitorForEvents(matching: .keyDown) { event in
            guard NSApp.modalWindow != nil, event.modifierFlags.contains(.command) else { return event }
            let blocked: Set<String> = ["s", "o", "n", "w", "q", "p"]
            if let chars = event.charactersIgnoringModifiers?.lowercased(), blocked.contains(chars) {
                return nil
            }
            return event
        }
    }

    // MARK: - 菜单校验

    /// 文件面板（保存/打开）以应用模态方式显示时，禁用所有菜单项，
    /// 否则在面板里按 ⌘S 之类的快捷键会结束模态会话、把按键漏进正文。
    func validateMenuItem(_ menuItem: NSMenuItem) -> Bool {
        NSApp.modalWindow == nil
    }

    // MARK: - 转发动作

    @objc private func newTabAction(_ sender: Any?) { currentController?.newTabAction(sender) }
    @objc private func openAction(_ sender: Any?) { currentController?.openAction(sender) }
    @objc private func saveAction(_ sender: Any?) { currentController?.saveAction(sender) }
    @objc private func saveAsAction(_ sender: Any?) { currentController?.saveAsAction(sender) }
    @objc private func closeTabAction(_ sender: Any?) { currentController?.closeCurrentTab() }
    @objc private func nextTabAction(_ sender: Any?) { currentController?.selectNextTab() }
    @objc private func previousTabAction(_ sender: Any?) { currentController?.selectPreviousTab() }
    @objc private func selectTabNumberAction(_ sender: NSMenuItem) { currentController?.selectTab(at: sender.tag - 1) }
    @objc private func printAction(_ sender: Any?) { currentController?.printAction(sender) }
    @objc private func showFindAction(_ sender: Any?) { currentController?.showFindAction(sender) }
    @objc private func showReplaceAction(_ sender: Any?) { currentController?.showReplaceAction(sender) }
    @objc private func findNextAction(_ sender: Any?) { currentController?.findNextAction(sender) }
    @objc private func findPreviousAction(_ sender: Any?) { currentController?.findPreviousAction(sender) }
    @objc private func goToLineAction(_ sender: Any?) { currentController?.goToLineAction(sender) }
    @objc private func uppercaseAction(_ sender: Any?) { currentController?.uppercaseAction(sender) }
    @objc private func lowercaseAction(_ sender: Any?) { currentController?.lowercaseAction(sender) }
    @objc private func toggleCommentAction(_ sender: Any?) { currentController?.toggleCommentAction(sender) }
    @objc private func duplicateLineAction(_ sender: Any?) { currentController?.duplicateLineAction(sender) }
    @objc private func deleteLineAction(_ sender: Any?) { currentController?.deleteLineAction(sender) }
    @objc private func moveLineUpAction(_ sender: Any?) { currentController?.moveLineUpAction(sender) }
    @objc private func moveLineDownAction(_ sender: Any?) { currentController?.moveLineDownAction(sender) }
    @objc private func joinLinesAction(_ sender: Any?) { currentController?.joinLinesAction(sender) }
    @objc private func sortAscendingAction(_ sender: Any?) { currentController?.sortAscendingAction(sender) }
    @objc private func sortDescendingAction(_ sender: Any?) { currentController?.sortDescendingAction(sender) }
    @objc private func removeDuplicateLinesAction(_ sender: Any?) { currentController?.removeDuplicateLinesAction(sender) }
    @objc private func removeEmptyLinesAction(_ sender: Any?) { currentController?.removeEmptyLinesAction(sender) }
    @objc private func trimTrailingAction(_ sender: Any?) { currentController?.trimTrailingAction(sender) }
    @objc private func addLineNumbersAction(_ sender: Any?) { currentController?.addLineNumbersAction(sender) }
    @objc private func appendToLinesAction(_ sender: Any?) { currentController?.appendToLinesAction(sender) }
    @objc private func filterLinesAction(_ sender: Any?) { currentController?.filterLinesAction(sender) }
    @objc private func reverseLinesAction(_ sender: Any?) { currentController?.reverseLinesAction(sender) }
    @objc private func stripLeadingAction(_ sender: Any?) { currentController?.stripLeadingAction(sender) }
    @objc private func tabsToSpacesAction(_ sender: Any?) { currentController?.tabsToSpacesAction(sender) }
    @objc private func spacesToTabsAction(_ sender: Any?) { currentController?.spacesToTabsAction(sender) }
    @objc private func columnInsertAction(_ sender: Any?) { currentController?.columnInsertAction(sender) }
    @objc private func columnDeleteAction(_ sender: Any?) { currentController?.columnDeleteAction(sender) }
    @objc private func columnFillAction(_ sender: Any?) { currentController?.columnFillAction(sender) }
    @objc private func titleCaseAction(_ sender: Any?) { currentController?.titleCaseAction(sender) }
    @objc private func addAffixAction(_ sender: Any?) { currentController?.addAffixAction(sender) }
    @objc private func alignEqualsAction(_ sender: Any?) { currentController?.alignEqualsAction(sender) }
    @objc private func copyColumnAction(_ sender: Any?) { currentController?.copyColumnAction(sender) }
    @objc private func convertToMultiCursorAction(_ sender: Any?) { currentController?.convertToMultiCursorAction(sender) }
    @objc private func formatJSONAction(_ sender: Any?) { currentController?.formatJSONAction(sender) }
    @objc private func minifyJSONAction(_ sender: Any?) { currentController?.minifyJSONAction(sender) }
    @objc private func toggleColumnModeAction(_ sender: Any?) { currentController?.toggleColumnMode() }
    @objc private func selectAllAction(_ sender: Any?) { currentController?.selectAllAction(sender) }
    @objc private func toggleWrapAction(_ sender: Any?) { currentController?.toggleWrap() }
    @objc private func toggleLineNumbersAction(_ sender: Any?) { currentController?.toggleLineNumbers() }
    @objc private func zoomInAction(_ sender: Any?) { currentController?.changeFontSize(delta: 1) }
    @objc private func zoomOutAction(_ sender: Any?) { currentController?.changeFontSize(delta: -1) }
    @objc private func zoomResetAction(_ sender: Any?) { currentController?.resetFontSize() }
    @objc private func aboutAction(_ sender: Any?) { currentController?.aboutAction(sender) }

    @objc private func setLanguageAction(_ sender: NSMenuItem) {
        guard let raw = sender.representedObject as? String, let language = Language(rawValue: raw) else { return }
        currentController?.setLanguage(language)
    }

    @objc private func setLightAppearanceAction(_ sender: Any?) { applyAppearance("light") }
    @objc private func setDarkAppearanceAction(_ sender: Any?) { applyAppearance("dark") }
    @objc private func setSystemAppearanceAction(_ sender: Any?) { applyAppearance("system") }

    private func applyAppearance(_ value: String) {
        UserDefaults.standard.set(value, forKey: "NetPadAppearance")
        switch value {
        case "light": NSApp.appearance = NSAppearance(named: .aqua)
        case "dark": NSApp.appearance = NSAppearance(named: .darkAqua)
        default: NSApp.appearance = nil
        }
        for controller in controllers { controller.applyAppearanceToPanes() }
    }

    @objc private func showShortcutsAction(_ sender: Any?) {
        let alert = NSAlert()
        alert.messageText = "NetPad 快捷键"
        alert.informativeText = """
        ⌘N 新建    ⌘O 打开    ⌘S 保存
        ⌘F 查找    ⌥⌘F 替换    F3 / ⇧F3 下一个 / 上一个
        ⌃Tab 下一个标签    ⇧⌃Tab 上一个标签    ⌘1…9 切换标签
        ⌘G 转到行    ⇧⌘U 大写    ⌘U 小写    ⌘/ 切换注释
        ⌘D 复制行    ⇧⌘K 删除行    ⌘J 合并行
        ⌘⇧A 列块模式    Option+拖动 矩形选择
        ⌘⇧C 复制列选区    ⌘⇧M 列选区转多光标
        ⌥⌘J 格式化 JSON    ⌥⌘M 压缩 JSON
        """
        alert.addButton(withTitle: "好")
        alert.runModal()
    }

    @objc private func showSettingsAction(_ sender: Any?) {
        let alert = NSAlert()
        alert.messageText = "NetPad 设置"
        alert.informativeText = "设置会应用到当前和之后打开的标签页。"
        let tabField = NSTextField(string: "\(tabWidth)")
        tabField.widthAnchor.constraint(equalToConstant: 60).isActive = true
        let wrapCheck = NSButton(checkboxWithTitle: "自动换行", target: nil, action: nil)
        wrapCheck.state = wrapLines ? .on : .off
        let numberCheck = NSButton(checkboxWithTitle: "显示行号", target: nil, action: nil)
        numberCheck.state = showLineNumbers ? .on : .off
        let stack = NSStackView(views: [
            NSTextField(labelWithString: "Tab 宽度"), tabField,
            wrapCheck, numberCheck
        ])
        stack.orientation = .horizontal
        stack.spacing = 10
        stack.frame = NSRect(x: 0, y: 0, width: 360, height: 28)
        alert.accessoryView = stack
        alert.addButton(withTitle: "确定")
        alert.addButton(withTitle: "取消")
        guard alert.runModal() == .alertFirstButtonReturn else { return }
        tabWidth = max(1, min(12, Int(tabField.stringValue) ?? 4))
        wrapLines = wrapCheck.state == .on
        showLineNumbers = numberCheck.state == .on
        let defaults = UserDefaults.standard
        defaults.set(tabWidth, forKey: "NativeTabWidth")
        defaults.set(wrapLines, forKey: "NativeWrapLines")
        defaults.set(showLineNumbers, forKey: "NativeShowLineNumbers")
        for controller in controllers {
            controller.applyPreferences(tabWidth: tabWidth, wrapLines: wrapLines, showLineNumbers: showLineNumbers)
        }
    }
}
