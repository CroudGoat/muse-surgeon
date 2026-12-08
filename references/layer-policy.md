# layer-policy — レイヤー権限とアンインストール規約

本パッケージの正本ルール（レイヤー定義とアンインストール規約）。

## レイヤー定義

- レイヤー1 (Protected / Audit-only): `SOUL.md`, `IDENTITY.md`, `AGENTS.md`,
  `PROACTIVE_PREFERENCES.md`, `USER.md`, `~/workspace/custom-skills/`
  自動編集・圧縮・忘却は行わない。矛盾検知アラートと昇格提案のみ。
  `HEARTBEAT.md` は空テンプレのため全レイヤー対象外。
- レイヤー2 (Append-only): `~/memory/YYYY-MM-DD.md`
  過去行の書き換え・削除・移動は禁止。末尾への自然な文章の追記のみ。
- レイヤー3 (Read / Write / Demote): `MEMORY.md`
  自然な Markdown を保つ。独自 ID・機械用タグは書かない。
- レイヤー4 (Audit-only): `~/dreams/` 派生出力, `~/memory/people/`,
  `~/memory/groups/`, `~/memory/bank/`, goals / tracking 関連ファイル
  直接編集しない。是正はレイヤー2への訂正ログ＋ `pending_derived_checks`
  （期限: 再生成3回 or 72時間）で追跡する。期限までに解消しない場合は
  ユーザーへ報告し、解消確認まで「是正済み」と報告しない。

`/side-chats/` はスコープ外。本スキルは境界漏れを検出できると主張しない。

## 裏バッチとの共存

毎時保守ジョブは `MEMORY.md` へ直接統合し、日次ノートへ Verified extraction を
追記する。これは前提として受け入れ、`scan.py` の `unregistered_active` /
`origin: runtime_direct` として台帳へ吸収する。単方向フローを強制しない。

## アンインストール（抜糸）必須手順

1. `scan.py --export-markdown <out>` で全 Claim (active / dormant / invalidated)
   を人間可読 Markdown へ書き出す。
2. 書き出し件数が `claims.jsonl` の行数と一致し、dormant の statement が
   欠損なく含まれることを読み戻して確認する。不一致なら削除を中止する。
3. 書き出しファイルをランタイム領域の外 (`~/workspace/muse-surgeon-export-YYYYMMDD.md`)
   に保存する。
4. その後にのみスキル本体とランタイム領域を削除できる。
   本手順を踏まない削除では dormant Claim の情報が失われる。
