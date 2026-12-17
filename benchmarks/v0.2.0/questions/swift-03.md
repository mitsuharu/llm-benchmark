Linux Swift 6、完全な並行性チェック。以下の検索キャッシュは再入時に古い値で上書きされ、無効化後にも復活する。両ファイルを修正する。TokenBookはキーごとに開始と無効化で世代を進め、他キーに干渉しない。SearchCacheはこの型を使用し、refreshごとにfetchをちょうど1回呼ぶ。fetch中も他の操作を受理する。開始順で最後のrefreshだけが成功時に値を保存できる。失敗しても既存値を保持し、以前の要求には保存権を戻さない。古い要求にも自身の取得値またはエラーをそのまま返す。invalidateは保存値を消し、進行中の要求の保存権を取り消す。空文字列は有効。待ち時間による同期、unsafe、@uncheckedは禁止。

TokenBook.swift
struct TokenBook {
    private var n = 0
    mutating func advance(_ key: String) -> Int { n += 1; return n }
    func current(_ key: String) -> Int { n }
}

SearchCache.swift
actor SearchCache {
    private var storage: [String:String] = [:]
    func value(_ key: String) -> String? { storage[key] }
    func invalidate(_ key: String) { storage[key] = nil }
    func refresh(_ key: String, fetch: @Sendable () async throws -> String) async throws -> String {
        let s = try await fetch()
        storage[key] = s
        return s
    }
}

指定された2ファイルの名前をキー、完全なソースを文字列値とするJSONオブジェクトだけを返す。公開シグネチャを維持し、外部パッケージ、標準入出力、ファイル、ネットワークは使用しない。
