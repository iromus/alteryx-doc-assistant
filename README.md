# Alteryx 仕様書アシスタント

Alteryx のワークフロー(`.yxmd`)を渡すと、**処理の流れの仕様書、流れの図(Mermaid)、気になる点**を日本語で返す、Claude Code のスキルです。

> サンプルのワークフロー(データ・パス・サーバー名)はすべて架空です。

---

## 解きたい課題

引き継ぎ資料のないワークフローを前にすると、ツールを一つずつ開いて、何をしているかを読み解くことになります。
触る前に知りたいのは、**何をするワークフローか、どこに気をつけるか**です。

## できること

```
.yxmd ──▶ scripts/parse_yxmd.py(XML を読み、ツール・設定・接続・気になる点の候補を JSON に)
      ──▶ /alteryx-doc(Claude が JSON を読んで、仕様書・Mermaid 図・気になる点にまとめる)
```

| 出力 | 中身 |
|---|---|
| 結論・気になる点(冒頭) | 何をするワークフローか、重大な問題の有無。重大度【高/中/低】つき |
| 処理の流れ | ツールごとに、何をしているか(設定の要点つき) |
| 流れの図 | Mermaid。Filter の True/False、Join の3出力を区別。孤立したツールは点線 |
| 読み取れなかったこと | マクロの中身、未対応ツール、設定から断定できないこと |

見つける「気になる点」の例:未接続のツール、パス・サーバー名・接続文字列の直書き、パスワードの直書き(**値は出力しない**)、出力先の上書き、フィルター条件の空欄、結合キーの空欄、左右で前処理が違う結合。

---

## 動いている様子

問題を入れた架空のワークフロー([03-problem-monthly-report.yxmd](samples/03-problem-monthly-report.yxmd))に対する出力です。全文:[results/run3/03-problem-monthly-report.md](results/run3/03-problem-monthly-report.md)

> **気になる点**
> - 【高】ツールID 2(顧客(DB)): 接続文字列にパスワードが直書きされている(値は出さない)。…
> - 【高】ツールID 3(対象月だけ): 名前は「対象月だけ」だが、Custom モードの条件式が空。…
> - 【高】ツールID 7(消費税): 入力にも出力にもつながっていない。…
> - 【中】ツールID 6(月次レポート出力): 共有フォルダ上の `monthly.xlsx` を Overwrite で上書きする。…

問題のないワークフロー(01)には「重大な問題は見つからなかった」と返します。マクロの中身や、読み取りに未対応のツールは、断定せず「確認が必要」と返します。

---

## 使い方

前提:[Claude Code](https://claude.com/claude-code) と Python 3 が使えること。API キーは要りません。

```powershell
git clone https://github.com/iromus/alteryx-doc-assistant.git
cd alteryx-doc-assistant
claude
```

Claude Code の中で:

```
/alteryx-doc samples/03-problem-monthly-report.yxmd
```

読み取りスクリプトは単体でも使えます(標準ライブラリのみ。ワークフローは変更しません)。

```powershell
python -I scripts/parse_yxmd.py samples/01-sales-summary.yxmd
```

---

## 設計で大事にしたこと

1. **読み取りはスクリプト、文章化は AI。** スクリプトが XML からツール・設定・接続を JSON にし、AI はそれをもとに仕様書を書きます。
2. **事実と推測を分ける。** 「気になる点」は、設定に根拠があるものだけです。データの中身やマクロの中身は「推測」「確認が必要」とします。
3. **秘密の値は出力しない。** 直書きされたパスワードは、場所(ツールID)だけを伝えます。
4. **正解を用意して評価する。** 各サンプルに `*.expected.md`(期待する仕様書の要点)を付け、出力と比べています。

## 評価

| サンプル | 結果 |
|---|---|
| 01 売上集計(問題なし) | 合格:「重大な問題は見つからなかった」 |
| 02 データ突き合わせ | 合格:左右で前処理が違う結合を指摘 |
| 03 問題入り月次レポート | 合格:未接続、パスワード直書き、絶対パス、UNC への上書き出力、空のフィルターをすべて指摘 |
| 04 マクロ・未対応ツール | 合格:マクロと未対応ツールの中身を断定しない |

表は3回目の結果です。評価は4回行いました。1回目に、設定に根拠のない項目を「気になる点」に書く誤りがあり、スキルに規則を足して直しました。4回目は、エラー文の文字化けの修正の確認です。
各回の内容は [results/EVALUATION.md](results/EVALUATION.md)。全サンプルの一括実行:`.\run-samples.ps1`

---

## 構成

```
.claude/skills/alteryx-doc/SKILL.md   仕様書づくりの手順
scripts/parse_yxmd.py                 .yxmd の読み取り
samples/                              架空のワークフロー4本(*.expected.md は評価用の正解)
results/                              各回の出力と評価
run-samples.ps1                       全サンプルの一括実行
```

## 対象範囲

- 対象は `.yxmd` です。`.yxmc`(マクロ)と `.yxzp`(パッケージ)は対象外で、呼び出されているマクロの中身は読みません。
- 設定の要点を読めるツールは、Input Data、Output Data、Text Input、Select、Filter、Formula、Summarize、Join、Sort、Unique、Union、Sample です。ほかのツールは、名前とつながりを示して「読み取れなかった」とします。
- 評価は、架空のワークフロー4本で各回1回ずつ行いました。Alteryx Designer で作った実ファイルでは試していません。

## ライセンス

MIT
