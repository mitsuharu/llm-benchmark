# LLM Benchmark

日本語理解・モバイル開発・設計・推論・成果物生成を評価する公開ベンチマーク。

既定は **v0.2.0**。[新問題・実行採点・比較手順](docs/v0.2.0.md)。固定21問100点と別枠のPagoda Garden風HTML生成問題。受験者には [Agent Skill](skills/llm-benchmark/SKILL.md) または対象問題のみを渡し、採点者には対象版の採点基準を渡す。各問を新規会話で3回実施し、速度は外部実測で記録する。

- [問題一覧](benchmarks/v0.2.0/manifest.json)
- [測定結果](results/README.md)
- [開発ルール](AGENTS.md)

## 計測結果の比較

[結果一覧](https://mitsuharu.github.io/llm-benchmark/) で「比較するモデルを選択」を押し、同じ版の計測を2〜4件選んで「横並びで比較」に進みます。初回と再計測は別々に選べます。検索・モデル区分を変えても選択は残り、版を変えると解除されます。

結果一覧の「Creative」→「五重塔と日本庭園の比較」で、選択した版の creative-01 作品を見比べられます。「比較」にチェックして「選択のみ」を有効にすると、選んだ作品を並べてURLで共有できます。画像をクリックすると元のHTMLが別タブで開きます。追加試験には条件名が付きます。

作品追加時は `python scripts/build_site.py` で生成した `dist/gardens.json` の `path` にある隔離済みプレビューをChromeで開きます。描画を確認し、表示領域800×540のスクリーンショットを `site/gardens/<digest>.jpg` に保存して再ビルドします。`digest` は同じ項目にあるハッシュ値です。画像がない作品は「プレビュー画像なし」から開けます。

結果一覧または計測比較の「3Dで比較」から、選んだ順に3D作品を表示できます。作品がある計測だけが対象です。逆に、3D比較で2〜4作品を選んで「計測結果を比較」を押すと、選んだ順に計測結果を表示します。絞り込みで非表示になった選択作品も含みます。3D比較の「URLをコピー」で作品の選択、選択のみ表示、検索、モデル区分、並び順、視点同期のオン・オフを共有できます。カメラの角度と倍率は共有されません。

部門と指標を切り替え、問題行を開くと試行ごとの回答・採点根拠を確認できます。「計測環境を比較」でGPUや生成条件を確認し、「URLをコピー」で選択・絞り込み・開いた問題と試行番号を共有できます。スマホでは表を横にスクロールします。

得点の合計は選択した全件で配点が同じ、かつ採点済みの問題だけを対象とします。欠測と0点を区別し、共通問題がない場合は合計を表示しません。「得点差あり」は採点値が2つ以上あり、表示上の得点が異なる問題を抽出します。比較の対象は計測条件ごとの実測値です。実行環境や推論設定の違いにご注意ください。

## ベンチマーク版の選択

**版の指定がなければ 0.2.0 で計測してください。** 「0.1.0で計測して」「v0.1.0で再計測して」と明示された場合だけ、旧版の問題・配点・採点基準を使ってください。旧版での実行はその依頼だけに適用し、既定版は変更しません。

| 依頼例 | Runner の版指定 | 保存先 |
| --- | --- | --- |
| 「このモデルをベンチマークして」 | 省略（既定は `--version 0.2.0`） | [results/v0.2.0/](results/v0.2.0/) |
| 「0.1.0で計測して」 | `--version 0.1.0` | [results/v0.1.0/](results/v0.1.0/) |

[計測Skill](skills/run-llm-benchmark/SKILL.md) で版を決め、[受験Skill](skills/llm-benchmark/SKILL.md) には対象版と問題IDを渡します。[採点Skill](skills/evaluate-benchmark-result/SKILL.md) と [投稿Skill](skills/submit-benchmark-result/SKILL.md) では、計測記録の `benchmark_version` を引き継ぎます。

| 版 | 通常問題 | 結果と採点 |
| --- | --- | --- |
| **0.2.0** | 従来12問を50点、新規9問を50点に再配分 | [結果一覧](https://mitsuharu.github.io/llm-benchmark/?version=0.2.0) · [採点基準](rubrics/v0.2.0.md) |
| 0.1.0 | 従来12問で100点。既存の得点は維持 | [結果一覧](https://mitsuharu.github.io/llm-benchmark/?version=0.1.0) · [問題](benchmarks/v0.1.0/manifest.json) · [採点基準](rubrics/v0.1.0.md) |

Runner は版指定を省略すると [VERSION](VERSION) を使う。旧版の再計測は `python scripts/runner.py run --version 0.1.0 --base-url http://127.0.0.1:8080/v1 --model MODEL_ID`。旧版には対応する問題文と採点基準を使う。合計点は同じ版で比較し、版をまたぐ場合は共通問題の得点率を比較する。どちらも一括実行には別枠のHTML生成を含む。

保守開発・Lean・知識・3D造形は0.2.0専用の別枠。各部門の得点は通常点に含めない。[独立部門の計測記録](results/v0.2.0/) はリポジトリで参照できる。

### 知識・ハルシネーション（任意・独立100点）

[外部検索なしの30問](docs/knowledge.md)。短答の正確さ、誤前提の訂正、情報不足の認識、捏造と過剰拒否を分けて測る。

### Lean形式検証（任意・独立100点）

[Lean 4の8問と課題の仕様証明](docs/lean.md)。モデルには16個の証明を出題する。保守開発4問の性質は別にLeanで検証し、Python参照実装と照合する。

### 保守開発（任意・独立100点）

[4つの小規模プロジェクト](docs/maintenance.md) で、既存テストを保ったまま非同期キャッシュの競合修正、割引と部分返金の仕様変更、UTF-16文書の一括編集と履歴管理、時間窓付き配送計画の拡張を行う。通常21問の点数と分けて集計する。

### 創作別枠（画像入力とBlenderが必要）

[creative-02 キャラクター三面図からの3D造形](docs/creative-02.md) を追加。通常の一括計測には含めず、専用手順で5方向の造形を評価する。

**ライセンスの適用範囲**　同梱の[キャラクターデザインシート](benchmarks/v0.2.0/reference.jpg)と描かれたキャラクターは本リポジトリの[MITライセンス](LICENSE)の対象外です。権利は原権利者に帰属します。[出典と利用上の注意](docs/creative-02.md)を確認してください。

## 結果投稿・公開

初回・再計測とも、各回の回答と生成物を含めて[原則公開](results/README.md#公開方針)します。公開を希望しない場合は計測時に指定してください。

- [投稿用Skill](skills/submit-benchmark-result/SKILL.md)
- [バージョン管理](docs/versioning.md)
- [Pages設定](docs/pages.md)

## Runner（初期実装）

Python 3.10以上。起動済みOpenAI互換APIを使用する。

```sh
python scripts/runner.py doctor --submit
python scripts/runner.py run --base-url http://localhost:8080/v1 --model MODEL_ID --runtime llamacpp --case ja-01
```

結果は local-runs に保存。採点・投稿は別Skillで行う。Strata / Project Maya は互換APIが利用可能な場合に接続できる。実機検証、自動起動は今後の対応。既定3回の独立リクエストを行い中央値と個別結果を保存する。タイムアウト時は子プロセスを終了する（部分回答の保存は未対応）。

- [実行Skill](skills/run-llm-benchmark/SKILL.md)
- [採点Skill](skills/evaluate-benchmark-result/SKILL.md)

Unsloth Desktop などストリーミング時の使用量リクエストに対応する API では、`--include-usage` を指定するとトークン数を要求できます。API が速度を返す場合は、その値も記録します。認証が必要な場合は実行環境の `BENCHMARK_API_KEY` を使います。

初回はモデルとランタイムの既定の推論設定で計測します。失敗した問題は原因を確認し、設定を一つずつ調整して別の run で再検証します。Thinking を使うモデルが生成上限に達して本文が空だった場合は、対応ランタイムで推論予算を2,048トークンに設定します。推論予算は最終回答の前に使う推論トークンの上限で、生成上限とは別に記録します。[再検証手順](skills/run-llm-benchmark/SKILL.md#本文なしの打ち切りからの再検証)

### AI に実行を依頼するプロンプト例

Runner を操作できる AI に、次の例を渡してください。ランタイム、API URL、対象モデルは実際の環境に合わせて変更します。

```text
このリポジトリの AGENTS.md と実行・採点・投稿用 Skill に従って、
ローカル LLM ベンチマーク v0.2.0 を実行してください。

- Windows PC 上で起動済みの Unsloth Desktop を使います。
  API URL は http://127.0.0.1:8888/v1、対象は Gemma 4 12B です。
  実際のモデル ID を API で確認し、既存のモデルを再利用してください。
- Runner の doctor を実行し、OS、CPU、GPU、VRAM、RAM を記録してください。
  この PC の API にアクセスできない場合は、その旨を報告してください。
- まず ja-01 を3回試し、正常に計測できたら別枠を含む全22問を各3回実行してください。
  API が対応する場合はトークン数と生成速度も取得してください。
- 回答を独立採点してください。問題文、各回の回答本文、得点と根拠、
  計測値、実行環境が対応するよう result.json と answers.json にまとめてください。
  未計測・未評価の値は null にしてください。
- 結果・各回の最終回答・生成物は原則公開してください。機密情報や内部推論ログは除外してください。
  結果投稿 PR を作成し、マージ後に Pages の詳細ページへの反映を確認してください。
```

### llama.cpp の準備

公式リリースの固定タグ・ZIP名・信頼できるSHA-256を指定する。

```sh
python scripts/runtime.py --version BUILD_TAG --asset ASSET.zip --sha256 EXPECTED_SHA256
```

取得は計測前に行う。追加のGPU依存ライブラリが必要な配布物やZIP以外は手動準備する。取得した llama-server を起動してから Runner に接続する。`--model-file` はローカルGGUFのSHA-256を記録する（APIが実際にそのファイルを使用することは利用者が確認する）。

### 自動起動モード

既存バイナリとGGUFを再利用する。

```sh
python scripts/runner.py run --server-binary /path/to/llama-server --model-file /path/to/model.gguf --model MODEL_ID --context-length 4096 --gpu-layers 99 --case ja-01
```

または `--server-binary` の代わりに `--auto-prepare --runtime-version BUILD_TAG --asset ASSET.zip --archive-sha256 SHA256` を指定する。ローカルサーバーの起動時間は推論時間と別に記録し、終了時に停止する。実機検証は未実施。モデルの自動取得は行わない。

### 結果投稿の準備

独立採点済みJSONを確認し、機密情報を除去した後、`python scripts/submission.py PATH/result.json --run-id RUN_ID --reviewed` で公開用ディレクトリに配置・検証する。このコマンドが配置するのは `result.json` のみ。[公開方針](results/README.md#公開方針) に従い、各回の回答をまとめた `answers.json` と成果物も手動で追加し、投稿Skillに沿って原則公開する。

ハードウェア情報はRunnerを実行したホストの情報。NVIDIA GPUは nvidia-smi で検出する。AMD/Intel GPUやリモート推論機の情報は手動指定する。
