# resolution-rules — 鮮度・競合・無効化・再抽出防止

本パッケージの正本ルール。

## 状態遷移 vs 論理矛盾

- 同一 subject / predicate に対して後続のタイムスタンプで数値変更や
  ステータス変更 (open → completed 等) がある場合は矛盾ではなく状態遷移。
  古い Claim は `valid_to` を閉じて `invalidated` とし、`superseded_by` に
  新しい Claim の ID を記録する。物理削除はしない。
- 時系列だけでは優劣がつけられない矛盾、仮定の雑談と確定事項の衝突、
  レイヤー1との食い違いは、勝手に決定せず Phase 3 でユーザーへ質問する
  (Abstention)。

## 完了語リスト（決定論的検出の範囲）

英語: completed, resolved, superseded, cancelled, done, finished
日本語: 完了, 済み, 終了, 却下, 中止, 解消

このリスト外の表現は決定論的検出の対象外であり、Phase 2 の LLM 精査が担当する。
その旨をレポートに明記する。

## エンティティ解決

- subject の旧名・別表記・英日混在は `subject_aliases` に集約し、正の subject は
  最新の正式名とする。
- 同一視が自明でない場合は自動同一視せず Phase 3 の要確認に回す。

## 重複

- 完全一致の重複は Tier A（スクリプト）で検出する。
- 言い換え重複は Tier B（LLM 精査）でのみ判定し、根拠（共通する subject /
  predicate と意味的同一性）を Phase 3 で提示する。

## 再抽出防止 (Provenance Guard)

- `--lookup` 出力と dormant 再想起出力には
  `[RECALLED_FROM_HISTORY: DO_NOT_REEXTRACT]` を付ける。
- マーカー付きテキストを新規事実として Stream / MEMORY.md に書き戻さない。
  想起は `access_log.jsonl` への記録のみ。
- 有効範囲は本スキルのセッション内に限る。背景保守ジョブはこのルールを
  読まないため、システム全体の防止は保証できない。この限界を Phase 3 で明記する。

## dormant 再活性化

再活性化の前に、その間の Stream を Timeline Walk して無効化・状態遷移が
起きていないか確認する。無効化が確認された Claim は `invalidated` とする。
