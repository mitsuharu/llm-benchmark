# GitHub Pages

Settings → Pages → Build and deployment → Source を GitHub Actions に設定する。publish workflow は main の更新後、または手動実行でサイトを再生成する。結果削除PRがマージされると次回公開から消える。Git履歴・キャッシュ・forkからは消えない。公開前に機密情報を確認する。

別枠の公開結果は同じ版の results/vX.Y.Z/site-links.json に通常計測IDをキーとして登録する。値は部門名（knowledge、lean、maintenance）から各部門の計測IDへの対応表。モデル、生成上限、推論設定を確認し、部分再計測と初回を区別する。公開記録の削除時には対応するリンクも取り除く。3Dモデリングは、[公開方針](../results/README.md#公開方針) に沿って確認した成果物を results/v0.2.0/creative-02/ に登録する。comparison.json の results にモデルごとの表示名 title、GLBファイル名 file、実行条件、関連する計測ID、採点結果を登録する。比較画面はその順番で全モデルを表示する。ローカルの提出フォルダは配信しない。
