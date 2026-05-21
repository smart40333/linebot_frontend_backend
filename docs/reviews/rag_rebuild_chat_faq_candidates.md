# RAG 重構：Chat History 常見 FAQ（Admin 核可版）

來源：`learning_material/chats/*.csv`
輸出原則：不是把 raw chat 一則一則丟給你審；而是把 user 問法 + admin 回覆脈絡整合成 52 個 FAQ 題型，作為可轉正式知識庫的整理稿。
安全原則：本檔作為 Admin 核可/修正後的 FAQ 整理來源；匯入 active FAQ 前仍需經正式 import 流程。即時標的數字、額度、個案帳戶狀態不固化。
說明：`filtered_message_hits` 是粗略佐證量，不等於可直接匯入的 FAQ 筆數；正式採用時看「建議答案草稿」與其下方「Admin回答」。若 Admin回答 填 `approved`，代表認可建議答案草稿；若填入文字，代表以 Admin回答 文字為準。

## RFAQ-001 CBAS 開戶需要準備哪些文件？
- 類別：開戶/資格
- 風險：low
- filtered_message_hits：約 827；source_files_count：約 453
- 建議答案草稿：自然人通常需本人與被授權人身分證、第二身分證明文件、銀行存摺封面影本、集保存摺封面影本；法人另需公司登記、授權、受益人聲明與負責人/被授權人文件。實際是否可承作仍以公司審核與系統狀態為準。
- Admin回答：

## RFAQ-002 CBAS 對 KYC 或風險屬性有什麼要求？
- 類別：KYC/風險屬性
- 風險：low
- filtered_message_hits：約 221；source_files_count：約 145
- 建議答案草稿：CBAS 屬高風險衍生性商品，KYC 風險屬性若有異動、過期或未達積極型，可能無法承作。是否符合資格需以系統/專人查核為準；線上重作 KYC 通常需間隔七天。
- Admin回答：

## RFAQ-003 要去哪裡更新 KYC？
- 類別：KYC/操作
- 風險：low
- filtered_message_hits：約 119；source_files_count：約 81
- 建議答案草稿：可用行動裝置的統一 e指發 APP「統一專區 → KYC評估」或統一證券官網線上 KYC 評估作業更新；通常需憑證/帳密。若無法線上完成，請洽專人協助憑證申請或密碼補發。
- Admin回答：

## RFAQ-004 開戶完成後會收到哪些密碼？首次登入要怎麼做？
- 類別：開戶/密碼
- 風險：low
- filtered_message_hits：約 314；source_files_count：約 182
- 建議答案草稿：開戶完成後通常會收到兩份密碼：一份紙本密碼用於 e指發/網頁下單與帳務功能；另一份以 email 寄出，用於 CBAS 官方 LINE/資訊網查詢。首次登入通常需先到統一 e指發或 e統金變更密碼。
- Admin回答：

## RFAQ-005 加入官方 LINE 後要如何綁定 CBAS？
- 類別：LINE/綁定
- 風險：low
- filtered_message_hits：約 346；source_files_count：約 238
- 建議答案草稿：加入官方 LINE（LINE ID: PSC.CBAS）後，請依指示填寫開戶大名與開戶時留存的 Mail。完成綁定後，可使用官方 LINE 功能查詢部位、庫存、報價與相關資訊。
- Admin回答：

## RFAQ-006 我可以直接問 Bot 我的開通/綁定/承作狀態嗎？
- 類別：帳戶狀態
- 風險：medium
- filtered_message_hits：約 310；source_files_count：約 219
- 建議答案草稿：涉及客戶實際帳戶、綁定、KYC 或承作狀態時，需由系統或專人查核。FAQ 只能說明流程，不能憑文字推論個別客戶狀態。
- Admin回答：

## RFAQ-007 CBAS 扣款銀行或授扣還沒完成時怎麼辦？
- 類別：銀行/授扣
- 風險：low
- filtered_message_hits：約 401；source_files_count：約 219
- 建議答案草稿：扣款授權尚未完成、核印未通過或急需交易時，需以匯款或轉帳方式交割。數位銀行若需印鑑卡或臨櫃留印，仍依銀行/公司規定辦理。
- Admin回答：

## RFAQ-008 CBAS 交割款匯款帳號怎麼算？
- 類別：匯款/交割帳號
- 風險：low
- filtered_message_hits：約 186；source_files_count：約 101
- 建議答案草稿：統一證券 CBAS 交割資訊為國泰世華銀行復興分行（銀行代號 013），帳號通常為 82500 + 客戶身分證號後 9 碼，共 14 位數字，戶名為統一綜合證券股份有限公司。實際仍以正式通知為準。
- Admin回答：

## RFAQ-009 CBAS 什麼時候扣款？扣不到款會怎樣？
- 類別：扣款/交割
- 風險：medium
- filtered_message_hits：約 413；source_files_count：約 211
- 建議答案草稿：成交扣款通常為 T+2 日；若帳上無法扣到款項，早上會另行通知客戶將交割款匯入指定帳號。個別金額與扣款狀態需由結算/專人確認。
- Admin回答：

## RFAQ-010 CBAS 會從證券分戶帳扣款嗎？
- 類別：分戶帳/扣款來源
- 風險：medium
- filtered_message_hits：約 132；source_files_count：約 95
- 建議答案草稿：CBAS 屬衍生性商品作業，扣款來源與一般證券分戶帳可能不同。客戶若詢問個別帳戶是否足額或會從哪裡扣，應轉由專人/後台確認。
- Admin回答：

## RFAQ-011 CBAS 文字下單要怎麼寫？
- 類別：交易/下單格式
- 風險：medium
- filtered_message_hits：約 13063；source_files_count：約 984
- 建議答案草稿：文字指示需清楚寫明買賣別（買進/進/B/Buy 或 賣出/出/S/Sell）、可轉債代號或名稱、張數與價格。例如：288701 buy 5@102，表示以 102 買進 5 張 288701。
- Admin回答：

## RFAQ-012 可以用交易指示表格下單或試算嗎？
- 類別：交易/表格
- 風險：medium
- filtered_message_hits：約 105；source_files_count：約 63
- 建議答案草稿：可使用官方帳號內的交易指示表格委託買進/賣出，並可使用權利金試算功能。人工下單無法確保刪改單即時性，若需刪改請預留處理時間。
- Admin回答：

## RFAQ-013 CBAS 買進或賣出有最低張數限制嗎？
- 類別：交易/最低張數
- 風險：medium
- filtered_message_hits：約 1609；source_files_count：約 276
- 建議答案草稿：依手冊，買進最低下單張數為 5 張（使用交易指示介面下單者除外），賣出則不限張數，可分批賣出。
- Admin回答：

## RFAQ-014 成交後何時會收到明細？哪裡看庫存和損益？
- 類別：交易/成交通知
- 風險：medium
- filtered_message_hits：約 617；source_files_count：約 238
- 建議答案草稿：當天有成交約下午三點寄發當日成交明細，內含新作權利金、交割資訊與已實現損益；下午三點半至四點左右寄發部位表。也可透過官方 LINE 的部位查詢查看部位與參考未實現損益。
- Admin回答：

## RFAQ-015 CBAS 成交後為什麼還要電話錄音？
- 類別：交易/錄音
- 風險：medium
- filtered_message_hits：約 261；source_files_count：約 119
- 建議答案草稿：當天有成交時，收盤後通常會以電話錄音確認。若客戶詢問何時錄音或是否方便通話，屬個案作業安排，應由人工確認。
- Admin回答：

## RFAQ-016 CBAS 報價要去哪裡查？
- 類別：報價/查詢
- 風險：low
- filtered_message_hits：約 1324；source_files_count：約 280
- 建議答案草稿：可透過 CBAS 報價頁或官方 LINE 功能查詢報價；每週五下午也可能以 Mail 寄送下週最新報價。實際報價以系統/報價表為準。
- Admin回答：

## RFAQ-017 CBAS 權利金怎麼算？
- 類別：權利金/算法
- 風險：low
- filtered_message_hits：約 487；source_files_count：約 312
- 建議答案草稿：依手冊，權利金 = [(成交價格 - 100) + 百元報價] × 1000。實際金額視成交價格、張數與當天百元報價而定，請以 CBAS 報價表/試算結果與正式成交明細為準。
- Admin回答：

## RFAQ-018 CB 價格低於 100 時，CBAS 權利金怎麼處理？
- 類別：權利金/低於100
- 風險：low
- filtered_message_hits：約 14；source_files_count：約 13
- 建議答案草稿：若 CB 買在 100 元以下，成交總金額與成交張數 × 100,000 的差額可作為權利金減項；若計算後權利金為負，最低權利金通常為每張 100 元。
- Admin回答：

## RFAQ-019 CBAS 手續費怎麼收？
- 類別：手續費
- 風險：low
- filtered_message_hits：約 128；source_files_count：約 92
- 建議答案草稿：手續費買進賣出僅收一次，目前標準為 150 元/張；當日同一檔 CB 買滿 10 張降為 100 元/張；庫存達 200 張則不限張數皆為 100 元/張。
- Admin回答：

## RFAQ-020 哪些標的需要先詢問額度？
- 類別：額度/詢問
- 風險：medium
- filtered_message_hits：約 6229；source_files_count：約 773
- 建議答案草稿：報價表標註「請先詢問」或未列於報價表的標的，需事先詢問額度。個別標的可提供張數、百元價與可交易與否屬即時資訊，不能寫成固定 FAQ 答案。
- Admin回答：

## RFAQ-021 無擔保或低 TCRI 等級標的有額度限制嗎？
- 類別：額度/TCRI
- 風險：medium
- filtered_message_hits：約 202；source_files_count：約 105
- 建議答案草稿：無擔保或較低 TCRI 等級標的通常有個別標的額度與客戶庫存比例限制。現行規則需以內部政策/後台計算為準，FAQ 僅能提示需先詢問額度，不應直接承諾可交易張數。
- Admin回答：

## RFAQ-022 創新板可轉債要承作 CBAS 需要什麼條件？
- 類別：創新板
- 風險：low
- filtered_message_hits：約 26；source_files_count：約 18
- 建議答案草稿：創新板標的可轉債需先簽署創新板風險預告書，並符合交易經驗與財力/所得等條件證明。實際文件與審核以公司規定為準。
- Admin回答：

## RFAQ-023 市場上買的 CB 可以拆成 CBAS 嗎？何時可拆？
- 類別：議價交易/拆解
- 風險：medium
- filtered_message_hits：約 582；source_files_count：約 296
- 建議答案草稿：依手冊，CB 發行日上市櫃屆滿 6 個交易日可拆解；若客戶自行在市場買進 CB，是否可做議價交易拆成 CBAS，需視標的、額度與作業條件，由專人確認。
- Admin回答：

## RFAQ-024 CBAS 實物履約是換成股票還是 CB？
- 類別：實物履約
- 風險：low
- filtered_message_hits：約 762；source_files_count：約 324
- 建議答案草稿：實物履約通常是將 CBAS 換回 CB，可向專人申請，補齊差額後依作業將 CB 實券轉入客戶集保帳戶。細節需以個案與公司作業為準。
- Admin回答：

## RFAQ-025 CB 什麼時候可以轉換成股票？轉換股數怎麼估？
- 類別：轉換股票
- 風險：low
- filtered_message_hits：約 306；source_files_count：約 159
- 建議答案草稿：依手冊，CB 發行後滿三個月之翌日起至到期日止可申請轉換；轉換股數可用 100,000 ÷ 轉換價格估算。實際轉換程序請洽所屬證券商分公司。
- Admin回答：

## RFAQ-026 CBAS 實物履約或變更集保券商需要什麼？
- 類別：集保/券商
- 風險：low
- filtered_message_hits：約 522；source_files_count：約 224
- 建議答案草稿：開戶需提供集保存摺封面；若議價交易匯入券商與開戶留存券商不同，可能需另提供集保存摺封面。實物履約券商變更通常需簽基本資料變更文件並提供新的集保封面。
- Admin回答：

## RFAQ-027 CBAS 到期可以展延嗎？會通知嗎？
- 類別：展延/到期
- 風險：low
- filtered_message_hits：約 672；source_files_count：約 355
- 建議答案草稿：CBAS 到期是否可續作/下一期、是否能展延，需視標的報價與公司是否提供下一期。若無下一期或標的即將到期，可能無法展延；請以報價與專人通知為準。
- Admin回答：

## RFAQ-028 CBAS 到期沒有履約價值時會怎樣？
- 類別：到期/價值歸零
- 風險：low
- filtered_message_hits：約 238；source_files_count：約 160
- 建議答案草稿：若到期無履約價值，權利金可能歸零；是否需補款或有其他作業，需依標的與持倉狀態由專人確認。客戶應自行留意到期與履約價值。
- Admin回答：

## RFAQ-029 為什麼某檔 CBAS 或 CB 報價消失了？
- 類別：贖回/終止
- 風險：low
- filtered_message_hits：約 170；source_files_count：約 91
- 建議答案草稿：可能原因包含發行公司行使債券贖回權、終止櫃檯買賣、到期或公司不再提供報價。個別標的原因需查公告/報價資料後由專人確認。
- Admin回答：

## RFAQ-030 CB 會配息或配股息嗎？
- 類別：CB/配息
- 風險：low
- filtered_message_hits：約 1；source_files_count：約 1
- 建議答案草稿：CB 是 Convertible Bond（可轉換公司債），多數 CB 為零息，通常不配股息；實際條件仍以該檔發行資料為準。
- Admin回答：

## RFAQ-031 CB 競拍問題可以問 CBAS 嗎？
- 類別：CB/競拍
- 風險：low
- filtered_message_hits：約 72；source_files_count：約 37
- 建議答案草稿：一般 CB 競拍、投標、證券端操作不屬於 CBAS 客服主要範圍，通常應洽客戶所屬證券營業員/分公司。CBAS 可協助說明與 CBAS 承作相關的部分。
- Admin回答：

## RFAQ-032 證券資料證明、質借或一般證券問題可由 CBAS 回答嗎？
- 類別：非CBAS/證券業務
- 風險：low
- filtered_message_hits：約 437；source_files_count：約 216
- 建議答案草稿：本服務主要回答 CBAS 開戶、報價、交易、扣款與可轉債資產交換相關問題；一般證券、質借、證明文件或競拍操作，請洽所屬證券營業員/分公司。
- Admin回答：

## RFAQ-033 CBAS 有 APP 嗎？手機可以使用嗎？
- 類別：系統/APP
- 風險：low
- filtered_message_hits：約 313；source_files_count：約 194
- 建議答案草稿：目前常見回覆是 CBAS 相關功能以網頁版為主，可用手機開網頁操作；若 APP 或自選功能開發中，不能作為正式承諾，需以公司公告為準。
- Admin回答：

## RFAQ-034 CBAS 網站或報價連結打不開怎麼辦？
- 類別：系統/網址
- 風險：low
- filtered_message_hits：約 593；source_files_count：約 271
- 建議答案草稿：請先確認使用正確官方連結、網路與瀏覽器狀態；若仍無法登入或查詢，請提供錯誤畫面由專人協助。涉及個人帳號狀態時，需人工查核。
- Admin回答：

## RFAQ-035 沒有電子交易密碼或無法登入 e指發/e統金怎麼辦？
- 類別：系統/電子平台
- 風險：low
- filtered_message_hits：約 214；source_files_count：約 143
- 建議答案草稿：首次登入需先完成密碼變更；若沒有密碼或需做 KYC 更新，可能需補簽電子交易同意書或辦理密碼補發。實際流程請洽專人協助。
- Admin回答：

## RFAQ-036 CBAS 基本資料、銀行或集保資料要怎麼變更？
- 類別：資料變更
- 風險：low
- filtered_message_hits：約 147；source_files_count：約 86
- 建議答案草稿：資料變更通常可臨櫃辦理，或依公司提供文件簽名後寄回。涉及銀行/集保/地址等正式資料，需依公司文件與審核流程辦理。
- Admin回答：

## RFAQ-037 開戶或變更文件要怎麼寄回？
- 類別：寄件/文件
- 風險：low
- filtered_message_hits：約 265；source_files_count：約 136
- 建議答案草稿：文件通常需列印、簽名/蓋章並寄回公司指定地址或交由分公司處理。實際地址與文件版本應以專人提供的當次資料為準。
- Admin回答：

## RFAQ-038 超過 65 歲或特殊身分可以開 CBAS 嗎？
- 類別：專業投資人/高齡
- 風險：low
- filtered_message_hits：約 48；source_files_count：約 26
- 建議答案草稿：手冊提到本服務適合 20–65 歲中華民國國民；超過 65 歲須另依公司規定提供相關文件或申請為專業投資人。實際資格請由專人審核。
- Admin回答：

## RFAQ-039 每日最大權利金或交易額度可以上調嗎？
- 類別：權限/每日上限
- 風險：low
- filtered_message_hits：約 108；source_files_count：約 63
- 建議答案草稿：每日最大權利金/交易額度是否可上調，通常需提供等值財力或依公司審核。此類屬個案權限調整，FAQ 只能提示需由專人審核。
- Admin回答：

## RFAQ-040 一般投資者可以當固定收益投資人嗎？
- 類別：額度/固定收益
- 風險：medium
- filtered_message_hits：約 390；source_files_count：約 227
- 建議答案草稿：固定收益端安排涉及內部交易與客戶資格，不適合由 FAQ 直接承諾。應由專人依客戶身分、資格與公司政策說明。
- Admin回答：

## RFAQ-041 客服可以建議我把 KYC 改成哪一型嗎？
- 類別：風險/不能引導KYC
- 風險：low
- filtered_message_hits：約 3；source_files_count：約 3
- 建議答案草稿：客服可說明 CBAS 承作需符合公司風險屬性要求，但不應引導客戶作答或指定改成某一型。客戶應依自身真實風險承受度完成 KYC。
- Admin回答：

## RFAQ-042 CBAS 委託後可以刪單、改價或取消嗎？
- 類別：訂單/刪改單
- 風險：medium
- filtered_message_hits：約 1229；source_files_count：約 259
- 建議答案草稿：人工下單無法確保刪改單即時性，請預留刪改時間。若只是對話中尚未確認的委託，客戶說「不要、不用、取消、不對」等應視為取消或需重新確認。
- Admin回答：

## RFAQ-043 沒有收到委成回或推播怎麼辦？
- 類別：訂單/未收到委成回
- 風險：medium
- filtered_message_hits：約 51；source_files_count：約 35
- 建議答案草稿：系統每 30 秒推播新成交、新委託訊息；若未收到委成回資訊，請務必與客服/專人聯繫確認。
- Admin回答：

## RFAQ-044 標的即時報價、轉換價、parity 或可拆日期可以放進 FAQ 嗎？
- 類別：標的/即時數據
- 風險：low
- filtered_message_hits：約 355；source_files_count：約 135
- 建議答案草稿：這類是即時/標的別資訊，不應寫成固定 FAQ 答案。FAQ 可回答查詢來源與原則；實際數字需查報價表、公開資訊或後台資料。
- Admin回答：

## RFAQ-045 沒收到開戶完成、報價或成交通知怎麼辦？
- 類別：通知/Email
- 風險：low
- filtered_message_hits：約 1253；source_files_count：約 664
- 建議答案草稿：開戶完成、報價、成交明細、部位表等可能透過 email 通知；若客戶未收到，需確認留存 email、垃圾信件匣與寄送紀錄，必要時由專人查核。
- Admin回答：

## RFAQ-046 哪些問題應該轉人工，不應由 FAQ 直接回答？
- 類別：客戶個案/轉人工
- 風險：low
- filtered_message_hits：約 1526；source_files_count：約 628
- 建議答案草稿：凡涉及客戶個人帳戶、KYC 結果、扣款狀態、庫存、額度、成交、文件是否收到、是否可承作等個案資訊，都應轉人工或由後台系統查核，不應由 FAQ 推論。
- Admin回答：

## RFAQ-047 有沒有 CBAS 學習資料或基本文章可以參考？
- 類別：學習/資料來源
- 風險：low
- filtered_message_hits：約 1418；source_files_count：約 520
- 建議答案草稿：可提供公司核准的 CBAS 開戶與交易攻略、官方報價/交易頁面及正式教學資料。若是外部書籍或網站推薦，需由管理員確認後再納入 FAQ。
- Admin回答：

## RFAQ-048 CB、CBAS、選擇權之間是什麼關係？
- 類別：可轉債/基本概念
- 風險：low
- filtered_message_hits：約 494；source_files_count：約 309
- 建議答案草稿：CB 是可轉換公司債；CBAS 為可轉債資產交換選擇權，與直接持有 CB 或轉成股票不同。客戶若問實物履約、拆解或轉換，需分別說明 CBAS 換回 CB、CB 轉股票等不同流程。
- Admin回答：

## RFAQ-049 下單時為什麼一定要寫買賣別？
- 類別：交易/買賣方向
- 風險：medium
- filtered_message_hits：約 12646；source_files_count：約 1130
- 建議答案草稿：CBAS 文字指示需明確區分買賣別，避免誤判。請寫明買進/進/B/Buy 或賣出/出/S/Sell，並附標的、張數與價格。
- Admin回答：

## RFAQ-050 歷史聊天可以直接變成 FAQ 嗎？
- 類別：資料治理
- 風險：medium
- filtered_message_hits：約 11；source_files_count：約 10
- 建議答案草稿：不建議。歷史聊天可用來找常見問題與草稿，但原始回答可能包含個案、即時資訊或錯誤上下文，必須經 Word/正式文件 grounding 與管理員審核後，才能進入正式知識庫。
- Admin回答：

## RFAQ-051 CBAS 開戶可使用哪些銀行？
- 類別：開戶/可用銀行
- 風險：low
- filtered_message_hits：約 14；source_files_count：約 14
- 建議答案草稿：手冊列出可使用銀行共 23 家；若為數位銀行帳戶，可能需具備印鑑卡或臨櫃留印。實際可用銀行清單與要求應以最新開戶文件為準。
- Admin回答：

## RFAQ-052 文件、資料上傳或開通作業大約多久完成？
- 類別：時間/作業延遲
- 風險：low
- filtered_message_hits：約 1401；source_files_count：約 411
- 建議答案草稿：作業時間會依文件完整性、銀行核印、集保/系統接收批次與內部流程而不同。FAQ 可說明流程，實際進度需由專人查詢。
- Admin回答：
