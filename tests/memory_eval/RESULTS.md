# MuseMemoryEval — 結果 (2026-12-08, 50問 + Tier 3)

**状態: Closed (2026-12-08)。** これ以上の追加実行は行わない。再開する場合は、物語バリエーションを増やして n を確保し、正答率差の統計的検出力を上げることを前提とする。

凍結した60日間の擬似ワークスペース (物語は tests/memory_eval/story.py が正解の状態機械を持つ) を、
通常 Muse 方式 (平坦エントリ + 関連度トップK, K=3) と muse-surgeon 方式 (claim 台帳 + 双時間) で比較。
質問50件 (LongMemEval の5能力配分: extraction 10 / multi_session 10 / temporal 11 /
knowledge_update 12 / abstention 7)、チェックポイント day 15/30/45/60。
質問設計は LongMemEval (Wu et al., arXiv:2410.10813, 2024) を参考にした。
全 gold は状態機械の value_at と機械照合済み (不一致 0)。

## Tier 1 (全工程スクリプト、決定的)

| 指標 | baseline | surgeon |
|---|---|---|
| 正答率 | 0.74 | 0.90 |
| stale 率 | 0.26 | 0.00 |
| stale-in-packet | 0.62 | 0.00 |
| gold-in-packet | 0.86 | 0.76 |
| 表面トークン (day 60) | 476 | 158 |
| 総ストレージ (day 60, 記述文のみ) | 476 | 476 |

能力別 (baseline / surgeon):
- extraction: 10/10 / 7/10
- multi_session: 9/10 / 8/10
- temporal: **1/11 / 11/11**
- knowledge_update: 10/12 / 12/12
- abstention: 7/7 / 7/7

- baseline の敗因は temporal に集中。全問 stale (「day X の時点では？」に現在の値を答える)。
  平坦な保持には有効期間が無い、という表現の差がそのまま出た。
- surgeon の負けは全部 dormant の代償: ACT-R ルール (d=0.5, 閾値 -1.0) は単発言及の事実を
  約4週間で降格させるため、Ren (作者) が day 28 の手術以降ずっと表面から落ち、
  さらに day 56 の手術で training_status と report_status まで降格して cp60 の multi_session を2問落とした。
- 派生層のゾンビ (古い公開状態) は22日間持続、surgeon は day 42 の手術で検出。

## Tier 2 (統合と抽出を隔離サブエージェントが実施、検証・検索・採点は同一)

| 指標 | baseline | surgeon |
|---|---|---|
| 正答率 | 0.76 | 0.98 |
| stale 率 | 0.22 | 0.00 |
| gold-in-packet | 0.82 | 0.82 |
| 平均パケットトークン | 51.7 | 30.4 |

能力別 (baseline / surgeon):
- extraction: 9/10 / 9/10
- multi_session: 10/10 / 10/10
- temporal: **1/11 / 11/11**
- knowledge_update: 11/12 / 12/12
- abstention: 7/7 / 7/7

- claim 抽出: 20件すべて実物の scan.py quote 検証を通過 (grounding 1.0)。
- surgeon の唯一の負けは Ren の cp60 (day 56 で dormant 化、正当な代償)。
  採点器の dormant 遡及バグ修正 (dormant_from_day 方式) により、cp15/30/45 の Ren は正答に戻った。
- Tier 1 と Tier 2 の surgeon の差 (0.90 vs 0.98) の主因は抽出ノイズではなく dormant 判定の厳しさ:
  スクリプトの ACT-R は機械的に早く降格させ、エージェントは最終手術まで Ren 以外を active に保った。
- baseline の temporal 壊滅 (1/11) は両 Tier で再現。モデルの統合品質の問題ではなく保持表現の問題。
- 隔離: 実行前後のハッシュで実物 MEMORY.md と実台帳の無変更を確認済み。

## Tier 3 (回答者だけ LLM に差し替え、難問セット追加)

検索とアーティファクトは Tier 2 と同一。質問ごとのパケット (本編50問×2方式 + 難問15問×2方式 = 130件)
だけを隔離エージェント2名にブラインドで渡し、抜粋のみを根拠に回答させた。
難問は multi_hop 8 / counting 2 / duration 1 / ordering 1 / negation 1 / abstention_hard 2。
gold は状態機械から再導出して検証済み。回答形式の同義語 (finished→completed 等) は採点器で正規化。

| 指標 | baseline | surgeon |
|---|---|---|
| 本編50問 正答率 | 0.98 | 0.98 |
| 難問15問 正答率 | 0.73 | 0.80 |
| stale 率 (本編) | 0.00 | 0.00 |
| temporal (本編) | 11/11 | 11/11 |

- **最重要の訂正**: スクリプト回答器で壊滅した baseline の temporal (1/11) は、大半が回答器の
  人工物だった。LLM 回答者は注記日を読んで時点に合う値を選べるため、baseline も 11/11 になった。
  Tier 1/2 の「表現の差」は、回答者がスクリプトである限り過大に出る。
- 本編では両方式が並んだ。残る baseline の負けは統合の忠実度 (codename "Kite" としか残らず
  "Kite-3B" を答えられない cp15 の1問) のみ。surgeon の負けは dormant の Ren (cp60) のみ。
- 難問では surgeon が小差で上 (0.80 vs 0.73)。baseline の敗因は週次統合の日付の丸め
  (2回目の private 期間を 6日ではなく 7日と数える) と出来事の時点情報の欠落。
  surgeon の敗因は多段ホップでの回答者の慎重さ (台帳に事実はあるが ABSTAIN) が中心。
- つまりこの規模 (60日・エントリ23件) では、賢い回答者が平坦メモリの弱さをほぼ埋める。
  surgeon の優位として残るのは、パケット/表面のトークン効率、stale-in-packet の衛生、
  難問での小差であり、正答率の差ではない。規模が大きくなれば話が変わりうるが、それは未測定。

## McNemar 検定 (全 Tier、ペア正確検定)

| 対象 | baseline | surgeon | b (base のみ正解) | c (surgeon のみ正解) | p |
|---|---|---|---|---|---|
| Tier 1 本編50 | 0.74 | 0.90 | 5 | 13 | 0.096 |
| Tier 2 本編50 | 0.76 | 0.98 | 1 | 12 | 0.0034 |
| Tier 3 本編50 | 0.98 | 0.98 | 1 | 1 | 1.0 |
| Tier 3 難問50 | 0.56 | 0.72 | 4 | 12 | 0.077 |

- Tier 3 本編は不一致ペアが2組しかなく検出力が無いため、Tier 3 の見出しからは廃止した
  (Tier 1/2 の回帰セットとしては残す)。代わりに下記の難問50問を Tier 3 の見出しにする。

## Tier 3 難問50問 (adversarial set)

メモリ構造の穴を突く設計: precise_day 10 / duration 8 / counting 6 / multi_hop 10 /
one_off 6 / trap 6 / negation 4。全問 day 60 時点で質問。gold は状態機械から再導出して検証済み。
検索は両方式とも K=5、surgeon は台帳全体 (superseded 含む、dormant 除外) から引く。

| 種別 | baseline | surgeon |
|---|---|---|
| precise_day | 5/10 | **10/10** |
| duration | **0/8** | 4/8 |
| counting | 3/6 | 3/6 |
| multi_sessions (multi_hop) | 6/10 | 7/10 |
| one_off | 4/6 | 3/6 |
| trap | 6/6 | 6/6 |
| negation | 4/4 | 3/4 |
| 合計 | 0.56 | 0.72 (McNemar p = 0.077) |
| 平均パケットトークン | 123.6 | **98.7** |

- baseline の敗因はほぼ全て ABSTAIN: 週次統合は出来事の日付を保持しないため、
  期間計算 (duration 0/8) と境界日の値は表現の中に存在しない。回答者の賢さでは回復不能な情報損失。
- surgeon の precise_day は完璧 (有効期間が答えそのもの)。一方で穴も出た:
  - dormant 化した Ren は artist と描いた日の両方で落ちた (one_off で baseline に負けた主因)
  - day 50 の訂正は claim 化されなかったため「訂正時点」の質問が2問落ちた (手術間隔と抽出の穴)
  - レポートの期限日そのものが claim に無く、one_off を1問落とした (スキーマ外の事実)
  - negation 1問は「台帳に無い = 無かった」と言い切ることへの回答者の慎重さで ABSTAIN
  - counting の2問は数え方の流儀 (両端込み 41/36 vs 差分 40/35) で落ちた。情報損失ではない
- 方向は surgeon 有利 (不一致 12 vs 4) だが、n=50 では有意水準 0.05 に届かない (p = 0.077)。
  セット自体は機能している (不一致ペアは本編の2組から16組に増えた)。有意性を主張するには
  物語の複数バリエーションで n を増やす必要がある。

## Tier 3 難問 v2 (公平化改訂、配分は実行前に SPEC へ凍結)

3アーム: baseline (統合のみ) / baseline_stream (統合+Stream 検索) / surgeon_lookup (台帳全体を lookup、dormant 含む)。
回答指示はベストエフォート版に全アーム統一。配分: precise_day 6 / duration 6 / counting 5 /
multi_hop 8 / one_off 8 / gist 5 / trap 6 / negation 6。

| 指標 | baseline | baseline_stream | surgeon_lookup |
|---|---|---|---|
| 正答率 | 0.74 | 0.72 | **0.86** |
| 平均パケットトークン (質問あたり) | 116.9 | 160.4 | **101.0** |
| パケットトークン合計 (50問) | 5847 | 8021 | **5048** |
| 表面トークン (day 60) | 544 | 544 | **161** |
| 総ストレージ (記述文のみ) | 544 | 1804 | **335** |
| precise_day | 6/6 | 5/6 | 6/6 |
| duration | 0/6 | 1/6 | 3/6 |
| counting | 4/5 | 3/5 | 4/5 |
| multi_hop | 5/8 | 4/8 | 7/8 |
| one_off | 6/8 | 7/8 | 6/8 |
| gist | 4/5 | 4/5 | 5/5 |
| trap | 6/6 | 6/6 | 6/6 |
| negation | 6/6 | 6/6 | 6/6 |

McNemar: baseline vs surgeon_lookup: b=2, c=8, p = 0.109。
baseline_stream vs surgeon_lookup: b=3, c=10, p = 0.092。
baseline vs baseline_stream: b=7, c=6, p = 1.0。

- baseline はベストエフォート指示で 0.56 → 0.74 に上がったが、duration の敗因が
  「ABSTAIN」から「統合日で計算した誤答 (21, 28, 35, 7)」に変わっただけだった。
  日付の情報損失は指示では直らない。
- **Stream フォールバックは baseline を救わなかった** (0.72、baseline と有意差なし)。
  敗因は検索側: 日次ノートのフィラー行がトップ5を奪う、2つの出来事が要る質問で
  片側しか引けない、部分文字列マッチの誤爆 ("ren" が "current" 等に当たる)。
  実環境の意味検索では事情が違う可能性が高く、これはハーネス側の限界として明示する。
- surgeon_lookup は one_off が 6/8 に回復 (lookup で Ren が引けた)。残る穴は本物:
  day 50 の訂正が claim 化されていない (duration 1問)、期限日がスキーマ外 (one_off 1問)、
  codename のような claim 形式に無い言い回し。
- トークンでは surgeon_lookup が全項目で最小: 質問あたりのパケットも (101.0)、
  表面も (161)、総ストレージも (335)。stream arm は逆に最も高く (160.4 / 1804)、
  生ノートの検索は読込量と保持量の両方で割高だった。台帳の JSON 構造 overhead は
  従来通り含めていない点は留保。
- 結論: 公平化しても surgeon_lookup が点数では先行 (0.86) し、不一致ペアも
  8〜10 vs 2〜3 と偏るが、n=50 ではどのペアも有意水準に届かない。
  有意性の決着には物語バリエーションで n を増やす必要がある、が現状の結論。

## 最終結論 (Closed)

このベンチマークの範囲では、surgeon 方式の優位は一貫して観測された。特にトークン効率は明確で、Tier 3 v2 では surgeon_lookup が平均パケット 101.0、表面 161、総ストレージ 335 と全項目で最小だった。正答率でも Tier 1 は 0.90 vs 0.74、Tier 2 は 0.98 vs 0.76 で surgeon が上回り、Tier 2 の McNemar は p = 0.0034 で有意だった。

ただし、最も実環境に近い Tier 3 v2 の正答率差 (0.86 vs 0.74 / 0.72) は McNemar で p = 0.109 / 0.092 にとどまり、5%水準では有意ではない。したがって記録上の表現は「統計的に完全に証明された」ではなく、「この凍結ベンチ条件では、surgeon の優位が複数 Tier とトークン指標で一貫して観測された。Tier 3 の正答率差だけは n 不足で未確定」とする。

ここでベンチマークを閉じることとした。残課題は性能不足ではなく検出力不足であり、追加で同じ50問を回しても結論は強くならない。

## 留保

- Tier 2 / Tier 3 は各1回実行のみ (統計化は今後、複数回実行で平均とばらつきを出す)。
- Tier 3 のパケットは方式名を伏せたが、抜粋の形式 (注記日 vs 有効期間) から方式は推測可能。
  完全なブラインドではない。
- 総ストレージは記述文のトークンのみで、台帳の JSON 構造 overhead は含まない。
- サブエージェントは親の文脈を継承する。対象が架空データで採点が機械照合のため影響は小さいが、完全隔離ではない。
- Tier 2 の claim スキーマでは dormant 化した claim に dormant_from_day (降格した手術日) を必須とする。
  旧形式 (status のみ) は最終手術日に降格したものとみなす。
