# バージョン管理

VERSION はRunnerとPagesで版を指定しなかったときの既定版。Pages は ?version=0.1.0 のような指定を優先し、未登録の版は既定版へ戻す。リリース時に vX.Y.Z タグで固定する。公開済みの benchmarks/vX.Y.Z と rubrics/vX.Y.Z.md は変更せず、新版へ複製して更新する。誤字修正はpatch、問題追加はminor、既存問題の意味や採点変更はmajorを原則とする。0.xでも公開済み版は固定する。
結果は版ごとに集計し、異なる版の合計点を混ぜない。問題IDは意味が変わる場合に新規IDを割り当てる。結果には benchmark_version と benchmark_commit（受験時のコミットSHA）を記録する。
タグ作成は管理者がレビュー済みコミットに対して行う。自動タグ作成は未実装。
