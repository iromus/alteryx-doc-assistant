## 結論
顧客マスタと注文データを顧客IDで突き合わせ、「突き合わせできた注文」「顧客マスタにない注文」「注文のない顧客」の3つに振り分けます。突き合わせの左右で前処理が違うため、結果が崩れる可能性があります(重大度は中)。

## 気になる点
- 【中】ツールID 3 → 5(顧客IDの重複を除く / 顧客IDで突き合わせ): 注文側(ID 4)は `Trim(UpperCase([CustomerID]))` で整えていますが、顧客マスタ側は重複除去(Unique)だけです。マスタのIDに小文字や前後の空白があると、一致せず「顧客マスタにない注文」に出ます。マスタ側にも同じ正規化の Formula を入れるとよいです。
- 【低】ツールID 7(顧客マスタにない注文): `output\orders_unmatched.xlsx` の `Unmatched` シートを毎回上書きします(OverwriteSheet)。過去の実行結果を残したいなら、出力名に日付を入れるなどします。

## 処理の流れ
1. ツールID 1(DbFileInput「顧客マスタ」): `data\customers.xlsx` のシート `Customers` を読み込みます(相対パス)。
2. ツールID 2(DbFileInput「注文データ」): `data\orders_2026Q3.csv` を読み込みます(見出し行あり、相対パス)。
3. ツールID 3(Unique「顧客IDの重複を除く」): ID 1 の出力を `CustomerID` で重複除去し、Join の Left に渡します。
4. ツールID 4(Formula「IDを正規化」): ID 2 の出力の `CustomerID` を `Trim(UpperCase([CustomerID]))` で置き換え、Join の Right に渡します。
5. ツールID 5(Join「顧客IDで突き合わせ」): Left の `CustomerID` と Right の `CustomerID` で結合します(レコード位置では結合しません)。出力は3つあります。
   - Join(両方にある)は ID 6 へ。
   - Right(注文側だけにある)は ID 7 へ。
   - Left(顧客側だけにある)は ID 8 へ。
6. ツールID 6(DbFileOutput「突き合わせできた注文」): `output\orders_with_customer.csv` に出力します。
7. ツールID 7(DbFileOutput「顧客マスタにない注文」): `output\orders_unmatched.xlsx` の `Unmatched` シートに出力します(シート上書き)。
8. ツールID 8(BrowseV2「注文のない顧客」): Left 出力を画面で確認するだけで、ファイルには出力しません。

## 流れの図
```mermaid
flowchart LR
  n1["1: 顧客マスタ"] --> n3["3: 顧客IDの重複を除く"]
  n2["2: 注文データ"] --> n4["4: IDを正規化"]
  n3 -->|Left| n5["5: 顧客IDで突き合わせ"]
  n4 -->|Right| n5
  n5 -->|Join| n6["6: 突き合わせできた注文"]
  n5 -->|Right| n7["7: 顧客マスタにない注文"]
  n5 -->|Left| n8["8: 注文のない顧客"]
```

## 読み取れなかったこと
- 顧客マスタの実際のID表記(大文字・小文字、空白の有無)は設定からは分かりません。上の【中】は、マスタ側が正規化されていないという設定の事実に基づく指摘で、実際にずれるかはデータを見ないと分かりません。
- ID 3 の Unique で、重複したときにどのレコードを残すかは、読み取った設定からは分かりません。
- ID 6 の CSV 出力の上書き挙動は、設定に書かれていません。
