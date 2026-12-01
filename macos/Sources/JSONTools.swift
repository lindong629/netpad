import Foundation

enum JSONTools {
    enum JSONError: LocalizedError {
        case invalid(String)
        var errorDescription: String? {
            switch self { case .invalid(let message): return message }
        }
    }

    /// 先用 JSONSerialization 严格校验，再按原顺序排版，避免字典重排 key。
    static func format(_ text: String, indentWidth: Int = 4) throws -> String {
        _ = try validate(text)
        let chars = Array(text)
        var output = ""
        var level = 0
        let indent = String(repeating: " ", count: max(1, indentWidth))
        var i = 0
        var inString = false
        var escaped = false
        var lastSignificant: Character?

        func nextNonSpace(after index: Int) -> Character? {
            var j = index + 1
            while j < chars.count {
                if !chars[j].isWhitespace { return chars[j] }
                j += 1
            }
            return nil
        }

        while i < chars.count {
            let c = chars[i]
            if inString {
                output.append(c)
                if escaped {
                    escaped = false
                } else if c == "\\" {
                    escaped = true
                } else if c == "\"" {
                    inString = false
                    lastSignificant = c
                }
                i += 1
                continue
            }

            if c.isWhitespace {
                i += 1
                continue
            }

            switch c {
            case "{", "[":
                output.append(c)
                lastSignificant = c
                if nextNonSpace(after: i) != (c == "{" ? "}" : "]") {
                    level += 1
                    output.append("\n")
                    output.append(String(repeating: indent, count: level))
                }
            case "}", "]":
                if lastSignificant == "{" || lastSignificant == "[" {
                    output.append(c)
                } else {
                    level = max(0, level - 1)
                    output.append("\n")
                    output.append(String(repeating: indent, count: level))
                    output.append(c)
                }
                lastSignificant = c
            case ",":
                output.append(",\n")
                output.append(String(repeating: indent, count: level))
                lastSignificant = c
            case ":":
                output.append(": ")
                lastSignificant = c
            case "\"":
                inString = true
                escaped = false
                output.append(c)
            default:
                output.append(c)
                lastSignificant = c
            }
            i += 1
        }
        return output
    }

    static func minify(_ text: String) throws -> String {
        _ = try validate(text)
        let chars = Array(text)
        var output = ""
        var inString = false
        var escaped = false
        for c in chars {
            if inString {
                output.append(c)
                if escaped {
                    escaped = false
                } else if c == "\\" {
                    escaped = true
                } else if c == "\"" {
                    inString = false
                }
            } else if c == "\"" {
                inString = true
                output.append(c)
            } else if !c.isWhitespace {
                output.append(c)
            }
        }
        return output
    }

    static func validate(_ text: String) throws {
        guard let data = text.data(using: .utf8) else {
            throw JSONError.invalid("无法读取 JSON 文本")
        }
        do {
            _ = try JSONSerialization.jsonObject(with: data, options: [.fragmentsAllowed])
        } catch {
            throw JSONError.invalid("JSON 格式错误：\(error.localizedDescription)")
        }
    }
}
