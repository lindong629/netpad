import Foundation

struct SessionTab: Codable {
    var path: String?
    var text: String?
    var language: String
    var encodingName: String
    var lineEnding: String
    var dirty: Bool
    var caret: Int
}

struct SessionSnapshot: Codable {
    var tabs: [SessionTab]
    var selected: Int
    var version: String
}

enum SessionStore {
    static var supportDirectory: URL {
        let base = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask).first!
        let dir = base.appendingPathComponent("NetPadNative", isDirectory: true)
        try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        return dir
    }

    static var fileURL: URL { supportDirectory.appendingPathComponent("session.json") }

    static func load() -> SessionSnapshot? {
        guard let data = try? Data(contentsOf: fileURL) else { return nil }
        return try? JSONDecoder().decode(SessionSnapshot.self, from: data)
    }

    static func save(_ snapshot: SessionSnapshot) {
        guard let data = try? JSONEncoder().encode(snapshot) else { return }
        try? data.write(to: fileURL, options: .atomic)
    }
}
