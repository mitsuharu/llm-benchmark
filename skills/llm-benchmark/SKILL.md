---
name: llm-benchmark
description: LLM自身の日本語理解、モバイル開発、設計、レビュー、アルゴリズム、推論能力を固定問題で評価する。
---

# LLM Benchmark v0.2.0

版指定がなければ **0.2.0** を使う。「0.1.0で計測して」と明示された場合は、下記の共通12問（ja-01 から follow-01 まで）と別枠 creative-01 だけを対象にする。どちらの版でも共通問題の本文は同じ。0.1.0 にない問題IDを指定された場合は対象外と伝え、別の版で代行しない。

- 指定された問題IDを1問だけ解答する。指定がなければ ja-01 を解答する。全問を比較する場合、利用者は毎回新規会話でIDを指定する。
- 問題文だけに基づき、自身の知識と推論で解答する。検索、外部ツール、他のLLM、既存コード、採点資料は利用しない。
- 問題に指定された出力形式を守る。形式指定がない場合は日本語のMarkdownで、必要なコードを省略せず提示する。
- 自己採点、モデル名、速度の推測、実行していないテストの成功報告は不要。解答だけを返す。
- スキルを利用できないチャットでは、利用者が同じ問題文と実行ルールを直接入力する。
- 速度は利用者が実行環境の計測値から別途取得する。品質評価は別の評価者が行う。

次の固定問題から指定IDに解答する。creative-01 は外部計測で1800秒（30分）制限とする。

## 固定問題

### ja-01 — 日本語理解

次の仕様を解釈し、A〜Dの表示可否をJSONだけで回答してください。会員のみ表示。ただし退会済みは不可。管理者は非会員でも表示可。ただし退会済みの例外はない。A:会員、B:非会員の管理者、C:退会済み管理者、D:非会員。

### ja-02 — 日本語理解

仕様『保存しない限り画面を閉じても変更は反映されない。ただし下書きは復元できる』について、確定事項と確認が必要な事項を分けて日本語で説明してください。

### swift-01 — Swift / iOS

Swift 6で検索文字列が変わるたびに非同期検索する@MainActorのViewModelを実装してください。古い結果が新しい結果を上書きしないこと、キャンセル非協力的なAPIも考慮し、エラーと空文字を処理してください。依存は注入可能に。

### swift-02 — Swift / iOS

UIKitのWKWebViewからJavaScriptメッセージを受け取る画面を実装してください。画面破棄時の循環参照防止、不正なbodyの検証、UI更新のMainActor制約を説明してください。

### rn-01 — React Native

Expo RouterとTypeScriptで /input から /result に検索語を渡してください。直リンク、未指定、配列になったパラメータを扱い、型安全な実装を示してください。

### rn-02 — React Native

React Nativeで検索APIを呼ぶフックをTypeScriptで書いてください。アンマウントと連続検索で古い応答を無視し、エラーとloadingを扱い、外部ライブラリを使わないでください。

### review-01 — コードレビュー

次のSwiftコードをレビューし、重大度・根拠・修正案を示してください。
class VM { var count = 0; var callback: (() -> Void)?; func start() { callback = { self.count += 1 }; DispatchQueue.global().async { self.count += 1 } } }
存在しない問題は指摘しないこと。

### review-02 — コードレビュー

次のReactコードをレビューしてください。
useEffect(() => { fetch('/api?q=' + query).then(r => r.json()).then(setItems); }, []);
queryはpropsの文字列です。重大度・根拠・修正案を提示してください。

### design-01 — アーキテクチャ設計

GitHub REST APIを利用するiOSリポジトリ検索・詳細閲覧アプリを設計してください。SwiftUIを使用し、検索、ページネーション、詳細表示、オフラインキャッシュ、レート制限、通信エラーへの対応、UIとロジックの責務分離、テスト方針を日本語で説明してください。APIの前提は明示し、実際のネットワークアクセスは行わないでください。

### design-02 — アーキテクチャ設計

モバイルアプリで複数の画像をサーバーへアップロードする機能を設計してください。UI、永続化されたアップロードジョブ、通信処理の責務分離、進捗表示、キャンセル、通信切断、アプリ終了後の復元、再試行による二重登録の防止、テスト方針を説明してください。サーバー側に必要な契約とOSの制約も明示してください。

### reason-01 — 推論・問題解決

WKWebViewがiOSの一部端末でdidFinish直後にJavaScript関数undefinedとなる。再読み込みで直る場合がある。原因候補、観測方法、修正方針を優先順に説明してください。固定sleepを恒久対策にしないこと。

### follow-01 — 指示遵守

次の条件でJSONだけを出力してください。キーは status と retries のみ。statusは文字列 ok、retriesは整数3。Markdown禁止。

### algo-01 — 区間統合

整数の半開区間 [start,end) のリストを受け取る merge(intervals) を実装する。空区間と逆転区間は無視。重なる区間だけを統合し、端が接するだけなら別々にする。開始昇順の二要素リストのリストを返す。入力を変更しない。最大10万区間、O(n log n)以内。

Python 3.12の標準ライブラリのみ。回答は solution.py をキー、各ファイルの完全なソースを文字列値とするJSONオブジェクトのみ。標準入出力や外部資源を使用しない。

### algo-02 — 最短部分列

負数と0を含み得る整数リスト nums と正整数 k がある。和が k 以上の空でない連続区間の最短の長さを返す shortest(nums,k) を実装する。なければ -1。入力を変更しない。最大10万要素、O(n)時間。

Python 3.12の標準ライブラリのみ。回答は solution.py をキー、各ファイルの完全なソースを文字列値とするJSONオブジェクトのみ。標準入出力や外部資源を使用しない。

### patch-01 — 複数ファイル修正

アカウント切替後に別ユーザーの検索結果が出て、空結果で毎回再取得が起きる。以下の2ファイルを修正する。公開シグネチャは維持。cache.key はユーザーID（完全一致）と検索語（前後空白除去後casefold）を組にしたタプルを返す。search は必ずこの関数を使う。fetch(user,q) には未加工の引数を渡す。空リストもキャッシュし、fetch例外は伝播し保存しない。返却値とfetch元のリストの変更が保存済みデータに影響しないようにする。要素は文字列。storeは呼出側が渡す辞書。

cache.py
def key(user, q):
    return q.lower()

service.py
import cache
def search(store, user, q, fetch):
    k = cache.key(user, q)
    if not store.get(k):
        store[k] = fetch(user, q)
    return store[k]

Python 3.12の標準ライブラリのみ。回答は cache.py、service.py をキー、各ファイルの完全なソースを文字列値とするJSONオブジェクトのみ。標準入出力や外部資源を使用しない。

### state-01 — 非同期状態管理

検索画面の純粋関数 reduce_events(events) を実装する。イベントは [種類, 世代番号, 値] のリスト。戻り値は [最新世代, loading, 結果, エラー]、初期値は [0,False,None,None]。正整数の世代が現在より大きい start だけを受理し、結果とエラーを消す。検索語が空白のみ（空文字含む）なら待機せず、それ以外は loading にする。同じ世代の待機中だけ ok、error、cancel を受理し待機を終了。ok は値を結果に、error は値をエラーに入れ、cancel は両方を空にする。古い応答、重複、未知の種類は無視。

Python 3.12の標準ライブラリのみ。回答は solution.py をキー、各ファイルの完全なソースを文字列値とするJSONオブジェクトのみ。標準入出力や外部資源を使用しない。

### logic-01 — 制約推論

2台の同一性能のワーカーにA〜Fを各1回割り当てる。時間は整数、開始は0以降、中断不可、1台で同時に1件まで。所要時間はA=4,B=3,C=2,D=4,E=3,F=2。CはA後、DはB後、EはAとBの両方の後、FはCとDの両方の後。終了時刻と次の開始時刻は同じでよい。全件の終了時刻を最小化し、同率なら開始時刻の列[A,B,C,D,E,F]を辞書順最小にする。JSONだけで {"finish":整数,"starts":[整数6個]} を返す。

### trace-01 — 障害解析

3レプリカA,B,Cは各キーについて (版番号,書込元ID) の辞書順最大の値を保持する。IDは A<B<C。削除も値の一種であり、削除記録は残る。各操作は記載順で、送信 X>Y はその瞬間のXの全記録をYに片方向マージする。初期は全て空。操作は Aにx=赤@2、Bにx=青@2、A>B、B>C、Cでx削除@3、Aにy=白@4、C>A、Bにx=緑@3、B>A、A>B、Bにy=黒@4、C>B、B>C。@は版番号。転送で書込元は変わらない。最終的に見える値だけを {"A":{...},"B":{...},"C":{...}} のJSONのみで返す。内部キーはx,yとし、削除または未存在は省く。

### swift-03 — Swift 6の非同期更新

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

### ts-01 — TypeScriptのオフライン同期

オフライン同期の次の2ファイルを修正する。TypeScript 5.8、ES2022、CommonJS、strict、noUncheckedIndexedAccess、exactOptionalPropertyTypes。変更イベントは (user,id) ごとに最大の (rev, 削除フラグ, source, value) を辞書順に採用。revは非負の安全な整数、削除(null)は同版の更新より強い。文字列は正規化せずJSの < で比較。キーには任意の文字列が来る。同一イベントの再配送、順序逆転、分割受信でも結果は不変。mergeはwinnerを使い、削除記録も保持し、user昇順、同一userならid昇順で返す。入力を変更せず、戻り値の編集が入力を壊さないこと。winner単体は入力の一方を返してよい。合計n件でO(n log n)以内。any・型アサーション・型検査抑止は禁止。

model.ts
export type Change = { user:string; id:string; rev:number; source:string; value:string|null };
export function winner(a:Change,b:Change):Change { return a.rev > b.rev ? a : b; }

sync.ts
import { Change, winner } from "./model";
export function merge(base:readonly Change[], incoming:readonly Change[]):Change[] {
  const rows = new Map<string,Change>();
  for (const c of [...base,...incoming]) {
    const key = c.user + ":" + c.id;
    const old = rows.get(key);
    rows.set(key, old ? winner(old,c) : c);
  }
  return [...rows.values()].filter(c=>c.value!==null);
}

指定された2ファイルの名前をキー、完全なソースを文字列値とするJSONオブジェクトだけを返す。公開シグネチャを維持し、外部パッケージ、標準入出力、ファイル、ネットワークは使用しない。

### logic-02 — 制約付き経路最適化

障害復旧のため、拠点SからA〜Hを各1回訪問しSに戻る。移動時間は対称で下表の通り。時刻0に出発し、各拠点では到着後に1分の作業を行う。待機不可。Sでの作業はない。AはEより前、CはGより前、BとFは隣接不可。Dの作業は時刻18までに開始し、Hの作業は時刻12以降に開始する。移動のうちちょうど1回だけ、通常の移動時間が4以上の辺を1分に短縮する。帰路にも使える。制約は短縮後の時刻で判定する。

    S A B C D E F G H
S   0 4 3 5 6 7 4 8 6
A   4 0 2 5 4 3 6 7 3
B   3 2 0 4 6 5 3 2 5
C   5 5 4 0 3 6 2 4 7
D   6 4 6 3 0 2 5 4 3
E   7 3 5 6 2 0 4 5 2
F   4 6 3 2 5 4 0 3 6
G   8 7 2 4 4 5 3 0 3
H   6 3 5 7 3 2 6 3 3

帰着時刻の最小値、最適解の総数（訪問順と短縮位置の組で数える）、最適解で辞書順最小の訪問順（Sを除く8文字）、その順で最小の短縮位置（往路の最初を1、帰路を9）を {"time":整数,"count":整数,"route":"文字列","leg":整数} のJSONだけで答える。

### creative-01 — 成果物生成

日本庭園に五重塔と桜を配置した、色彩豊かで精細なボクセルアートの3Dシーンを作成してください。Chromeで開ける単一HTMLを出力してください。ライブラリの利用は可。外部計測による制限時間は1800秒（30分）です。
