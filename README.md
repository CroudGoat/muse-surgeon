# muse-surgeon

Muse のメモリに対する「定期手術」スキル。古くなった事実、矛盾、重複、派生層に残ったゾンビ記述を、**claim（主張）単位**で診断し、承認ゲートを通してから修復する。

`MEMORY.md` 自体は常に人間可読なプレーンな Markdown のまま保ち、機械的な管理情報はサイド台帳 `~/workspace/muse-surgeon/claims.jsonl` に分離する。

## 特徴

- **claim 単位の管理**: 台帳の各 claim は statement（主張文）、双時間の有効期間（valid_from / valid_to）、supersede チェーン、出典（quote 検証済みの source_refs）を持つ。
- **削除ではなく無効化**: claim を Drop することはない。表面からの除去は dormant（休眠）化か、有効期間の終了として記録される。
- **quote 検証**: 新規 claim は、出典ファイル内に quote が実在することを決定論的に検証してからでないと登録できない（行番号はヒント扱い、ファイル全体を正規化して照合）。
- **ACT-R 忘却モデル**: アクティベーション（時間単位は日、減衰 d=0.5）に基づき、長期間触れられていない事実を dormant 候補として提示する。
- **承認ゲート**: ファイル変更は必ずユーザーの明示承認（Phase 3）の後でのみ行う。
- **TOCTOU 対策と読み戻し検証**: 適用前に SHA-256 で対象ファイルの不変を確認し、適用後は読み戻して 100% 一致を検証する。ランタイムに保護された `MEMORY.md` 向けには、外部編集と組み合わせる二段階モード（`--stage` / `--verify-external`）も備える。
- **派生層のゾンビ追跡**: 再生成される派生ファイル側の古い記述は、訂正ログ＋期限付きの pending check で追跡し、再生成後に検証できるまで「解決」と報告しない。

## 動作環境

- Muse ワークスペース（`MEMORY.md`、`~/memory/YYYY-MM-DD.md` の Memory Stream、`~/dreams/` の派生層を持つ構成）
- Python 3（標準ライブラリのみ。外部依存なし）

## 使い方

スキルは6フェーズで動作する。スクリプトはすべて `scripts/` にあり、JSON を返す。

```sh
# Phase 1: 検診時期の確認とスキャン
python3 scripts/check_due.py          # 手術が due か (既定間隔14日)
python3 scripts/scan.py               # 矛盾・未登録・dormant 候補などの診断
python3 scripts/scan.py --verify-derived   # 派生層チェックの検証

# Phase 2: 新規 claim の出典検証 / 過去の参照
python3 scripts/scan.py --validate-claims <candidates.json>
python3 scripts/scan.py --lookup "<keyword>"

# Phase 4: 承認済みパッチの適用 (ハッシュ不一致時は変更ゼロで停止)
python3 scripts/apply_patch.py --expected-hashes <hashes.json> --patch-manifest <manifest.json> --dry-run
python3 scripts/apply_patch.py --expected-hashes <hashes.json> --patch-manifest <manifest.json>

# MEMORY.md がランタイム保護されている環境では二段階モード
python3 scripts/apply_patch.py --expected-hashes <hashes.json> --patch-manifest <manifest.json> --stage
# (ステージされた内容をファイル編集ツールで適用した後)
python3 scripts/apply_patch.py --verify-external --stage-dir <stage_dir>
```

各フェーズの詳細、レイヤー方針、解決ルール、忘却方針、抽出ルールは `SKILL.md` と `references/` を参照。

## ランタイム領域

初回実行時に `~/workspace/muse-surgeon/` が自動作成される（`state.json`）。台帳 `claims.jsonl` は空の状態から開始でき、最初の手術（承認ゲート付き）でブートストラップされる。まっさらな環境でも `check_due.py` / `scan.py` はエラーなく動作する（検証済み）。

## ベンチマーク

`tests/` に凍結コーパスによる品質ゲートがある（いずれか1つでも落ちたら「動作している」と報告しない）。

- `tests/eval_bench.py`: 検出（Tier A 決定論 / Tier B ヒューリスティクス）— Recall / Precision とも 1.0、正常コントロールの誤検出率 0.0
- `tests/eval_extract.py`: claim 抽出の quote 検証 — Recall / Precision 1.0、捏造 quote は不合格になる
- `tests/eval_qa.py`: 手術後の検索 QA — 5能力すべて 1.0
- `tests/test_regressions.py`: スキャン調整と二段階適用モードの回帰テスト

加えて `tests/memory_eval/` に **MuseMemoryEval**（通常の平坦メモリ方式との比較ベンチマーク、凍結した60日間の擬似ワークスペースで検証）を収録する。MuseMemoryEval の質問設計（5能力への配分）は LongMemEval を参考にした（謝辞参照）。LLM 回答者による最終比較（難問50問・公平化版）では、claim 台帳方式が正答率 0.86（平坦方式 0.74、生ノート検索併用 0.72）、質問あたり読込トークン 101.0（同 116.9 / 160.4）、表面保持トークン 161（同 544）だった。ただし正答率差は McNemar 検定で有意水準 5% には届いていない（p = 0.109 / 0.092）ため、「この条件では優位が一貫して観測された」が正確な表現であり、詳細はベンチマーク側の RESULTS を参照。

![MuseMemoryEval — Tier 3 adversarial v2: Baseline (with Stream fallback) vs Surgeon](tests/memory_eval/chart_tier3_v2.png)

## 限界（毎回報告すること）

- アクティベーションは「観測可能な言及」に基づく代理指標であり、通常会話での想起は観測できない。
- 再抽出ガード（`[RECALLED_FROM_HISTORY: DO_NOT_REEXTRACT]`）が縛るのは本スキルのセッションのみで、ランタイムの背景ジョブには効かない。
- Tier B 検出は LLM 精査のヒューリスティクス代理であり、実 LLM の測定ではない。

## アンインストール（抜糸）

スキルやランタイム領域を削除する前に、台帳の Markdown エクスポートが必須。

```sh
python3 scripts/scan.py --export-markdown ~/workspace/muse-surgeon-export-YYYYMMDD.md
```

エクスポートされた claim 数が `claims.jsonl` と一致することを確認してから削除する。

## 謝辞・参考

- **LongMemEval**: Wu et al., "LongMemEval: Benchmarking Chat Assistants on Long-Term Interactive Memory" (arXiv:2410.10813, 2024). MuseMemoryEval の質問設計と能力配分はこのベンチマークを参考にした。

## ライセンス

MIT License。全文は `LICENSE` を参照。
