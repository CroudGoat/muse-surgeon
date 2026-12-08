# ADAPTATION — 環境メモ (テンプレート)

このファイルはテンプレート。自分の環境に導入したら `ADAPTATION.md` という名前で
コピーして環境固有の事情を記入し、記入済みのものは公開パッケージに含めないこと。
スキル本体のルールは `SKILL.md` と `references/` が正本であり、このファイルは
環境ごとの運用メモ専用。

- ランタイム領域: `~/workspace/muse-surgeon/`（state.json, claims.jsonl, access_log.jsonl, backups/）
- 初回状態: 台帳ブートストラップは Phase 2/3 の承認付き作業であり、導入直後は
  claims.jsonl が未作成でも正常。scan は claims_loaded=0、MEMORY.md の未登録行を
  unregistered_active として報告するのが正常な初回挙動。
- 環境固有の事情: (ここに自分の環境の事情を書く。例: MEMORY.md がランタイム保護
  されているか、手術間隔の変更、派生層の再生成サイクルなど)
- ベンチの限界: Tier B は LLM 精査のヒューリスティクス代理、抽出ベンチの候補生成は
  箇条書きパースによる模擬。どちらも各 eval スクリプトの出力 note に明記される。
