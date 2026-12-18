文書編集APIを拡張する。文字列はUnicodeスカラー値の列。改行はLFまたはCRLF。全APIで位置は0始まりのUTF-16コード単位の絶対位置。サロゲートペア内とCRLF内の位置は禁止。範囲外・逆転・boolや非整数の位置・不正な操作・孤立サロゲートはValueError。

- offsets.index(text, pos) は有効な位置からPythonの文字インデックスを返す。
- edits.apply(text, changes) は変更のリストから新しい文字列を返す。変更は(start,end,replacement)の3要素タプルかリスト。全位置は編集前の同じ文書を参照し、半開区間を文字列に置き換える。入力は変更しない。正の長さの範囲同士の重なりと、その内部への挿入は禁止。隣接と境界への挿入は許可。同一点では直前の置換の出力、入力順の全挿入、その点から始まる置換の出力の順。新たにCRLFができてもよい。
- history.Document(text) の公開属性text、revision（初期0）を維持する。commit(expected,changes) は最初にexpected（非負整数、bool不可）を検査。不正型・負数はValueError、版不一致は変更内容に関係なくRuntimeError。成功時はapplyで全変更を原子的に適用し、実際に本文が変わるときだけ履歴に1件積みredoを消す。undo()とredo()を追加し、実際に本文が変化するたびrevisionを1増やす。全操作は現在のrevisionを返す。失敗や空振り・同一内容は本文・版・履歴を一切変えない。
- applyの計算量は文書長L、変更数M、挿入文字合計Rに対してO(L+R+M log M)以下。offsetsの座標検証ロジックを共有し、変更ごとに文書全体を走査しない。
