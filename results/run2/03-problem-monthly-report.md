## 結論
売上ファイル(Excel)を「対象月」で絞り、DB の顧客情報と結合してセグメント別の売上合計を出し、共有フォルダの Excel に上書き出力するワークフローです。Filter の条件式が空で、DB のパスワードも直書きされているため、重大な問題があります。

## 気になる点
- 【高】ツールID 2(顧客(DB)): 接続文字列にパスワードが直書きされている。ユーザー名とサーバー名も直書き。ワークフローを共有すると漏えいするので、Alteryx のデータ接続(保存した認証情報)に置き換える。
- 【高】ツールID 3(対象月だけ): 名前は「対象月だけ」なのに、Custom モードの条件式が空。設定上、対象月で絞れていない。条件式を入れる。空の式で全件通るか全件落ちるかは、設定からは断定できない。
- 【中】ツールID 6(月次レポート出力): `\\fs-demo01\share\report\monthly.xlsx` に Overwrite で出力する。実行のたびに過去月のレポートが消える。月ごとにファイル名を変えるか、別名で保存する。
- 【中】ツールID 1(売上ファイル): `C:\Users\demo_user\Desktop\monthly\sales_latest.xlsx` と、個人のデスクトップ配下を直接指定している。他の人の環境では動かない。共有フォルダか、ワークフロー相対パスにする。
- 【中】ツールID 6: 出力先が UNC パスの直書き。環境が変わると動かない。パラメーター(アプリ化)などで差し替えられるようにする。
- 【低】ツールID 7(消費税(使われていない)): どこにも接続されていない。`Tax = [Amount] * 0.1` を計算するが、結果は使われていない。不要なら削除し、必要なら Summarize の前につなぐ。

## 処理の流れ
1. ツールID 1(DbFileInput「売上ファイル」):Excel の `Sheet1` を読む。パスは絶対パスの直書き。
2. ツールID 3(Filter「対象月だけ」):Custom モードだが条件式は空。True 側だけがツールID 4 の Left につながり、False 側は未接続。
3. ツールID 2(DbFileInput「顧客(DB)」):SQL Server に接続し、`select CustomerID, Segment from dbo.Customer` で顧客情報を取る。ツールID 4 の Right につながる。
4. ツールID 4(Join「顧客と結合」):`CustomerID` 同士で結合する。Join 出力だけがツールID 5 につながり、Left 出力と Right 出力は未接続。
5. ツールID 5(Summarize):`Segment` でグループ化し、`Amount` を合計して `Total` にする。
6. ツールID 6(DbFileOutput「月次レポート出力」):共有フォルダの `monthly.xlsx` の `Report` シートに、上書きで出力する。
7. ツールID 7(Formula「消費税(使われていない)」):`Tax = [Amount] * 0.1`(Double)。どこにも接続されていない。

## 流れの図
```mermaid
flowchart LR
  n1["1: 売上ファイル"]
  n2["2: 顧客(DB)"]
  n3["3: 対象月だけ"]
  n4["4: 顧客と結合"]
  n5["5: Summarize"]
  n6["6: 月次レポート出力"]
  subgraph orphan["未接続"]
    n7["7: 消費税(使われていない)"]
  end
  n1 --> n3
  n3 -->|True| n4
  n2 --> n4
  n4 -->|Join| n5
  n5 --> n6
  style orphan stroke-dasharray: 5 5,stroke:#d33
  style n7 fill:#fdd,stroke:#d33
```

## 読み取れなかったこと
- Filter(ツールID 3)の False 側は未接続なので、条件に合わないレコードは捨てられる。条件式が空のため、実際にどのレコードが捨てられるかは設定から分からない。
- Join(ツールID 4)の Left 出力と Right 出力は未接続で、結合できなかったレコードは使われない。結合前の型の揃え方など、左右の前処理は設定に出ていない。
- 売上データに `Amount` や `CustomerID` の列があるかは、Excel を開かないと確認できない。
- ツールID 6 の `Report` シートが既存かどうか、上書きの範囲(ファイル全体かシートだけか)は、設定に出ていない。
