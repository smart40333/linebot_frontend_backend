# FAQ retrieval smoke test

- active_rows: 44
- top1_pass: 10/10
- top3_pass: 10/10
- cases: 10

## 買進最低幾張？
- expected: `RFAQ-013`
- result: top1=PASS, top3=PASS
- top1: `RFAQ-013` score=0.5173｜交易/最低張數｜CBAS 買進或賣出有最低張數限制嗎？
- top2: `FAQ-PREMIUM-BELOW-100` score=0.3978｜CB價格/低於100與負值｜CB 價格低於 100 或計算結果為負時怎麼處理？
- top3: `FAQ-TRADE-METHODS-ORDER-FORMAT` score=0.3544｜交易/下單方式與格式｜CBAS 有哪些交易方式？文字下單要怎麼寫？

## 報價連結打不開怎麼辦
- expected: `FAQ-QUOTE-LINK-ISSUE`
- result: top1=PASS, top3=PASS
- top1: `FAQ-QUOTE-LINK-ISSUE` score=0.6507｜報價/連結問題｜CBAS 網站或報價連結打不開怎麼辦？
- top2: `RFAQ-044` score=0.4651｜報價/標的資料｜標的即時報價、轉換價、parity 或可拆日期要去哪裡查？
- top3: `FAQ-QUOTE-DISAPPEAR` score=0.4507｜報價/標的下架｜為什麼某檔 CBAS 或 CB 報價消失了？

## 沒收到成交明細怎麼辦？
- expected: `RFAQ-045`
- result: top1=PASS, top3=PASS
- top1: `RFAQ-045` score=0.6673｜通知/Email｜沒收到成交明細、部位表、報價或開戶完成通知怎麼辦？
- top2: `FAQ-TRADE-DETAILS-POSITION` score=0.6455｜交易/成交通知｜成交後何時收到明細？哪裡看庫存、部位和損益？
- top3: `RFAQ-043` score=0.5544｜訂單/推播通知｜沒有收到委成回或推播怎麼辦？

## 可以改價嗎？
- expected: `RFAQ-042`
- result: top1=PASS, top3=PASS
- top1: `RFAQ-042` score=0.4988｜訂單/刪改單｜CBAS 委託後可以刪單、改價或取消嗎？
- top2: `RFAQ-044` score=0.4327｜報價/標的資料｜標的即時報價、轉換價、parity 或可拆日期要去哪裡查？
- top3: `FAQ-QUOTE-LOOKUP` score=0.4293｜報價/查詢｜CBAS 報價要去哪裡查？

## CBAS 到期可以續約嗎？
- expected: `RFAQ-027`
- result: top1=PASS, top3=PASS
- top1: `RFAQ-027` score=0.6597｜展延/到期｜CBAS 到期可以展延嗎？會通知嗎？
- top2: `RFAQ-028` score=0.5483｜到期/價值歸零｜CBAS 到期沒有履約價值時會怎樣？
- top3: `FAQ-PHYSICAL-SETTLEMENT` score=0.5025｜實物履約/撥券｜CBAS 實物履約是什麼？要怎麼做？

## 轉換價去哪裡看？
- expected: `RFAQ-044`
- result: top1=PASS, top3=PASS
- top1: `RFAQ-044` score=0.4708｜報價/標的資料｜標的即時報價、轉換價、parity 或可拆日期要去哪裡查？
- top2: `KB-034` score=0.4216｜CB/轉換價值｜CB 轉換價值/平價如何粗估？
- top3: `FAQ-QUOTE-LOOKUP` score=0.4169｜報價/查詢｜CBAS 報價要去哪裡查？

## 權利金怎麼算？
- expected: `FAQ-PREMIUM-COST`
- result: top1=PASS, top3=PASS
- top1: `FAQ-PREMIUM-COST` score=0.5158｜權利金/買進成本｜CBAS 權利金怎麼算？
- top2: `FAQ-PREMIUM-SELLBACK` score=0.5123｜權利金/賣出試算｜賣出 CBAS 可以拿回多少錢？履約價格怎麼估？
- top3: `KB-023` score=0.5093｜權利金/折現率｜什麼是折現率？ 折現率是誰決定的？

## 65歲可以開戶嗎？
- expected: `RFAQ-038`
- result: top1=PASS, top3=PASS
- top1: `RFAQ-038` score=0.6359｜專業投資人/高齡｜超過 65 歲或特殊身分可以開 CBAS 嗎？
- top2: `FAQ-OPENING-DOCS` score=0.6069｜開戶/文件｜CBAS 開戶需要準備哪些文件？
- top3: `RFAQ-052` score=0.4862｜開戶/作業時間｜開戶文件、資料上傳或開通作業大約多久完成？

## KYC 可以幫我改積極型嗎？
- expected: `RFAQ-041`
- result: top1=PASS, top3=PASS
- top1: `RFAQ-041` score=0.6827｜KYC/合規｜客服可以建議我把 KYC 改成哪一型嗎？
- top2: `FAQ-KYC` score=0.5962｜KYC/資格與更新｜CBAS 對 KYC/風險屬性有什麼要求？要去哪裡更新？
- top3: `RFAQ-039` score=0.3942｜額度/每日上限｜每日最大權利金或交易額度可以上調嗎？

## CB競拍可以問你們嗎？
- expected: `FAQ-NONCBAS-SECURITIES`
- result: top1=PASS, top3=PASS
- top1: `FAQ-NONCBAS-SECURITIES` score=0.5259｜非CBAS/證券業務｜CB 競拍、證券證明、質借或一般證券問題可由 CBAS 回答嗎？
- top2: `FAQ-QUOTE-LOOKUP` score=0.4562｜報價/查詢｜CBAS 報價要去哪裡查？
- top3: `FAQ-TRADE-METHODS-ORDER-FORMAT` score=0.4462｜交易/下單方式與格式｜CBAS 有哪些交易方式？文字下單要怎麼寫？
