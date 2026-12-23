# creative-02　キャラクター三面図からの3D造形

[参考リンク（X）](https://x.com/Remake___/status/2132845161277501606) と [Eas00000n/bigfatfish-test](https://github.com/Eas00000n/bigfatfish-test/tree/448a2800517c14df2520b4f103f3f6ed9c868c73) を参照した独自の日本語課題。実施条件は [原課題](https://github.com/Eas00000n/bigfatfish-test/blob/448a2800517c14df2520b4f103f3f6ed9c868c73/agent/PROMPT.md) を参考にした。デザインシートとキャラクターは参照元および[本リポジトリのMITライセンス](../LICENSE)の対象外で、権利は原権利者に帰属する。権利者の条件に従ってテストに利用し、生成モデルとレンダリングも[公開方針](../results/README.md#公開方針)に従う。

[問題文](../benchmarks/v0.2.0/questions/creative-02.md) は画像を読めるエージェントとBlender 5.0以上を使う。テキストAPIの通常問題・五重塔のHTML生成とは独立した agent_cases に登録している。一括計測の回数や得点には含めない。通常の受験用スキルのツール禁止ルールはこの別枠には適用しない。

## 作品の比較

[3Dモデリング比較](https://mitsuharu.github.io/llm-benchmark/compare.html) では、モデル名の一部とモデル区分で絞り込み、名前・得点・計測日で並べ替えられる。各カードの「比較」にチェックを入れると、検索条件を変えても選択が残る。「選択した作品のみ表示」を押すと検索と区分が解除され、選んだ作品のモデルと採点内訳を同じ順番で確認できる。

「視点を同期」がオンなら、1作品をドラッグすると他の作品も同じ角度に回転する。表示領域に入った作品から3Dファイルを読み込む。

## 出題と確認

1. [固定版の reference.jpg](https://github.com/Eas00000n/bigfatfish-test/blob/448a2800517c14df2520b4f103f3f6ed9c868c73/reference.jpg) と同一の[同梱シート](../benchmarks/v0.2.0/reference.jpg)を使用する。出題時に外部アクセスは不要。別の場所の同一ファイルを指定する場合はIDの前にパスを渡す。
2. 次のコマンドでGit blob IDを照合し、未使用IDの出題フォルダを作成する。既存ディレクトリは上書きしない。

```sh
python scripts/creative_02.py prepare trial01
```

3. 表示されたフォルダの TASK.md と reference.jpg だけを、隔離した作業環境の受験者に渡す。TASK.md に従って同じフォルダに提出させる。評価者は開始・終了を外部計測する。固定の時間上限は設けず、途中で停止した場合は未完了として記録する。
4. 2ファイルを残したまま、提出物を含む作業フォルダを検査する。

```sh
python scripts/creative_02.py check local-runs/creative-02/trial01
```

検査はローカルで完結する。提出コードやblendを開かず、固定原図、ID、ファイル有無、PNGの先頭と寸法、日時、採用回の範囲を確認する。表示される時間は受験者の記録に基づく。PNG全体の復号、造形、面数、モデル再生成は検証しない。

5. [採点基準](../rubrics/v0.2.0.md#creative-02blenderエージェント別枠100点) で独立採点し、外部計測時間、使用モデルと推論設定、エージェント、Blender版、試行回数、採用回を記録する。初回は各モデル1試行の予備比較とする。複数回の場合は各試行の得点を残す。通常点やcreative-01と合算せず、ツール構成が異なる結果を区別する。Pages用にGLBを用意する場合は、変換結果、採点内容と再配布条件を確認し、原則公開する。

## 原課題のライセンス

MIT License

Copyright (c) 2026 Eas00000n and bigfatfish-test contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
