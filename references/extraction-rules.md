# extraction-rules — Claim 抽出手順の詳細

本パッケージの正本ルール。抽出は本スキルで最も誤りやすい工程である。

## 手順

1. **候補生成 (LLM)**: 対象 Markdown を読み、真偽判定可能な言明ごとに候補
   Claim (subject, subject_aliases, predicate, statement, claim_type, quote,
   source_refs, confidence) を JSON で提案する。1段落に複数言明が混在する
   場合は分割する。分割できない場合は候補にせず `extraction_deferred` とする。
2. **決定論的検証 (スクリプト)**: `scan.py --validate-claims <candidates.json>`
   - 行番号はヒント。行の実在は合否条件にしない。
   - quote はファイル全体を対象に、正規化後に含まれれば合格とする。
     正規化の範囲: 行頭の Markdown 構造記号 (`#`, `-`, `*`, `+`, `>`,
     チェックボックス) とインライン記号 (`` ` ``, `**`, `__`) の除去、
     リンクは表示テキストのみ残す、改行を含む連続空白を単一スペースへ畳む。
     数字・句読点・括弧・かな漢字など意味を担う文字は正規化しない。
   - 一致したら実際の行を `resolved_source_ref` として記録し、台帳登録時に
     source_refs を解決済みの行へ更新する。ヒントとのズレは警告止まり。
   - 複数一致があり別文脈のどれか一意に決められない場合、および正規化後の
     quote が20文字未満でヒント行の前後50行以内に一致が無い場合は
     `extraction_deferred` として Phase 3 の確認に回す。
   - valid_from / recorded_at が、解決された一致位置の節の日付と矛盾しないこと。
   - quote grounding rate は 100% 必須。通過しない Claim は登録しない。
3. **エンティティ解決**: 旧名・別表記は aliases へ。正は最新の正式名。
   自明でない同一視は Phase 3 の要確認へ。
4. **人手確認**: 新規登録・同一視・supersede の確定は Phase 3 の承認を得た
   ものだけを台帳へ登録する。access_timestamps の追記など可逆な機械的更新
   のみ承認不要。

## confidence の目安 (0.0–1.0)

- 0.9 以上: ユーザーの明言または実測の裏付けあり
- 0.6–0.9: 単一の間接証拠
- 0.6 未満: 仮説・雑談由来。Phase 3 で必ず要確認に回す。

## claim_type ごとの保持先

- fact / preference / event: 通常の Claim として活性化ルールの対象。
- prohibition: dormant 対象外。レイヤー1昇格を提案。
- procedure: 事実と混ぜて dormant 化しない。繰り返し成功した手順は対象
  skill / AGENTS.md への移送を提案し、移送までは pinned とする。
