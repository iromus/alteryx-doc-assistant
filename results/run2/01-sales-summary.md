## 結論
売上明細のCSVから返品を除き、地域×年月ごとの売上合計と注文数を集計して、CSVに出力するワークフローです。重大な問題は見つからなかった。

## 気になる点
- 重大な問題は見つからなかった

## 処理の流れ
1. ツールID 1(DbFileInput「売上明細(CSV)」):`data\sales_2026.csv` を読む。相対パス、1行目はヘッダー。
2. ツールID 2(Select):`Amount` を `SalesAmount` に改名し、`Memo` を外す。ほかの項目(OrderID、OrderDate、Region、Product)はそのまま。
3. ツールID 3(Filter「返品を除く」):条件は `[SalesAmount] > 0`。
   - True はID 4へ。
   - False はID 8へ。
4. ツールID 4(Formula「年月を作る」):`YearMonth` を `DateTimeFormat([OrderDate], "%Y-%m")` で作る。
5. ツールID 5(Summarize):Region と YearMonth でグループ化する。`SalesAmount` の合計を `TotalSales`、`OrderID` の件数を `OrderCount` にする。
6. ツールID 6(Sort):YearMonth の昇順、次に Region の昇順で並べる。
7. ツールID 7(DbFileOutput「地域別・月別売上」):`output\sales_by_region_month.csv` に出力する。相対パス。
8. ツールID 8(BrowseV2「除外した行の確認」):Filter の False(`SalesAmount` が 0 以下の行)を確認用に表示する。出力はしない。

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
- 出力CSVの上書き設定は、設定に書かれていない。再実行すると `output\sales_by_region_month.csv` が置き換わるかどうかは、出力ツールの設定画面で確認が必要。
- 入力・出力は相対パスで、基準になるフォルダはワークフローの保存場所。別の場所で開くと `data\` と `output\` の位置がずれる場合がある(推測)。
