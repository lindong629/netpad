import AppKit

enum AutoTest {
    static func run(controller: MainWindowController) -> String {
        var out: [String] = []

        func check(_ name: String, _ condition: Bool, _ detail: String = "") {
            out.append("\(condition ? "PASS" : "FAIL") \(name)\(condition ? "" : " -> \(detail)")")
        }

        let pane = controller.newTab()
        controller.window?.makeFirstResponder(pane.textView)

        // 行末追加
        pane.textView.string = "123\n456\n\n789"
        pane.textView.rebuildLineIndex()
        pane.textView.setSelectedRange(NSRange(location: 0, length: (pane.textView.string as NSString).length))
        let appended = pane.appendToLines("5", addSpace: true)
        check("行末追加：跳过空行并补空格", appended == 3 && pane.textView.string == "123 5\n456 5\n\n789 5", pane.textView.string)

        pane.textView.string = "a\nb"
        pane.textView.rebuildLineIndex()
        pane.textView.setSelectedRange(NSRange(location: 0, length: 3))
        let appended2 = pane.appendToLines("_x", addSpace: false)
        check("行末追加：不补空格", appended2 == 2 && pane.textView.string == "a_x\nb_x", pane.textView.string)

        // 首字母大写 / 过滤 / Tab
        pane.textView.string = "one two\nthree"
        pane.textView.rebuildLineIndex()
        pane.textView.setSelectedRange(NSRange(location: 0, length: 3))
        pane.convertCase(mode: .title)
        check("首字母大写", pane.textView.string.hasPrefix("One two"), pane.textView.string)

        pane.textView.string = "ip 1\nhost x\nip 2"
        pane.textView.rebuildLineIndex()
        pane.textView.setSelectedRange(NSRange(location: 0, length: (pane.textView.string as NSString).length))
        pane.filterLines(keyword: "ip")
        check("过滤行", pane.textView.string.hasPrefix("ip 1\nip 2"), pane.textView.string)

        pane.textView.string = "\ta\n\tb"
        pane.textView.rebuildLineIndex()
        pane.tabsToSpaces(width: 4)
        check("Tab 转空格", !pane.textView.string.contains("\t"), pane.textView.string)
        pane.spacesToTabs(width: 4)
        check("空格转 Tab", pane.textView.string == "\ta\n\tb", pane.textView.string)

        // 多光标竖直线（零长度）插入
        pane.textView.string = "aaa\nbbb\nccc"
        pane.textView.rebuildLineIndex()
        pane.textView.setSelectedRanges([
            NSValue(range: NSRange(location: 0, length: 0)),
            NSValue(range: NSRange(location: 4, length: 0)),
            NSValue(range: NSRange(location: 8, length: 0))
        ], affinity: .downstream, stillSelecting: false)
        pane.textView.insertText("@")
        check("零长度列光标逐行插入", pane.textView.string == "@aaa\n@bbb\n@ccc", pane.textView.string)


        // 多光标连续输入（验证插入后光标偏移）
        pane.textView.string = "aaa\nbbb\nccc"
        pane.textView.rebuildLineIndex()
        pane.textView.setSelectedRanges([
            NSValue(range: NSRange(location: 0, length: 0)),
            NSValue(range: NSRange(location: 4, length: 0)),
            NSValue(range: NSRange(location: 8, length: 0))
        ], affinity: .downstream, stillSelecting: false)
        pane.textView.insertText("W")
        pane.textView.insertText("X")
        check("多光标连续输入两字符", pane.textView.string == "WXaaa\nWXbbb\nWXccc", pane.textView.string)

        // 多光标跨行行操作（行末追加）
        pane.textView.string = "one\ntwo\nthree"
        pane.textView.rebuildLineIndex()
        pane.textView.setSelectedRanges([
            NSValue(range: NSRange(location: 0, length: 0)),
            NSValue(range: NSRange(location: 8, length: 0))
        ], affinity: .downstream, stillSelecting: false)
        let appendedMulti = pane.appendToLines("!", addSpace: true)
        check("多光标跨行行末追加", appendedMulti == 3 && pane.textView.string == "one !\ntwo !\nthree !", pane.textView.string)

        // 列插入 / 删除 / 填充
        pane.textView.string = "alpha beta\ngamma delta\nx y"
        pane.textView.rebuildLineIndex()
        pane.textView.setSelectedRanges([
            NSValue(range: NSRange(location: 0, length: 0)),
            NSValue(range: NSRange(location: 11, length: 0)),
            NSValue(range: NSRange(location: 23, length: 0))
        ], affinity: .downstream, stillSelecting: false)
        pane.columnInsert("#")
        check("列左侧插入", pane.textView.string.hasPrefix("#alpha beta\n#gamma delta\n#x y"), pane.textView.string)

        pane.textView.string = "row1\nrow2\nrow3\nrow4"
        pane.textView.rebuildLineIndex()
        pane.textView.setSelectedRanges([
            NSValue(range: NSRange(location: 0, length: 4)),
            NSValue(range: NSRange(location: 5, length: 4)),
            NSValue(range: NSRange(location: 10, length: 4)),
            NSValue(range: NSRange(location: 15, length: 4))
        ], affinity: .downstream, stillSelecting: false)
        let pasteboard = NSPasteboard.general
        pasteboard.clearContents()
        pasteboard.setString("A\nB\nC\nD", forType: .string)
        pane.textView.paste(nil)
        check("列选区粘贴四行", pane.textView.string == "A\nB\nC\nD", pane.textView.string)

        // 脏标记：编辑后变脏，撤销回原文后恢复干净
        let dirtyURL = URL(fileURLWithPath: "/tmp/netpad_dirty_test.txt")
        try? "abc\n".write(to: dirtyURL, atomically: true, encoding: .utf8)
        let dirtyPane = controller.newTab(url: dirtyURL)
        dirtyPane.textView.setSelectedRange(NSRange(location: 1, length: 0))
        dirtyPane.textView.insertText("X")
        check("编辑后标记为脏", dirtyPane.isDirty, "\(dirtyPane.isDirty)")
        dirtyPane.textView.undoManager?.undo()
        check("撤销后恢复干净", !dirtyPane.isDirty, "\(dirtyPane.isDirty)")

        // 文件拖入走同一入口
        let dropped = URL(fileURLWithPath: "/tmp/netpad_drop_test.cfg")
        try? "hostname DROP\n".write(to: dropped, atomically: true, encoding: .utf8)
        controller.openDroppedFile(dropped)
        check("拖入文件打开", controller.currentPane?.url?.path == dropped.path, controller.currentPane?.url?.path ?? "nil")

        // 真实拖放回调（模拟一条 fileURL 拖放会话）
        let dropPane = controller.newTab()
        let dropURL = URL(fileURLWithPath: "/tmp/netpad_drop_mock.txt")
        try? "mock drag\n".write(to: dropURL, atomically: true, encoding: .utf8)
        let handled = dropPane.textView.performDragOperation(MockDraggingInfo(url: dropURL))
        check("拖放会话处理并打开文件", handled && controller.currentPane?.url?.path == dropURL.path,
              "\(handled) \(controller.currentPane?.url?.path ?? "nil")")

        // 多文件拖放：一次拖入 2 个文件，第一个填入当前空标签，第二个新开标签
        let multiPane = controller.newTab()
        multiPane.textView.string = ""
        let dropURL1 = URL(fileURLWithPath: "/tmp/netpad_multi_1.txt")
        let dropURL2 = URL(fileURLWithPath: "/tmp/netpad_multi_2.txt")
        try? "multi 1\n".write(to: dropURL1, atomically: true, encoding: .utf8)
        try? "multi 2\n".write(to: dropURL2, atomically: true, encoding: .utf8)
        let multiHandled = multiPane.textView.performDragOperation(MockDraggingInfo(urls: [dropURL1, dropURL2]))
        check("多文件拖放打开两个", multiHandled && multiPane.url?.path == dropURL1.path && controller.currentPane?.url?.path == dropURL2.path,
              "\(multiHandled) \(multiPane.url?.path ?? "nil") \(controller.currentPane?.url?.path ?? "nil")")

        // 标签右键菜单
        if let menu = controller.tabContextMenu(index: controller.tabView.numberOfTabViewItems - 1) {
            let titles = menu.items.filter { !$0.isSeparatorItem }.map { $0.title }
            check("标签右键菜单项", titles == ["重命名…", "打开当前目录", "复制文件路径", "关闭标签页"], titles.joined(separator: "|"))
        } else {
            check("标签右键菜单存在", false)
        }

        // 查找计数
        let findPane = controller.newTab()
        findPane.textView.string = "Alpha alpha ALPHA\nalpha1\nalphabet\nbeta alpha"
        findPane.textView.rebuildLineIndex()
        controller.showFind(replace: false)
        controller.findBar.searchField.stringValue = "alpha"
        controller.findBar.caseCheck.state = .off
        controller.findBar.wordCheck.state = .off
        controller.findBar.regexCheck.state = .off
        check("查找计数：忽略大小写 6", controller.currentFindCount() == 6, "\(controller.currentFindCount())")
        controller.findBar.caseCheck.state = .on
        check("查找计数：区分大小写 4", controller.currentFindCount() == 4, "\(controller.currentFindCount())")
        controller.findBar.caseCheck.state = .on
        controller.findBar.wordCheck.state = .on
        check("查找计数：全字匹配 2", controller.currentFindCount() == 2, "\(controller.currentFindCount())")

        // JSON 与撤销
        findPane.textView.string = "{\"name\":\"成都\",\"n\":2,\"arr\":[true,null]}"
        findPane.textView.rebuildLineIndex()
        findPane.textView.setSelectedRange(NSRange(location: 0, length: (findPane.textView.string as NSString).length))
        controller.formatJSONAction(nil)
        let formatted = findPane.textView.string
        findPane.textView.undoManager?.undo()
        check("JSON 格式化且可撤销", formatted.contains("\n    \"name\"") && findPane.textView.string.contains("{\"name\":\"成都\""), findPane.textView.string)

        check("替换转义：换行/制表/反斜杠",
              FindBar.expandReplacementEscapes("A\\nB\\tC\\\\D") == "A\nB\tC\\D",
              FindBar.expandReplacementEscapes("A\\nB\\tC\\\\D"))
        check("替换转义：保留正则捕获符",
              FindBar.expandReplacementEscapes("$1\\n$2") == "$1\n$2",
              FindBar.expandReplacementEscapes("$1\\n$2"))

        let lastTab = controller.tabView.numberOfTabViewItems - 1
        controller.selectTab(at: lastTab)
        check("Command+数字：切到最后一个标签",
              controller.tabView.indexOfTabViewItem(controller.tabView.selectedTabViewItem ?? NSTabViewItem()) == lastTab,
              "\(controller.tabView.numberOfTabViewItems)")
        controller.selectNextTab()
        check("Control+Tab：从最后一个回绕到第一个",
              controller.tabView.indexOfTabViewItem(controller.tabView.selectedTabViewItem ?? NSTabViewItem()) == 0,
              "\(controller.tabView.numberOfTabViewItems)")

        return out.joined(separator: "\n")
    }
}

final class MockDraggingInfo: NSObject, NSDraggingInfo {
    let draggingPasteboard: NSPasteboard
    var draggingSource: Any? { nil }
    var draggingDestinationWindow: NSWindow? { nil }
    var draggingSourceOperationMask: NSDragOperation { .copy }
    var draggingLocation: NSPoint { .zero }
    var draggedImageLocation: NSPoint { .zero }
    var draggedImage: NSImage? { nil }
    var sourceOperationMask: NSDragOperation { .copy }
    var draggingSequenceNumber: Int { 0 }
    var draggingFormation: NSDraggingFormation = .default
    var animatesToDestination = false
    var numberOfValidItemsForDrop = 1
    var springLoadingHighlight: NSSpringLoadingHighlight { .none }
    convenience init(url: URL) { self.init(urls: [url]) }

    init(urls: [URL]) {
        draggingPasteboard = NSPasteboard(name: NSPasteboard.Name("NetPadMockDrag-\(UUID().uuidString)"))
        super.init()
        draggingPasteboard.clearContents()
        for url in urls {
            let item = NSPasteboardItem()
            item.setString(url.absoluteString, forType: .fileURL)
            draggingPasteboard.writeObjects([item])
        }
        if urls.isEmpty { draggingPasteboard.setString("", forType: .fileURL) }
    }
    func slideDraggedImage(to screenPoint: NSPoint) {}
    override func namesOfPromisedFilesDropped(atDestination dropDestination: URL) -> [String]? { nil }
    func resetSpringLoading() {}
    func enumerateDraggingItems(options enumOpts: NSDraggingItemEnumerationOptions = [],
                               for view: NSView?,
                               classes classArray: [AnyClass],
                               searchOptions: [NSPasteboard.ReadingOptionKey: Any] = [:],
                               using block: @escaping (NSDraggingItem, Int, UnsafeMutablePointer<ObjCBool>) -> Void) {}
}
