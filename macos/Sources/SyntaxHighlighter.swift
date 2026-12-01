import AppKit

/// 基于 NSTextStorage 属性与正则的轻量语法高亮。
/// 不依赖第三方词法器，Network / Shell / Python / YAML / JSON 都有独立配色。
final class SyntaxHighlighter {
    private var keywordRegex: [Language: NSRegularExpression] = [:]
    private var sectionRegex: [Language: NSRegularExpression] = [:]

    init() {
        for lang in Language.allCases {
            if !lang.keywords.isEmpty {
                let escaped = lang.keywords
                    .sorted { $0.count > $1.count }
                    .map { NSRegularExpression.escapedPattern(for: $0) }
                    .joined(separator: "|")
                keywordRegex[lang] = try? NSRegularExpression(
                    pattern: "(?<![\\w-])(?:\(escaped))(?![\\w-])",
                    options: [.caseInsensitive]
                )
            }
            if !lang.sectionKeywords.isEmpty {
                let escaped = lang.sectionKeywords
                    .sorted { $0.count > $1.count }
                    .map { NSRegularExpression.escapedPattern(for: $0) }
                    .joined(separator: "|")
                sectionRegex[lang] = try? NSRegularExpression(
                    pattern: "(?m)^\\s*(?:\(escaped))\\b",
                    options: [.caseInsensitive]
                )
            }
        }
    }

    func highlight(_ storage: NSTextStorage, language: Language, theme: EditorTheme, tabWidth: Int) {
        let text = storage.string
        guard !text.isEmpty else { return }
        let full = NSRange(location: 0, length: storage.length)
        let font = theme.editorFont

        storage.beginEditing()
        storage.setAttributes([
            .font: font,
            .foregroundColor: theme.foreground,
            .paragraphStyle: paragraphStyle(font: font, tabWidth: tabWidth)
        ], range: full)

        if language == .diff {
            applyDiff(storage, text: text, theme: theme)
        } else {
            applyKeywords(storage, text: text, language: language, theme: theme, font: font)
            applySections(storage, text: text, language: language, theme: theme, font: font)
            applyNumbersAndIPs(storage, text: text, language: language, theme: theme)
            applyStrings(storage, text: text, language: language, theme: theme)
            applyProperties(storage, text: text, language: language, theme: theme, font: font)
            applyComments(storage, text: text, language: language, theme: theme)
        }
        storage.endEditing()
    }

    private func paragraphStyle(font: NSFont, tabWidth: Int) -> NSParagraphStyle {
        let style = NSMutableParagraphStyle()
        let advance = (" " as NSString).size(withAttributes: [.font: font]).width
        style.defaultTabInterval = max(advance * CGFloat(tabWidth), 8)
        style.tabStops = []
        style.lineSpacing = 1
        return style
    }

    private func applyKeywords(_ storage: NSTextStorage, text: String, language: Language,
                               theme: EditorTheme, font: NSFont) {
        guard let regex = keywordRegex[language] else { return }
        let ns = text as NSString
        let bold = NSFontManager.shared.convert(font, toHaveTrait: .boldFontMask)
        for match in regex.matches(in: text, range: NSRange(location: 0, length: ns.length)) {
            storage.addAttributes([.foregroundColor: theme.keyword, .font: bold], range: match.range)
        }
    }

    private func applySections(_ storage: NSTextStorage, text: String, language: Language,
                               theme: EditorTheme, font: NSFont) {
        guard let regex = sectionRegex[language] else { return }
        let ns = text as NSString
        let bold = NSFontManager.shared.convert(font, toHaveTrait: .boldFontMask)
        for match in regex.matches(in: text, range: NSRange(location: 0, length: ns.length)) {
            storage.addAttributes([.foregroundColor: theme.section, .font: bold], range: match.range)
        }
    }

    private func applyNumbersAndIPs(_ storage: NSTextStorage, text: String, language: Language,
                                    theme: EditorTheme) {
        let ns = text as NSString
        let full = NSRange(location: 0, length: ns.length)
        if let ip = try? NSRegularExpression(pattern: "\\b(?:\\d{1,3}\\.){3}\\d{1,3}\\b") {
            for match in ip.matches(in: text, range: full) {
                storage.addAttribute(.foregroundColor, value: theme.ip, range: match.range)
            }
        }
        if let number = try? NSRegularExpression(pattern: "(?<![\\w.])\\b\\d+(?:\\.\\d+)?\\b") {
            for match in number.matches(in: text, range: full) {
                storage.addAttribute(.foregroundColor, value: theme.number, range: match.range)
            }
        }
    }

    private func applyStrings(_ storage: NSTextStorage, text: String, language: Language,
                              theme: EditorTheme) {
        guard let regex = try? NSRegularExpression(
            pattern: "\"(?:[^\"\\\\]|\\\\.)*\"|'(?:[^'\\\\]|\\\\.)*'|`(?:[^`\\\\]|\\\\.)*`",
            options: [.dotMatchesLineSeparators]
        ) else { return }
        let full = NSRange(location: 0, length: (text as NSString).length)
        for match in regex.matches(in: text, range: full) {
            storage.addAttribute(.foregroundColor, value: theme.string, range: match.range)
        }
    }

    private func applyProperties(_ storage: NSTextStorage, text: String, language: Language,
                                 theme: EditorTheme, font: NSFont) {
        guard language == .json, let regex = try? NSRegularExpression(
            pattern: "\"(?:[^\"\\\\]|\\\\.)*\"\\s*:",
            options: []
        ) else { return }
        let full = NSRange(location: 0, length: (text as NSString).length)
        for match in regex.matches(in: text, range: full) {
            let keyRange = NSRange(location: match.range.location, length: match.range.length - 1)
            storage.addAttributes([.foregroundColor: theme.function, .font: font], range: keyRange)
        }
    }

    private func applyComments(_ storage: NSTextStorage, text: String, language: Language,
                               theme: EditorTheme) {
        guard language != .text, language != .log, language != .markdown else { return }
        let pattern: String
        switch language {
        case .network: pattern = "(?m)^\\s*[!#].*$"
        case .json, .cpp: pattern = "(?m)(?://|/\\*).*?(?:\\*/|$)"
        case .xml: pattern = "(?s)<!--.*?-->"
        case .sql, .diff: pattern = "(?m)--.*$"
        case .batch: pattern = "(?mi)^\\s*rem\\b.*$"
        default: pattern = "(?m)^\\s*#.*$"
        }
        guard let regex = try? NSRegularExpression(pattern: pattern) else { return }
        let full = NSRange(location: 0, length: (text as NSString).length)
        for match in regex.matches(in: text, range: full) {
            storage.addAttribute(.foregroundColor, value: theme.comment, range: match.range)
        }
    }

    private func applyDiff(_ storage: NSTextStorage, text: String, theme: EditorTheme) {
        let lines = text.components(separatedBy: "\n")
        var offset = 0
        for line in lines {
            let range = NSRange(location: offset, length: (line as NSString).length)
            if line.hasPrefix("+") && !line.hasPrefix("+++") {
                storage.addAttribute(.foregroundColor, value: theme.string, range: range)
            } else if line.hasPrefix("-") && !line.hasPrefix("---") {
                storage.addAttribute(.foregroundColor, value: theme.ip, range: range)
            } else if line.hasPrefix("@@") {
                storage.addAttribute(.foregroundColor, value: theme.section, range: range)
            }
            offset += (line as NSString).length + 1
        }
    }
}
