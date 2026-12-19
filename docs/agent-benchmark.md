# Agent Benchmark v0.1.0（Pilot）

通常のLLMベンチマークとは別の、ツール利用・反復修正を評価する試験実装。現時点の公式ランキングを構成するものではない。通常版の VERSION、問題・得点・結果形式に変更はない。

## Phase 1: Single Agent

保守開発部門の maint-01〜04 の仕様、実装、公開テストを再利用する。Agent用manifestは参照元の版・commit・ファイルのSHA-256を固定する。WindowsのCRLFチェックアウトはLFに正規化する。問題の配点は既存部門を参照する。独立採点については後述する。

Python 3.10以上。起動済みのOpenAI互換APIを接続する。たとえば Unsloth Desktop のAPIを使う場合、作業フォルダの外に `agent-local.json` を作り、実際のモデルIDに変更する。

```json
{
  "base_url": "http://127.0.0.1:8888/v1",
  "model": "MODEL_ID",
  "runtime": "unsloth",
  "include_usage": true
}
```

任意の `runtime_version`、`quantization`、`context_length`、`temperature`、`api_key_env`、`max_request_tokens` も記録できる。context_lengthは申告値であり、サーバーの設定を変えない。temperatureを省略するとAPIの既定を利用する。認証が必要なら環境変数 BENCHMARK_API_KEY（または指定のenv名）を使う。設定ファイルのURL・env名は結果へコピーしない。秘密のない設定例以外をコミットしない。

```sh
python scripts/agent_runner.py doctor --config agent-local.json
python scripts/agent_runner.py run --version 0.1.0 --config agent-local.json --case maint-01 --repeat 1
```

doctorは設定の形式とホストを確認する。API疎通、実際のモデル、GPU使用状況は利用者が確認する。公開テストを実行する場合は信頼できる使い捨てLinux Docker環境で事前にイメージを用意する（WindowsではDockerのLinuxコンテナを使用）。--docker を指定しない場合、テスト操作は unavailable を返し、成功にはしない。

```sh
docker pull python:3.12-slim
python scripts/agent_runner.py run --version 0.1.0 --config agent-local.json --case maint-01 --repeat 1 --docker
```

--case を省略すると4問、--repeat の既定は3。すべて独立した初期ファイルと会話から開始する。モデルに公開仕様とツール操作のJSON形式を渡す。list_files、read_file、write_file、run_public_tests、finish のみ対応。write_file はread_fileで得たSHA-256を必要とし、許可された実装ファイル以外の操作を拒否する。

### 計測と制限

- 1問300秒、累計生成上限8,192 tokens、最大24モデル要求、最大60ツール操作。各リクエストのmax_tokensを残予算以下に制限する。
- SSE usageに生成トークン数がなければ予約した残予算を全量消費扱いとして停止する。実績はnullとし、推測値は記録しない。APIのstream_optionsが非対応の場合はinclude_usage=falseとした別runで接続試験を行えるが、同じ予算の正式比較は不可。
- 生成トークンはAPI usageの報告値であり、推論トークンを含むか・上限が守られるかは実機確認が必要。入力トークンの上限はPhase 1では強制しない。現段階ではすべてofficial=false。
- 子プロセスでモデル要求の強制停止を行い、公開テストには残り時間と最大10秒を適用する。後始末の時間は別途発生し得る。接続を閉じても遠隔APIの生成停止は保証しない。
- 出力は local-runs/agent/<run-id>/ の result.json、answers.json、各回のファイル集合JSON。途中の状態はチェックポイントに保存し、実行中マーカーと完了行を区別する。中断した回は自動採点・自動再開しない。内部推論や生のSSEイベントを保存しない。成果物や結果を公開する前には機密情報を確認する。
- 成果物はホスト上で実行せず、公開テストは明示指定時のみネットワークなし、非root、read-only、ホストマウントなし、固定イメージIDの使い捨てコンテナで実行する。候補コードと同一コンテナのテストであるため、偽装検出を含む独立採点の代替にはならない。Docker隔離は完全な防御ではない。

## 検証

```sh
python -m unittest discover -s tests -p test_agent_runner.py
python -m unittest discover -s tests
```

CIでは模擬SSE、手書きfixture、操作制限、予算・タイムアウトを検証し、生成コードを実行しない。実際のAPIとDockerでの動作はPilotで検証する。

## Phase 2: Pipeline Agent（逐次実行）

同一モデルで Planner → Coder → Reviewer → 修正担当（Coder）を順番に実行する。各段階は独立した会話履歴を持つ。PlannerとReviewerは読み取り・公開テストだけを利用でき、handoffで次の担当へ作業連絡を渡す。Coderは実装を更新し、finishでレビューへ進む。最後の修正担当は新規会話で仕様・計画・レビューと現在の実装を受け取り、finishで最終提出する。途中でタイムアウト・予算切れ・APIエラーになればそこで終了し、途中成果物を保持する。

```sh
python scripts/agent_runner.py run --version 0.1.0 --config agent-local.json --orchestrator pipeline --case maint-01 --repeat 1 --docker
```

Single AgentもPipeline Agentも同じ300秒・生成8192 tokens・呼び出し上限を共有する。Pipelineは累積生成予算を各段階の20%, 60%, 80%, 100%に制限する（端数切捨て）。以前の段階の未使用予算は次段階に引き継ぐ。各段階の上限を超える報告usageを受けた場合は予算超過とする。この条件はPilotのハーネス版0.1.1に固定し、旧版と区別する。

- 役割ごとの操作・時間・トークン・状態、handoffのUTF-8バイト数を記録する。作業連絡本文は会話間で受け渡すだけで、公開候補となるresult.jsonには保存しない。
- PlannerやReviewerが不正な変更操作・finishを要求した場合は拒否する。Reviewerは公式採点者ではない。
- 途中のCoderのfinishはチーム完了ではない。最終段階まで終了した場合のみcompleted。
- 同じ上限でもモデルの実計算量や文脈の長さは同じではない。実機検証前のためofficial=falseを維持する。

## Phase 2b: Independent Agent（独立候補選択）

同じ初期状態・仕様から3つの独立した候補を順番に生成する。候補同士は会話もファイルも参照しない。最後のSelectorだけが完成候補の実装を読み、必要なら公開テストを行い、1つを提出する。候補や公式テストを変更することはできない。

```sh
python scripts/agent_runner.py run --version 0.1.0 --config agent-local.json --orchestrator independent --case maint-01 --repeat 1 --docker
```

チームの時間・呼び出し・生成上限はSingle/Pipelineと同じ。累積生成上限を3候補とSelectorに25/50/75/100%で割り当て、未使用分を引き継ぐ。打ち切りや段階の予算切れになった候補は選択対象外。インフラエラー、全体の時間切れ、過剰生成は試行を中止する。候補がない、またはSelectorが完了しない場合は最終提出と扱わない。個別候補のチェックポイントはlocal-runs内のcandidates/<case>/<number>/に置き、エージェント間で共有しない。最終answers.jsonは選択された成果物のみ（未選択時は初期状態、statusを併記）。

ハーネス版0.1.2で追加。全結果は引き続きofficial=false。

## Phase 3a: 独立採点（Pilot）

受験者の実行とは別の信頼された担当者が、同一Dockerイメージで採点する。元の結果・回答・チェックポイントの対応関係、問題と採点器の固定SHA-256を確認する。追加テストは受験環境には渡さない。

```sh
docker pull python:3.12-slim
python scripts/agent_grade.py local-runs/agent/RUN_ID --docker
```

既存の保守開発採点規則どおり、既存テストを通過した場合に追加テストの成功割合で得点を配分する。途中までの有効なスナップショットも採点するが試行状態を維持する。インフラ障害・未実行回はnull、Independentで候補未選択は0とする。各問題は全指定回の点数が揃った場合のみ平均し、4問×3回が揃った場合のみ暫定合計点を算出する。

- 元のresult.json・answers.jsonは上書きせず、grade-<id>.jsonに評価と参照元SHA-256、DockerイメージIDを記録する。
- 正式な順位は出さず、official=false・review_status=requiredを維持する。既存採点器の自動テスト結果は暫定評価であり、禁止操作やテスト偽装等は独立レビューで確認する。
- CIでは手書きfixtureで受験ファイルの対応・一貫性・欠測・集約を検証し、生成物を実行しない。

## Phase 3b: 公開候補の検証・配置（Pilot）

受験者と別の投稿担当が、独立評価・回答・成果物を確認し、秘密・個人情報・内部推論が公開データに含まれていないことを確認する。元の計測ファイルと採点レポートのhashが一致する必要がある。除外や秘匿が必要なら公開せず別途扱う。--reviewed はレビュー確認の申告であり、自動の機密検出ではない。

```sh
python scripts/agent_submission.py local-runs/agent/RUN_ID --grade local-runs/agent/RUN_ID/grade-ID.json --run-id PUBLIC_RUN_ID --reviewed
python scripts/agent_validate.py
```

results/agent/v0.1.0/PUBLIC_RUN_ID に result.json・answers.json・grade.json・各回の確定チェックポイント・publication.json のみ配置する。候補途中ファイル、生ログ、接続設定はコピーせず、既存IDを上書きしない。公式ランキング外のPilotのみ。PR・push・マージは行わない。検証では採点と集約の対応を確認し、候補コードは実行しない。

## 比較用プロファイル（ハーネス0.1.3）

| profile | 実時間 | 累計生成上限 | 累計入力上限 | usage必須 |
| --- | ---: | ---: | ---: | --- |
| pilot | 300秒 | 8192 | なし | いいえ |
| fixed-tokens-32k | 1800秒 | 32768 | 131072 | はい |
| fixed-time-300s | 300秒 | 32768 | 131072 | いいえ |
| fixed-time-1800s | 1800秒 | 32768 | 131072 | いいえ |

```sh
python scripts/agent_runner.py run --version 0.1.0 --config agent-local.json --orchestrator pipeline --profile fixed-tokens-32k
```

累計入力はAPIのusage受領後に検証し、上限を超えた応答の操作は実行しない。入力上限を要求前に厳格制限するには同一トークナイザーが必要なため、現段階では事後検証のみ。usageが欠測した場合は合計をnull、既知入力の下限だけを記録する。fixed-tokensでは必要なusageが得られなければusage_unavailableとして打ち切る。各比較プロファイルでは1回のAPI生成上限を8192とし、ローカル設定の max_request_tokens でさらに小さく制限できる（例: 2048）。総予算は全要求の合計であり、コンテキスト長の保証ではない。時間プロファイルは安全上限としてトークン制限も持つ。実際のトークン報告・推論内訳、キャッシュ、サーバー停止を確認するまではすべてofficial=falseであり、正式な計算量比較を保証しない。

## Phase 4a: Pages用の独立データ生成

```sh
python scripts/build_site.py
python scripts/agent_build_site.py
```

通常のdist/data.jsonは変更せず、dist/agent/data.jsonとdist/agent/runs/v0.1.0/<run-id>/detail.jsonに、検証済みのPilot結果・暫定採点・回答をJSONとして出力する。公式ランキングとは分離する。欠測のある計測値の中央値はnullとし、試行数・完了数・状態を併記する。削除されたrunの詳細は再ビルド時に除去する。この段階では画面の追加・公開は行わない。

## 役割ごとのモデル・接続先（ハーネス0.1.4）

従来の単一接続先の設定はそのまま使用できる。異種モデルや複数PCを使う場合は、ローカルの設定JSONを次の形式にする。

```json
{
  "models": {
    "large": {
      "base_url": "http://127.0.0.1:8080/v1",
      "model": "large-model",
      "host_id": "r9700"
    },
    "small": {
      "base_url": "http://192.0.2.10:8080/v1",
      "model": "small-model",
      "host_id": "rtx4070",
      "max_request_tokens": 2048
    }
  },
  "default_model": "large",
  "roles": {
    "planner": "large",
    "coder": "small",
    "reviewer": "large"
  }
}
```

接続先とモデル名は実環境に置き換える。役割の指定がなければdefault_modelを使用し、repairのみcoderの指定を優先する。single、planner、coder、reviewer、repair、candidate-1〜3、selectorを設定できる。実行は順次であり、並列GPU実行ではない。時間・トークン・呼び出し上限はチーム全体で共有する。fixed-tokensでは参加する全モデルがusageに対応している必要がある。異なるトークナイザーの合計は参考値であり、同種モデルとの厳密な計算量比較ではない。

各接続先に認証が必要な場合はそのモデル設定にapi_key_envで環境変数名を指定する。チーム設定では暗黙にBENCHMARK_API_KEYを他の接続先へ転送しない。従来形式の認証仕様は維持する。公開結果には接続URL・認証環境変数名を含めず、モデル情報、役割とモデルキーの対応、各段階と要求のモデルキーを記録する。host_idは任意の公開用ラベルであり、GPUやホストの実測・認証を意味しない。機密情報を含まないラベルを使う。環境の自動検出はRunnerのホストのみ。複数モデルを使用した結果では従来のmodel要約はnullとなり、modelsとrolesを参照する。

## 次の実装

1. 投稿Skill、Agent専用GitHub Pagesの画面・比較画面。
2. 実機試走、正式プロファイルの条件固定。
3. 並列Manager、複数ホストの実測、協調専用の新問題。

既存のagent_casesはBlender用であり、変更しない。新部門の問題・プロフィール・採点方式が正式に固定されるまではPilotとし、通常の計測依頼は引き続き VERSION の版で実行する。
