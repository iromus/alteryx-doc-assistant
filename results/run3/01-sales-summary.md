## 結論
売上明細CSVから返品(金額が0以下)を除き、地域別・月別の売上合計と注文件数を集計して、CSVに出力するワークフローです。重大な問題は見つかりませんでした。

## 気になる点
- 重大な問題は見つからなかった

## 処理の流れ
1. ツールID 1(DbFileInput「売上明細(CSV)」):`data\sales_2026.csv` を読み込む。相対パス、1行目は見出し。
2. ツールID 2(Select):OrderID、OrderDate、Region、Product を残す。Amount は `SalesAmount` に名前を変える。Memo は除く。
3. ツールID 3(Filter「返品を除く」):`[SalesAmount] > 0` を満たす行が True、満たさない行が False。
4. ツールID 4(Formula「年月を作る」):True 側を受け取り、`YearMonth` を `DateTimeFormat([OrderDate], "%Y-%m")` で作る。
5. ツールID 5(Summarize):Region と YearMonth でグループ化する。SalesAmount の合計を `TotalSales`、OrderID の件数を `OrderCount` として出す。
6. ツールID 6(Sort):YearMonth の昇順、次に Region の昇順で並べる。
7. ツールID 7(DbFileOutput「地域別・月別売上」):`output\sales_by_region_month.csv` に書き出す。相対パス。
8. ツールID 8(BrowseV2「除外した行の確認」):Filter の False 側(除外された行)を確認用に表示する。

## 流れの図
```mermaid
flowchart LR
  n1["1: 売上明細(CSV)"] --> n2["2: Select"]
  n2 --> n3["3: 返品を除く"]
  n3 -->|True| n4["4: 年月を作る"]
  n3 -->|False| n8["8: 除外した行の確認"]
  n4 --> n5["5: Summarize"]
  n5 --> n6["6: Sort"]
  n6 --> n7["7: 地域別・月別売上"]
```

## 読み取れなかったこと
- 出力CSVを毎回上書きするかどうかは、設定に書かれていません。実行前に既存の `output\sales_by_region_month.csv` が残っていないか確認してください。
- 入力が `data\sales_2026.csv` で固定されています。別の年のデータに使うときは、ファイル名を直す必要があります。
- 金額が0のデータや、金額が空欄のデータがあるかどうかは、設定からは分かりません。Filter の条件 `> 0` では、0以下の行はすべて除外側に入ります。
