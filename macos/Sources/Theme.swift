import AppKit

/// 原生编辑器的浅色 / 深色配色，尽量贴近 Sublime Text 的低饱和风格。
struct EditorTheme {
    let isDark: Bool
    let background: NSColor
    let foreground: NSColor
    let comment: NSColor
    let keyword: NSColor
    let section: NSColor
    let string: NSColor
    let number: NSColor
    let ip: NSColor
    let function: NSColor
    let selection: NSColor
    let caret: NSColor
    let currentLine: NSColor
    let gutterBackground: NSColor
    let gutterText: NSColor
    let gutterCurrent: NSColor
    let editorFont: NSFont

    static func forAppearance(_ appearance: NSAppearance) -> EditorTheme {
        let dark = appearance.bestMatch(from: [.darkAqua, .aqua]) == .darkAqua
        return dark ? .dark : .light
    }

    static let light = EditorTheme(
        isDark: false,
        background: NSColor(hex: "#FFFFFF"),
        foreground: NSColor(hex: "#3F3F3F"),
        comment: NSColor(hex: "#8A919C"),
        keyword: NSColor(hex: "#2E5FC0"),
        section: NSColor(hex: "#8250C4"),
        string: NSColor(hex: "#0E8A62"),
        number: NSColor(hex: "#B25E09"),
        ip: NSColor(hex: "#C0392B"),
        function: NSColor(hex: "#1F6FD0"),
        selection: NSColor(hex: "#DDE3EA"),
        caret: NSColor(hex: "#3E6B9E"),
        currentLine: NSColor(hex: "#F5F7FA"),
        gutterBackground: NSColor(hex: "#F1F3F5"),
        gutterText: NSColor(hex: "#AEB5BE"),
        gutterCurrent: NSColor(hex: "#3E6B9E"),
        editorFont: NSFont(name: "SF Mono", size: 13) ?? NSFont.monospacedSystemFont(ofSize: 13, weight: .regular)
    )

    static let dark = EditorTheme(
        isDark: true,
        background: NSColor(hex: "#1B1D21"),
        foreground: NSColor(hex: "#E4E7EC"),
        comment: NSColor(hex: "#7E8794"),
        keyword: NSColor(hex: "#8FA6FF"),
        section: NSColor(hex: "#C79BFF"),
        string: NSColor(hex: "#7BD4A8"),
        number: NSColor(hex: "#FFB86C"),
        ip: NSColor(hex: "#FF8A80"),
        function: NSColor(hex: "#7EB6FF"),
        selection: NSColor(hex: "#2E3A5C"),
        caret: NSColor(hex: "#8FA6FF"),
        currentLine: NSColor(hex: "#22252B"),
        gutterBackground: NSColor(hex: "#17191C"),
        gutterText: NSColor(hex: "#6F7682"),
        gutterCurrent: NSColor(hex: "#8FA6FF"),
        editorFont: NSFont(name: "SF Mono", size: 13) ?? NSFont.monospacedSystemFont(ofSize: 13, weight: .regular)
    )
}

extension NSColor {
    convenience init(hex: String) {
        var value = hex.trimmingCharacters(in: .whitespacesAndNewlines)
        if value.hasPrefix("#") { value.removeFirst() }
        var int: UInt64 = 0
        Scanner(string: value).scanHexInt64(&int)
        let r, g, b, a: CGFloat
        if value.count == 8 {
            r = CGFloat((int >> 24) & 0xFF) / 255
            g = CGFloat((int >> 16) & 0xFF) / 255
            b = CGFloat((int >> 8) & 0xFF) / 255
            a = CGFloat(int & 0xFF) / 255
        } else {
            r = CGFloat((int >> 16) & 0xFF) / 255
            g = CGFloat((int >> 8) & 0xFF) / 255
            b = CGFloat(int & 0xFF) / 255
            a = 1
        }
        self.init(srgbRed: r, green: g, blue: b, alpha: a)
    }
}
