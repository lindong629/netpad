import Foundation

/// 语言定义：与 Python 版的 Network 合并策略保持一致。
enum Language: String, CaseIterable {
    case text
    case python
    case yaml
    case shell
    case network
    case json
    case xml
    case sql
    case markdown
    case batch
    case cpp
    case diff
    case ini
    case log

    var displayName: String {
        switch self {
        case .text: return "纯文本"
        case .python: return "Python"
        case .yaml: return "YAML"
        case .shell: return "Shell / Bash"
        case .network: return "Network"
        case .json: return "JSON"
        case .xml: return "XML / HTML"
        case .sql: return "SQL"
        case .markdown: return "Markdown"
        case .batch: return "Windows 批处理"
        case .cpp: return "C / C++"
        case .diff: return "Diff / 补丁"
        case .ini: return "INI / 配置文件"
        case .log: return "日志"
        }
    }

    var extensions: [String] {
        switch self {
        case .text: return []
        case .python: return ["py", "pyw", "pyi", "pyx"]
        case .yaml: return ["yaml", "yml"]
        case .shell: return ["sh", "bash", "zsh", "ksh", "profile", "bashrc", "zshrc"]
        case .network: return ["ios", "cisco", "vrp", "hw", "comware", "h3c", "cfg", "conf"]
        case .json: return ["json", "jsonc"]
        case .xml: return ["xml", "html", "htm", "xhtml", "svg"]
        case .sql: return ["sql"]
        case .markdown: return ["md", "markdown"]
        case .batch: return ["bat", "cmd"]
        case .cpp: return ["c", "h", "cpp", "hpp", "cc", "cxx"]
        case .diff: return ["diff", "patch"]
        case .ini: return ["ini", "cnf", "properties", "toml"]
        case .log: return ["log", "syslog"]
        }
    }

    var commentToken: String {
        switch self {
        case .python, .yaml, .shell, .ini, .network: return "#"
        case .json, .cpp: return "//"
        case .xml, .markdown: return "<!--"
        case .sql, .diff: return "--"
        case .batch: return "REM"
        case .text, .log: return "#"
        }
    }

    var keywords: [String] {
        switch self {
        case .python:
            return ["def", "class", "return", "if", "elif", "else", "for", "while", "in", "not",
                    "and", "or", "import", "from", "as", "try", "except", "finally", "raise",
                    "with", "lambda", "pass", "break", "continue", "yield", "global", "nonlocal",
                    "assert", "async", "await", "True", "False", "None", "self", "super"]
        case .yaml:
            return ["true", "false", "null", "yes", "no", "on", "off"]
        case .shell:
            return ["if", "then", "else", "elif", "fi", "for", "while", "until", "do", "done",
                    "case", "esac", "function", "in", "select", "time", "coproc", "return",
                    "exit", "break", "continue", "local", "declare", "typeset", "export",
                    "readonly", "unset", "shift", "source", "alias", "echo", "printf", "read",
                    "cd", "pwd", "test", "true", "false"]
        case .network:
            return Self.networkKeywords
        case .json:
            return ["true", "false", "null"]
        case .xml:
            return []
        case .sql:
            return ["select", "from", "where", "insert", "into", "values", "update", "set",
                    "delete", "create", "table", "alter", "drop", "join", "left", "right",
                    "inner", "outer", "on", "as", "and", "or", "not", "null", "group", "by",
                    "order", "having", "limit", "union", "distinct", "case", "when", "then",
                    "else", "end", "primary", "key", "foreign", "references", "index", "view"]
        case .markdown:
            return []
        case .batch:
            return ["if", "else", "for", "in", "do", "goto", "call", "set", "setlocal",
                    "endlocal", "echo", "exit", "rem", "shift", "start", "cd", "pushd", "popd",
                    "exist", "defined", "errorlevel", "not"]
        case .cpp:
            return ["auto", "break", "case", "char", "class", "const", "continue", "default",
                    "delete", "do", "double", "else", "enum", "explicit", "extern", "float",
                    "for", "friend", "if", "inline", "int", "long", "namespace", "new",
                    "operator", "private", "protected", "public", "return", "short", "signed",
                    "sizeof", "static", "struct", "switch", "template", "this", "throw", "try",
                    "typedef", "typename", "union", "unsigned", "using", "virtual", "void",
                    "volatile", "while", "bool", "true", "false", "nullptr", "include",
                    "define", "ifdef", "ifndef", "endif"]
        case .diff, .ini, .log, .text:
            return []
        }
    }

    static var networkSections: [String] {
        ["interface", "router", "ip", "ipv6", "access-list", "route-map", "class-map",
         "policy-map", "crypto", "line", "vlan", "spanning-tree", "aaa", "snmp-server",
         "ntp", "logging", "service", "hostname", "username", "enable", "banner", "dial-peer",
         "voice", "zone", "object-group", "nat", "flow", "mpls", "controller", "track",
         "bfd", "key", "license", "platform", "redundancy", "monitor", "archive", "event",
         "parameter", "template", "device", "sysname", "port", "stp", "ospf", "bgp", "isis",
         "rip", "acl", "rule", "traffic-filter", "qos", "igmp", "vrrp", "firewall", "dhcp",
         "dns", "syslog", "info-center", "user-interface", "local-user", "authorization",
         "authentication", "radius-server", "tacacs-server", "undo", "quit", "return", "save",
         "reset", "startup", "import", "export", "description", "shutdown", "speed", "duplex",
         "mtu", "arp", "mac-address", "loopback", "null", "ip-pool", "ipv6-pool", "multicast",
         "pim", "l2vpn", "vsi", "vbd", "ifm", "gvrp"]
    }

    static let networkKeywords: [String] = networkSections + [
        "no", "switchport", "channel-group", "standby", "network", "neighbor", "redistribute",
        "permit", "deny", "end", "exit", "write", "copy", "show", "display", "debug",
        "disable", "configure", "terminal", "clear", "ping", "traceroute", "clock", "password",
        "secret", "login", "list", "map", "policy", "bandwidth", "priority", "queue",
        "default", "information", "source", "destination", "route", "address", "family",
        "version", "cdp", "lldp", "dot1x", "radius", "tacacs", "tunnel", "encapsulation",
        "set", "match", "call", "media", "vad", "codec", "compress", "dtmf", "rtp", "sip",
        "h323", "mgcp", "erp", "trunk", "port-security", "link-mode", "address-family",
        "ip route", "no shutdown", "line vty", "router bgp", "router ospf"
    ]

    var sectionKeywords: [String] {
        self == .network ? Self.networkSections : []
    }

    static func detect(url: URL?, text: String) -> Language {
        if let url {
            let ext = url.pathExtension.lowercased()
            for lang in Language.allCases where lang.extensions.contains(ext) {
                if lang == .network, ["cfg", "conf"].contains(ext) {
                    // 通用 cfg/conf 交给内容识别，避免把普通配置误判为网络设备。
                    if detectNetworkByContent(text) { return .network }
                    continue
                }
                return lang
            }
            let name = url.lastPathComponent.lowercased()
            if name == ".bashrc" || name == ".zshrc" || name == ".profile" { return .shell }
        }
        guard let first = text.split(separator: "\n").first else { return .text }
        let low = text.lowercased()
        if first.hasPrefix("#!") {
            if low.contains("bin/sh") || low.contains("bin/bash") || low.contains("bin/zsh") { return .shell }
            if low.contains("python") { return .python }
        }
        if detectNetworkByContent(text) { return .network }
        if low.contains("<?xml") { return .xml }
        if text.trimmingCharacters(in: .whitespacesAndNewlines).hasPrefix("{") ||
            text.trimmingCharacters(in: .whitespacesAndNewlines).hasPrefix("[") {
            if (try? JSONSerialization.jsonObject(with: Data(text.utf8))) != nil { return .json }
        }
        if text.range(of: #"^\s*\[[^\]]+\]\s*$"#, options: [.regularExpression, .anchored]) != nil { return .ini }
        return .text
    }

    private static func detectNetworkByContent(_ text: String) -> Bool {
        let low = text.lowercased()
        let brands = ["h3c", "comware", "huawei", "quidway", "华为", "vrp", "cisco", "ios"]
        if brands.contains(where: { low.contains($0) }) { return true }
        if low.contains("sysname") || low.contains("port link-mode") { return true }
        let hints = ["switchport", "no shutdown", "ip route", "line vty", "router bgp",
                     "router ospf", "hostname", "interface ", "snmp-server",
                     "service password-encryption", "crypto", "access-list", "spanning-tree"]
        let hits = hints.filter { low.contains($0) }.count
        if hits >= 3 { return true }
        if hits >= 2 && low.contains("interface ") { return true }
        return false
    }
}
