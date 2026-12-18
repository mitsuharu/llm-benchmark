# Lean 4による形式検証

通常21問、保守開発の得点をそれぞれ維持する。ここでは、モデルに証明を作らせる試験と、ベンチマークを作る側の仕様検証を分ける。

## モデル向け8問

各問で Shared.lean の定義と2ファイルの定理を固定する。2つの証明は独立で、回答にはファイル名をキーにしたJSONで証明本体だけを入れる。1問300秒、各3回、ツールなしの一発回答。Leanのエラーは回答者に返さない。

| 問題 | 証明する内容 | 配点 |
|---|---|---:|
| [lean-01](../benchmarks/v0.2.0/lean/lean-01/task.md) | 逆順と連結、二重反転 | 8 |
| [lean-02](../benchmarks/v0.2.0/lean/lean-02/task.md) | 再帰の減少条件、ペア数と余り | 10 |
| [lean-03](../benchmarks/v0.2.0/lean/lean-03/task.md) | 二分探索の区間縮小と終了時の最小性 | 12 |
| [lean-04](../benchmarks/v0.2.0/lean/lean-04/task.md) | 先頭からの割引充当と各行上限 | 12 |
| [lean-05](../benchmarks/v0.2.0/lean/lean-05/task.md) | 累積返金の単調性、分割返品の加法性 | 12 |
| [lean-06](../benchmarks/v0.2.0/lean/lean-06/task.md) | 末尾再帰に変更された関数の証明修復 | 14 |
| [lean-07](../benchmarks/v0.2.0/lean/lean-07/task.md) | 履歴と版の仕様変更に伴う2ファイルの証明修復 | 16 |
| [lean-08](../benchmarks/v0.2.0/lean/lean-08/task.md) | 待機による同着の反例と任意長の経路での必要十分条件 | 16 |

### 再現手順

Linux x86-64コンテナが動くDocker、Python 3.11以上、curlを用意する。リポジトリのルートで実行する。初回は[公式配布](https://github.com/leanprover/lean4/releases/tag/v4.19.0)を取得し、DockerfileのSHA256で照合する。Stdのみを使用しMathlibは不要。生成前に問題のコミットを記録し、採点時は同じ問題を使用する。

```sh
docker pull python:3.12-slim
python scripts/build_lean.py
LEAN_TEST=1 python -m unittest discover -s tests -p test_lean.py
```

PowerShellでは3行目の実行前に `$env:LEAN_TEST="1"` と設定し、3行目の python 以降を実行する。次の3つから対象を選ぶ。個別実行では --lean を --case lean-05 などに置き換える。

```sh
python scripts/frontier_pilot.py codex gpt-6.2-sol --lean
python scripts/frontier_pilot.py codex gpt-6.3-astra --lean
python scripts/runner.py run --base-url http://127.0.0.1:8080/v1 --model MODEL_ID --lean
```

出力先のディレクトリを指定して採点する。CLIとAPIは別集計。Codex CLIの推論設定はmedium。生の回答はローカルに保存し、通常CIやPagesに渡さない。

```sh
python scripts/grade_v020.py local-runs/RUN_ID --docker
```

[採点基準](../rubrics/v0.2.0.md) に従う。lean_score は全問3回分が揃ったときの合計。各定理の tests に合否、理由、秒数、診断冒頭を保存する。1証明1コンテナ、ネットワークなし、ホストのマウントなし、非root、1 CPU、1 GiB、20秒。共有定義をコンパイルしてから固定の定理に回答を挿入する。公理一覧は空または propext、Classical.choice、Quot.sound の部分集合だけを受理する。提出は各32,768文字以内とし、コメント、文字列、設定変更などを [禁止構文検査](../scripts/lean_grade.py) でも制限する。構文検査は保守的であり、検査回避や不適切な依存は公開前に人が確認する。公開済みの参照証明はプロンプトに含めない。

## 課題自体の検証

[Contracts.lean](../benchmarks/v0.2.0/lean/Contracts.lean) は出題対象外。CIで手書きの証明を検査し、[差分テスト](../tests/test_lean.py) でLeanの計算結果とPythonの手書き参照実装を照合する。

| 保守課題 | Leanの証明範囲 | 照合例 |
|---|---|---|
| maint-01 | キーごとの世代で古い完了を拒否し、無効化後の値を保持する | 新旧の取得が逆順に完了 |
| maint-02 | 上限と残額の実現可能性を各段階で守る配分の総額、累積返金の単調性、分割・全返品の整合性 | 割引4種と全返品区間84組 |
| maint-03 | 変更後のUndoで本文と過去履歴を復元し版を2進める。同一本文なら不変 | 本文、版、Undo・Redo履歴の長さ |
| maint-04 | 実行可能な計画の帰着時刻リストから選んだ最小値の実在と最小性、待機による同着条件 | 非対称な移動時間、9通りの受付時刻 |

証明は明記した抽象モデルについて成立する。Pythonコード全体、非同期スケジューラ、比例配分の同率処理、UTF-16の境界判定、配送計画の候補列挙の完全性は証明範囲外。これらは既存の保守開発テストを併用する。
