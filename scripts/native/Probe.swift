import Foundation

enum FetchError: Error { case failed }

actor Gate {
    private var continuation: CheckedContinuation<String, Never>?
    private var waiting: CheckedContinuation<Void, Never>?
    private(set) var calls = 0

    func fetch() async -> String {
        calls += 1
        if calls > 1 { return "duplicate" }
        return await withCheckedContinuation { c in
            continuation = c
            waiting?.resume()
            waiting = nil
        }
    }

    func started() async {
        if continuation == nil {
            await withCheckedContinuation { waiting = $0 }
        }
    }

    func release() {
        continuation?.resume(returning: "old")
        continuation = nil
    }
}

@main struct Probe {
    static func main() async throws {
        var checks: [Bool] = []
        var tokens = TokenBook()
        let first = tokens.advance("a")
        let second = tokens.advance("a")
        _ = tokens.advance("b")
        checks.append(first != second && tokens.current("a") == second)
        for mode in 0..<5 {
            let cache = SearchCache()
            let gate = Gate()
            _ = try await cache.refresh("a") { "base" }
            let pending = Task { try await cache.refresh("a") { await gate.fetch() } }
            await gate.started()
            var threw = false
            switch mode {
            case 0: _ = try await cache.refresh("a") { "new" }
            case 1: await cache.invalidate("a")
            case 2:
                do { _ = try await cache.refresh("a") { throw FetchError.failed } }
                catch FetchError.failed { threw = true }
            case 3: _ = try await cache.refresh("b") { "other" }
            default:
                await cache.invalidate("a")
                _ = try await cache.refresh("a") { "" }
            }
            await gate.release()
            let answer = try await pending.value
            let stored = await cache.value("a")
            let other = await cache.value("b")
            let calls = await gate.calls
            let expected: [String?] = ["new", nil, "base", "old", ""]
            checks.append(stored == expected[mode] && answer == "old" && calls == 1
                && (mode != 2 || threw) && (mode != 3 || other == "other"))
        }
        print(checks)
    }
}
