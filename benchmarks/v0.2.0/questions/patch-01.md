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
