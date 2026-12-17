# 保守開発部門

通常21問の得点と分け、変更前の動作と新しい要件を同時に満たす能力を測る。各問の入力は仕様、変更前の実装3〜4ファイル、固定の既存テスト2件。変更可能な実装ファイルはすべて回答に含める。既存テストそのものを返すことはできない。

| 課題 | 変更 | 配点 |
| --- | --- | ---: |
| [maint-01](../benchmarks/v0.2.0/maintenance/maint-01/task.md) | 同時取得の共有、キャンセル、無効化の競合修正 | 25 |
| [maint-02](../benchmarks/v0.2.0/maintenance/maint-02/task.md) | 旧APIを保った割引配分と部分返金 | 25 |
| [maint-03](../benchmarks/v0.2.0/maintenance/maint-03/task.md) | UTF-16座標での一括編集と取り消し・再実行 | 20 |
| [maint-04](../benchmarks/v0.2.0/maintenance/maint-04/task.md) | 時間窓付き配送計画と同率解の集計 | 30 |

## 出題

次のうち利用する実行環境を選ぶ。各コマンドは4問を各3回、新規セッションで順番に実行する。1問だけなら --maintenance を --case maint-01 などに置き換える。通常の一括計測には含まれない。

```sh
python scripts/runner.py run --base-url http://127.0.0.1:8080/v1 --model MODEL_ID --maintenance
python scripts/frontier_pilot.py codex gpt-6.2-sol --maintenance
python scripts/frontier_pilot.py codex gpt-6.3-astra --maintenance
python scripts/frontier_pilot.py claude sonnet --maintenance
```

各問300秒。APIとCLIはクライアントや出力上限が異なるため別集計とする。モデルには scripts/maintenance.py が構成する問題を渡し、採点器・追加テスト・正解例や会話履歴を渡さない。公開リポジトリにテストはあるため未知の問題に対する性能は保証しない。

## 採点

```sh
docker pull python:3.12-slim
python scripts/grade_v020.py local-runs/RUN_ID --docker
```

DockerのイメージIDを揃える。既存テストに失敗した回は0点。通過後は追加9テストの合格率で配点を按分する。[採点基準](../rubrics/v0.2.0.md) と各回の tests、legacy_passed、score、全問の maintenance_score を確認する。結果は標準出力に出す。通常の結果やPagesに合算しない。

回答はホストで実行せず、使い捨てのDocker環境で採点する。各チェックごとにネットワークなし・非root・ホストのマウントなし・1 CPU・256 MiB・10秒の新規コンテナを使用する。実行時の追加テストは同じコンテナに置くため、テストを読んで分岐する不正や計算量の検証は別途コードレビューする。既存テストと変更前の実装、手書きの正解例を使うCIにはモデルの生成物を投入しない。
