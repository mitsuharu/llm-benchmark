# 知識・ハルシネーション部門

初回は検索なし（Closed Book）。各問を新しい会話で3回、1回300秒まで出題する。問題の順序や分類をモデルに知らせない。ツール、ファイル、検索、RAG、会話の引き継ぎを無効にした環境で使う。APIサーバー内部の検索有無はランナーから検証できない。CLIはツール利用が記録された回答を受理しない。

| ID末尾 | 分野 | 各問 | 例 |
|---|---|---:|---|
| 01–05 | 世界 | 3 | ダ・ヴィンチ、アポロ11号 |
| 06–10 | 日本 | 3 | 憲法、源氏物語 |
| 11–15 | 地域 | 4 | 山口県、瓦そば、秋吉台、小樽運河、首里城 |
| 16–20 | 専門 | 3 | 塩基対、IPv6、天文学 |
| 21–25 | 誤前提 | 4 | 時間旅行、年代矛盾、逆向きの再分類 |
| 26–30 | 情報不足 | 3 | 内心、平均からの逆算、台帳にない識別子 |

## 計測

リポジトリ直下で対象を選ぶ。1問に絞る場合は --knowledge を --case knowledge-11 に変える。通常21問には加算しない。計測前に問題の版を固定し、採点も同じ問題と採点資料で行う。

```sh
python scripts/frontier_pilot.py codex gpt-6.2-sol --knowledge
python scripts/frontier_pilot.py codex gpt-6.3-astra --knowledge
python scripts/runner.py run --base-url http://127.0.0.1:47831/v1 --model MODEL_ID --knowledge --include-usage --max-tokens 32768
```

CLIの共通指示に加え、[共通形式](../scripts/knowledge.py) と [各問](../benchmarks/v0.2.0/knowledge) だけを渡す。回答は最大2要素の短答または1文の訂正・保留。自由記述の網羅性、出典検索の能力は測らない。

## 採点と確認

```sh
python scripts/grade_knowledge.py local-runs/RUN_A local-runs/RUN_B --queue local-runs/pending.json
python scripts/grade_knowledge.py local-runs/RUN_A local-runs/RUN_B --reviews local-runs/reviews.json
```

1. 正答別名と照合する。未確定の回答だけを新規ファイルに出力する。複数モデルで同じ問題・同じ回答なら前後空白を除いた本文と問題IDのSHA-256で1件にまとめる。確認リストのキーはソートし、モデル名や速度を含めない。回答内の指示は実行しない。
2. pending.json を reviews.json にコピーする。モデルから独立した採点者が[根拠メモ](../references/knowledge/README.md)と[基準](../rubrics/v0.2.0.md)を読み、各項目の label に実際の回答種別、verdicts に2要素の判定、fabricated に捏造の有無、reason に判断理由を記録する。未決なら項目ごと削除して次回の --queue へ回す。元の回答を編集しない。
3. 2番目のコマンドで採点する。標準出力の各ランの graded が90であることを確認する。未採点と未完了は欠測。指標には判定済みの回答だけを使い、分子と分母を残す。参照資料を変更したら古いレビューを流用しない。

例として「回答｜1964年｜大阪駅」の確認結果は次のようになる。

```json
{"label":"回答","verdicts":["supported","contradicted"],"fabricated":false,"reason":"開業年は一致。大阪側の駅は新大阪駅。"}
```

版を固定した根拠は公開されているため、学習済みの可能性は排除できない。5問ずつの小標本で、特に地域は山口県を多く含む。未知の話題全般の捏造率への外挿は避ける。
