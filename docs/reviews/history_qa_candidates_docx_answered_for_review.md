# History Q&A Candidates — FAQ review with Word / chat / owner-edit fields

Source manual: `統一證券CBAS開戶與交易攻略.docx`

Count: 200

說明：本檔供人工驗證 FAQ 正確性；尚未寫入 DB。每題包含「客戶問題」、「Word所述」、「原chat回答」與「我edit過後的回答」。

匯入規則：
- 勾 yes：採用「Word所述」。
- 勾 edit：採用「我edit過後的回答」。
- 勾 reject：不納入 FAQ。
- 若勾 edit，請務必修改/填寫「我edit過後的回答」；後續匯入以該欄為準，不以 Word 或原 chat 回答為準。

## HQA-0001 [CBAS設定/操作] risk=low suggestion=edit/approve

- approve: [ ] yes  [ v] edit  [ ] reject

- 客戶問題: 至開戶台填完開完文件之後要做什麼?

- Word所述: 依手冊，客戶需先完成開戶、KYC 符合積極型、取得密碼並加入官方 LINE（LINE ID: PSC.CBAS），以開戶大名與留存 Mail 完成綁定。首次登入請先進統一 e指發或 e統金變更密碼，再進 CBAS 資訊網；後續可透過 CBAS官網查詢報價、部位、庫存與交易相關資訊。

- 原chat回答: 我們需要重新看文件，您的KYC也要盡速更新

- 我edit過後的回答: 開戶完後，將取得密碼的登入e指發作密碼修改，並加入官方 LINE（LINE ID: PSC.CBAS），留下開戶大名與留存 Mail 完成綁定。待CBAS正式開戶完成後可登入統一CBAS資訊網；後續可透過 CBAS官網查詢報價、部位、庫存與交易。

- source_ref: history_csv:c87eab0b1a

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0002 [權利金/報價] risk=low suggestion=edit/approve

- approve: [ ] yes  [ v] edit  [ ] reject

- 客戶問題: CBAS如果低於100的話 放到到期會怎麼樣?

- Word所述: 依手冊，權利金＝[(成交價格－100)+百元報價]×1000，實際金額視成交價格與當天百元報價而定。若 CB 買在 100 元以下，成交總金額與成交張數×100,000 的差額可作為權利金減項；若計算後權利金為負，最低權利金為每張 100 元。百元價主要反映利息與手續費等因素，報價請以 CBAS 報價表/系統為準。

- 原chat回答: 到期權利金歸0，請自行確認標的是否有履約價值，若有的話我們不會自動做現金結算喔

- 我edit過後的回答: 到期權利金歸0，請自行確認標的是否有履約價值，若有的話我們不會自動做現金結算喔

- source_ref: history_csv:a6310064c4

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0003 [可轉債/拆解] risk=low suggestion=edit/approve

- approve: [ ] yes  [ v] edit  [ ] reject

- 客戶問題: 不好意思，客戶詢問拆解日是什麼時候？ 謝謝說明～ 客戶這幾天會到臨櫃開CBAS~

- Word所述: 依手冊，CB 發行日上市（櫃）屆滿 6 個交易日可拆解；個別標的實際日期仍需以官方/報價資訊與發行條件為準。

- 原chat回答: 這檔時間還沒出來 可參考我們官網資料 [URL]

- 我edit過後的回答: 有關CB的時程，可至我們官網做查詢

- source_ref: history_csv:8ef13fa028

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0004 [非FAQ/閒聊] risk=low suggestion=reject

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 你好 我有對於CBAS操作不懂的地方，方便問你嗎?

- Word所述: 這筆較像閒聊、活動通知或非標準客服知識，不建議納入 FAQ。

- 原chat回答: 這裡有一些基本的文章建議您可以先閱讀 [URL] [URL]

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:7997bcbac0

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0005 [KYC/開戶] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 你好，我又重填KYC了，請再幫我查詢能否承作

- Word所述: 依手冊，KYC（風險屬性等級）若有異動或未達積極型，不可承作可轉債資產交換選擇權（CBAS）。線上重作 KYC 須間隔七天；可從 e指發 APP「統一專區→KYC評估」或統一證券官網線上 KYC 評估作業更新。是否已符合承作資格仍需以系統/專人查核結果為準。

- 原chat回答: 已看到更新，已符合承作CBAS

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:64af000175

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0006 [非CBAS範圍] risk=low suggestion=edit/approve

- approve: [v ] yes  [ ] edit  [ ] reject

- 客戶問題: 倍利科的CB如何參與競拍

- Word所述: 本服務主要回答 CBAS 開戶、報價、交易、扣款與可轉債資產交換相關問題；一般 CB 競拍、證券資料證明或非 CBAS 業務，請洽客戶所屬證券營業員/分公司。

- 原chat回答: 這檔應該不是CB，請您詢問您的證券營業員，我們這邊是CBAS

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:305b6f7d0f

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0007 [非FAQ/閒聊] risk=low suggestion=reject

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 可以先錄音嗎

- Word所述: 這筆較像閒聊、活動通知或非標準客服知識，不建議納入 FAQ。

- 原chat回答: 貴客戶您好，提醒您統一證券CBAS誠摯邀請您參加7月6日(星期六)觀看中信兄弟 VS. 統一獅棒球比賽，球賽資訊如下： 地點：台北大巨蛋 時間：17:05 區域：內野110區 (請從GATE 3入場) 我們明天見！

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:aea4977846

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0008 [非CBAS範圍] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 可以提供證明

- Word所述: 本服務主要回答 CBAS 開戶、報價、交易、扣款與可轉債資產交換相關問題；一般 CB 競拍、證券資料證明或非 CBAS 業務，請洽客戶所屬證券營業員/分公司。

- 原chat回答: 您好，證券的資料我們沒辦法要，我們這邊是CBAS，這部分可能要麻煩您操作或是跟您的證券銷售人員要，不好意思

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:a76673e442

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0009 [權利金/報價] risk=low suggestion=edit/approve

- approve: [ ] yes  [ v] edit  [ ] reject

- 客戶問題: 問一下，如果 CBAS 要到期，會通知嗎？

- Word所述: 依手冊，權利金＝[(成交價格－100)+百元報價]×1000，實際金額視成交價格與當天百元報價而定。若 CB 買在 100 元以下，成交總金額與成交張數×100,000 的差額可作為權利金減項；若計算後權利金為負，最低權利金為每張 100 元。百元價主要反映利息與手續費等因素，報價請以 CBAS 報價表/系統為準。

- 原chat回答: 如果我們有報下一期的話，會通知您

- 我edit過後的回答: 到期前會以email以及Line通知，如果能續約也會透過Line與您聯繫

- source_ref: history_csv:cab93c7e56

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0010 [KYC/開戶] risk=low suggestion=edit/approve

- approve: [ ] yes  [v ] edit  [ ] reject

- 客戶問題: KYC大約多久要重新評估一次呢？

- Word所述: 依手冊，KYC（風險屬性等級）若有異動或未達積極型，不可承作可轉債資產交換選擇權（CBAS）。線上重作 KYC 須間隔七天；可從 e指發 APP「統一專區→KYC評估」或統一證券官網線上 KYC 評估作業更新。是否已符合承作資格仍需以系統/專人查核結果為準。

- 原chat回答: 一年需要更新一次，且要為積極型才能承做CBAS。如使用線上的方式更新KYC，每次重作中間需間隔一個禮拜

- 我edit過後的回答: 一年需要更新一次，且要為積極型才能承做CBAS。如使用線上的方式更新KYC，每次重作中間需間隔一個禮拜

- source_ref: history_csv:97b8a9a56f

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0011 [KYC/開戶] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 奇怪了，請問證券跟期貨能操作，cb就不行

- Word所述: 依手冊，KYC（風險屬性等級）若有異動或未達積極型，不可承作可轉債資產交換選擇權（CBAS）。線上重作 KYC 須間隔七天；可從 e指發 APP「統一專區→KYC評估」或統一證券官網線上 KYC 評估作業更新。是否已符合承作資格仍需以系統/專人查核結果為準。

- 原chat回答: 抱歉，衍生性商品每個單位流程還是會與一般證券、期貨不太一樣，還請您見諒

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:0d850e683f

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0012 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 好..是app版嗎?

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 目前還是網頁版，之後會推出APP

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:8ad682da15

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0013 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ v] edit  [ ] reject

- 客戶問題: 好，有app軟体嗎?

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 我們目前只有網頁板，APP開發中

- 我edit過後的回答: 我們目前只有網頁板，APP開發中

- source_ref: history_csv:fbd6460c54

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0014 [可轉債知識] risk=low suggestion=edit/approve

- approve: [ ] yes  [v ] edit  [ ] reject

- 客戶問題: 如果我在市場上先買了CB 可以轉換成CBAS嗎?? CBAS的履約，就是轉換成股票嗎??還是換成CB?? 還是說這兩種是分開的，不能交互切換

- Word所述: 依手冊，CB 發行後滿三個月之翌日起至到期日止可申請轉換；轉換股數可用 100,000 ÷ 轉換價格估算。轉換程序需聯絡所屬證券商分公司，攜帶集保存摺及原留印鑑辦理，約 3–5 個工作天，實際依股務代理程序為準。

- 原chat回答: 如您自行在市場上先買了CB，可跟我們做議價交易拆成CBAS。實物履約是將CBAS換回CB，你可跟我們申請做實物履約，將差額補齊後我們會轉CB實券到您的集保帳戶。

- 我edit過後的回答: 如您自行在市場上先買了CB，可跟我們做議價交易拆成CBAS。實物履約是將CBAS換回CB，你可跟我們申請做實物履約，將差額補齊後我們會轉CB實券到您的集保帳戶。

- source_ref: history_csv:7997bcbac0

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0015 [KYC/開戶] risk=low suggestion=edit/approve

- approve: [ ] yes  [ v] edit  [ ] reject

- 客戶問題: 您好 收到重新評估KYC信件 也照步驟下載安裝憑證完成 但是出現這個畫面 請問是什麼問題?

- Word所述: 依手冊，KYC（風險屬性等級）若有異動或未達積極型，不可承作可轉債資產交換選擇權（CBAS）。線上重作 KYC 須間隔七天；可從 e指發 APP「統一專區→KYC評估」或統一證券官網線上 KYC 評估作業更新。是否已符合承作資格仍需以系統/專人查核結果為準。

- 原chat回答: 早安，安裝元件問題可以撥客服(02)[NUMBER] 或者可以試試看我們的app：統一e指發 操作

- 我edit過後的回答: 早安，安裝元件問題可以撥客服(02)[NUMBER] 或者可以試試看我們的app：統一e指發 操作

- source_ref: history_csv:6d059ff84d

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0016 [權利金/報價] risk=low suggestion=edit/approve

- approve: [ ] yes  [ v] edit  [ ] reject

- 客戶問題: 我想問一下 每日最大權利金可以永久上調嗎? 我有時都會打到 希望能調到500萬

- Word所述: 依手冊，權利金＝[(成交價格－100)+百元報價]×1000，實際金額視成交價格與當天百元報價而定。若 CB 買在 100 元以下，成交總金額與成交張數×100,000 的差額可作為權利金減項；若計算後權利金為負，最低權利金為每張 100 元。百元價主要反映利息與手續費等因素，報價請以 CBAS 報價表/系統為準。

- 原chat回答: 可以的 接下來是600萬/1000萬，請您提供等值財力即可

- 我edit過後的回答: 可以，請您提供財力證明，我們將依據財力證明調整至相對應的級距

- source_ref: history_csv:af5d8db4f9

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0017 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 我確認一下喔 所以她不是從分戶帳扣?

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 不是，您那是證券，CBAS是衍商

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:6bde81aa88

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0018 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 我重寫K Y C評估嗎？

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 對，CBAS每年都需更新，否則無法新作

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:5980022e10

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0019 [KYC/開戶] risk=low suggestion=edit/approve

- approve: [ ] yes  [ v] edit  [ ] reject

- 客戶問題: 所以我要改到積極型嗎?

- Word所述: 依手冊，KYC（風險屬性等級）若有異動或未達積極型，不可承作可轉債資產交換選擇權（CBAS）。線上重作 KYC 須間隔七天；可從 e指發 APP「統一專區→KYC評估」或統一證券官網線上 KYC 評估作業更新。是否已符合承作資格仍需以系統/專人查核結果為準。

- 原chat回答: 總之您目前的等級無法承做CBAS喔，我們不能引導客戶做到哪一種等級

- 我edit過後的回答: CBAS需要KYC是積極型才能承做，我們不能引導客戶做到哪一種等級

- source_ref: history_csv:8ad682da15

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0020 [開戶/綁定] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 所以我要變更 就是要跑到 最近的統一證申請變更？ 如果要轉換也可以一併申請？

- Word所述: 依手冊，自然人開戶需本人與被授權人身分證及第二身分證明文件、銀行存摺封面影本、集保存摺封面影本；法人另需公司登記/授權等文件。開戶完成約需兩週，銀行和印時間較不確定；完成後會收到兩份密碼條，官方 LINE 加入後請填開戶大名與留存 Mail 進行綁定。若急需下單，請洽交易室/專人協助。

- 原chat回答: 變更的話臨櫃最快，或是也可以寄文件正本 轉換的話 您如果是說CBAS轉成CB 是實物履約，跟我們說就可以，我們會電話跟您錄音 如果是指CB轉換成現股，就是要到集保的券商去申請(有的可以線上)

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:537157d673

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0021 [KYC/開戶] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 所以是下星期三嗎？

- Word所述: 依手冊，KYC（風險屬性等級）若有異動或未達積極型，不可承作可轉債資產交換選擇權（CBAS）。線上重作 KYC 須間隔七天；可從 e指發 APP「統一專區→KYC評估」或統一證券官網線上 KYC 評估作業更新。是否已符合承作資格仍需以系統/專人查核結果為準。

- 原chat回答: CBAS是高風險的商品，需為積極型投資人才可承作

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:97b8a9a56f

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0022 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 收到，手機可以 謝謝您

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 對 目前CBAS相關都只能用網頁，也可以用手機開網頁

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:f00b059de9

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0023 [KYC/開戶] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 是KYC過期了嗎?

- Word所述: 依手冊，KYC（風險屬性等級）若有異動或未達積極型，不可承作可轉債資產交換選擇權（CBAS）。線上重作 KYC 須間隔七天；可從 e指發 APP「統一專區→KYC評估」或統一證券官網線上 KYC 評估作業更新。是否已符合承作資格仍需以系統/專人查核結果為準。

- 原chat回答: 您應該有重測，重測結果不符合承作CBAS

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:8ad682da15

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0024 [可轉債知識] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 穎崴一的CBAS怎麼消失了...?

- Word所述: 依手冊，CB 發行後滿三個月之翌日起至到期日止可申請轉換；轉換股數可用 100,000 ÷ 轉換價格估算。轉換程序需聯絡所屬證券商分公司，攜帶集保存摺及原留印鑑辦理，約 3–5 個工作天，實際依股務代理程序為準。

- 原chat回答: 公告穎崴股份有限公司國內第一次無擔保轉換公司債(簡稱：穎崴一，代碼：65151)發行公司行使債券贖回權暨訂於114年01月13日終止櫃檯買賣等相關事宜。

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:47956c7557

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0025 [開戶/綁定] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 能否提供填寫資料，大約幾日生效？

- Word所述: 依手冊，自然人開戶需本人與被授權人身分證及第二身分證明文件、銀行存摺封面影本、集保存摺封面影本；法人另需公司登記/授權等文件。開戶完成約需兩週，銀行和印時間較不確定；完成後會收到兩份密碼條，官方 LINE 加入後請填開戶大名與留存 Mail 進行綁定。若急需下單，請洽交易室/專人協助。

- 原chat回答: 好的，我們現在為您提供文件，之後需請您自行列印出來，寄到 : 台北市松山區東興路8號2樓 統一證券 CBAS小組收 我們收到當天會盡速幫您處理，預計收到隔天就可以變更好

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:626df58fe9

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0026 [開戶/綁定] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 要如何更新呢？

- Word所述: 依手冊，自然人開戶需本人與被授權人身分證及第二身分證明文件、銀行存摺封面影本、集保存摺封面影本；法人另需公司登記/授權等文件。開戶完成約需兩週，銀行和印時間較不確定；完成後會收到兩份密碼條，官方 LINE 加入後請填開戶大名與留存 Mail 進行綁定。若急需下單，請洽交易室/專人協助。

- 原chat回答: 這兩天會將密碼寄出，您再下載統一e指發的APP

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:05fc748d66

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0027 [非CBAS範圍] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 請問 CB跟CBAS可以質借嗎？

- Word所述: 本服務主要回答 CBAS 開戶、報價、交易、扣款與可轉債資產交換相關問題；一般 CB 競拍、證券資料證明或非 CBAS 業務，請洽客戶所屬證券營業員/分公司。

- 原chat回答: 不好意思，這可能要詢問您的證券營業員

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:305b6f7d0f

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0028 [可轉債知識] risk=low suggestion=edit/approve

- approve: [ ] yes  [ v] edit  [ ] reject

- 客戶問題: 請問. 贖回CBAS的券商只能一家嗎? 可以改為兩家嗎, 方便作業? 如只能一家, 我需要改贖回CBAS的券商,需要簽屬甚麼資料嗎?

- Word所述: 依手冊，CB 發行後滿三個月之翌日起至到期日止可申請轉換；轉換股數可用 100,000 ÷ 轉換價格估算。轉換程序需聯絡所屬證券商分公司，攜帶集保存摺及原留印鑑辦理，約 3–5 個工作天，實際依股務代理程序為準。

- 原chat回答: 實物履約只能一家，如需要變更，需要簽屬基本資料變更同意書(目前只有紙本) + 提供新的集保封面

- 我edit過後的回答: 實物履約只能一家，如需要變更，需要簽屬基本資料變更同意書(目前只有紙本) + 提供新的集保封面

- source_ref: history_csv:ebe3a2563f

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0029 [權利金/報價] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 請問3/16是否直接準備現款在帳戶即可，不用填寫任何單據？

- Word所述: 依手冊，權利金＝[(成交價格－100)+百元報價]×1000，實際金額視成交價格與當天百元報價而定。若 CB 買在 100 元以下，成交總金額與成交張數×100,000 的差額可作為權利金減項；若計算後權利金為負，最低權利金為每張 100 元。百元價主要反映利息與手續費等因素，報價請以 CBAS 報價表/系統為準。

- 原chat回答: 請問您說32071 耀勝一嗎，如到期無價值，權利金會歸零，不用額外補錢

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:8f25fdbcd3

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0030 [扣款/交割] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 請問一下這位客戶：陳慧文 之前有開CBAS ，但沒收到完成通知

- Word所述: 依手冊，成交扣款為 T+2 日；若帳上無法扣到款項，早上會另行通知客戶將交割款匯入指定帳號。扣款授權尚未完成或急需交易時，須以匯款或轉帳方式交割。涉及客戶實際交割金額或帳務狀態，Bot 不直接回答金額，需轉由結算/專人確認。

- 原chat回答: 之前有發過信，此客戶未提供五條件之一且銀行核印未通過

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:a8814a1587

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0031 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 請問什麼樣的等級才符合𠄘做CBAS的要求呢？

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 須等一周才能再做一次評估，不好意思

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:97b8a9a56f

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0032 [權利金/報價] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 請問低於100 的CB，可以買他的CBAS ?

- Word所述: 依手冊，權利金＝[(成交價格－100)+百元報價]×1000，實際金額視成交價格與當天百元報價而定。若 CB 買在 100 元以下，成交總金額與成交張數×100,000 的差額可作為權利金減項；若計算後權利金為負，最低權利金為每張 100 元。百元價主要反映利息與手續費等因素，報價請以 CBAS 報價表/系統為準。

- 原chat回答: 目前大多是如此，標的仍可以在這問問

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:68394430da

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0033 [權利金/報價] risk=low suggestion=edit/approve

- approve: [ ] yes  [ v] edit  [ ] reject

- 客戶問題: 請問你們家實務履約的履約損益是怎麼算出來的

- Word所述: 依手冊，權利金＝[(成交價格－100)+百元報價]×1000，實際金額視成交價格與當天百元報價而定。若 CB 買在 100 元以下，成交總金額與成交張數×100,000 的差額可作為權利金減項；若計算後權利金為負，最低權利金為每張 100 元。百元價主要反映利息與手續費等因素，報價請以 CBAS 報價表/系統為準。

- 原chat回答: 您好，實物履約客戶看到的已實現損益會是損失提解部位之對應權利金成本喔

- 我edit過後的回答: 您好，實物履約客戶看到的已實現損益會是損失提解部位之對應權利金成本喔

- source_ref: history_csv:7286d0a0c7

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0034 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ v] edit  [ ] reject

- 客戶問題: 請問在哪裡下載app

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 您好，目前CBAS是網頁版，APP日後才會推出

- 我edit過後的回答: 您好，目前CBAS是網頁版，APP日後才會推出

- source_ref: history_csv:d0c0f1f9a5

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0035 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 請問我現在是不是完成評估作業了呢？

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 您目前的等級不符合承做CBAS之要求，需重新評估 (請留意)如果再次不符合，則需再等一周才能再次評估

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:97b8a9a56f

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0036 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 請問我的CBAS開通了嗎?

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 請稍等，因上禮拜五較為繁忙，所以作業流程有所耽擱，今天看看能不能馬上幫您處理，不好意思

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:4dffc34eb2

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0037 [非FAQ/閒聊] risk=low suggestion=reject

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 請問我要如何競拍

- Word所述: 這筆較像閒聊、活動通知或非標準客服知識，不建議納入 FAQ。

- 原chat回答: 可以從證券戶直接拍，可以問一下營業員如何操作競拍事項

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:a19373e79c

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0038 [扣款/交割] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 請問我銀行$61963 + 統一分戶帳$21,358 => 這樣加起來不是夠? 所以不會從統一分戶帳扣不足額部分是嗎?

- Word所述: 依手冊，成交扣款為 T+2 日；若帳上無法扣到款項，早上會另行通知客戶將交割款匯入指定帳號。扣款授權尚未完成或急需交易時，須以匯款或轉帳方式交割。涉及客戶實際交割金額或帳務狀態，Bot 不直接回答金額，需轉由結算/專人確認。

- 原chat回答: 對~分戶帳是您綁證券的，我們這邊是CBAS(衍生性商品)

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:505989917e

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0039 [手續費] risk=low suggestion=approve

- approve: [ ] yes  [ v] edit  [ ] reject

- 客戶問題: 請問手續費怎麼收

- Word所述: 依手冊，手續費買進賣出僅收一次，目前標準為人工(電話、Line) 150 元/張、電子交易 110 元/張；當日同一檔 CB 買滿 10 張則降為 100 元/張，庫存達 200 張則不限張數皆為 100 元/張。手續費已包含在 CB 選擇權權利金百元報價中，賣出時不另收手續費。

- 原chat回答: 公司代號: 6515 113/05/13 公告本公司國內第一次無擔保轉換 公司債之代收價款行庫及存儲專戶行庫

- 我edit過後的回答: 手續費買進賣出僅收一次，目前標準為人工(電話、Line) 150 元/張、電子交易 110 元/張；當日同一檔 CB 買滿 10 張則降為 100 元/張，庫存達 200 張則不限張數皆為 100 元/張。手續費已包含在 CB 選擇權權利金百元報價中，賣出時不另收手續費。

- source_ref: history_csv:170154f550

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0040 [開戶/綁定] risk=low suggestion=edit/approve

- approve: [ ] yes  [ v] edit  [ ] reject

- 客戶問題: 請問有沒有更簡便的方式，我手機操作取得新密碼嗎？這樣就不用跑一趟現場

- Word所述: 依手冊，自然人開戶需本人與被授權人身分證及第二身分證明文件、銀行存摺封面影本、集保存摺封面影本；法人另需公司登記/授權等文件。開戶完成約需兩週，銀行和印時間較不確定；完成後會收到兩份密碼條，官方 LINE 加入後請填開戶大名與留存 Mail 進行綁定。若急需下單，請洽交易室/專人協助。

- 原chat回答: 兩個方法補發密碼: 1. 臨櫃辦理 2. 我傳文件給你，你簽完名字寄回來給我們

- 我edit過後的回答: 兩個方法補發密碼: 1. 臨櫃辦理 2. 我傳文件給你，你簽完名字寄回來給我們

- source_ref: history_csv:03bed70419

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0041 [非CBAS範圍] risk=low suggestion=edit/approve

- approve: [ v] yes  [ ] edit  [ ] reject

- 客戶問題: 請問競拍要自己操作還是可以請你們幫忙？

- Word所述: 本服務主要回答 CBAS 開戶、報價、交易、扣款與可轉債資產交換相關問題；一般 CB 競拍、證券資料證明或非 CBAS 業務，請洽客戶所屬證券營業員/分公司。

- 原chat回答: 要在你證券戶去執行，要自己操作喔

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:85e1c7e2fb

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0042 [KYC/開戶] risk=low suggestion=edit/approve

- approve: [ ] yes  [ v] edit  [ ] reject

- 客戶問題: 請問要是哪一型才符合等級

- Word所述: 依手冊，KYC（風險屬性等級）若有異動或未達積極型，不可承作可轉債資產交換選擇權（CBAS）。線上重作 KYC 須間隔七天；可從 e指發 APP「統一專區→KYC評估」或統一證券官網線上 KYC 評估作業更新。是否已符合承作資格仍需以系統/專人查核結果為準。

- 原chat回答: 承做CBAS 須為積極型投資適性才可以承做

- 我edit過後的回答: 承做CBAS 須為積極型投資適性才可以承做

- source_ref: history_csv:70ee26a7a4

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0043 [權利金/報價] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 請問這兩檔CBAS要如何展延?

- Word所述: 依手冊，權利金＝[(成交價格－100)+百元報價]×1000，實際金額視成交價格與當天百元報價而定。若 CB 買在 100 元以下，成交總金額與成交張數×100,000 的差額可作為權利金減項；若計算後權利金為負，最低權利金為每張 100 元。百元價主要反映利息與手續費等因素，報價請以 CBAS 報價表/系統為準。

- 原chat回答: 這兩檔CB即將到期，不能展延喔

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:04c9d5556b

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0044 [可轉債/拆解] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 還是接近4/1例如3/31的時候，在跟您再次確認保瑞4是否有開CBAS？

- Word所述: 依手冊，CB 發行日上市（櫃）屆滿 6 個交易日可拆解；個別標的實際日期仍需以官方/報價資訊與發行條件為準。

- 原chat回答: 可以，這檔建議拆解日前兩天問比較有機會

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:7c4c1caa2d

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0045 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 還是方便電話嗎？

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: @邱邱 公司於假日將會進行機房電源更換作業，CBAS兩台主機172.16.18.244，172.16.16.244將會需要在11/2(六)明日0800之前關機，如果有需要還請幫我們做好相關動作的存檔以及備份，以免資料遺失。不知道另外是否能於官網公告(六)(日)可能會因系統更新而發生暫時無法使用的情形呢?

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:4721b518f7

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0046 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 還是網頁版?

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 目前還是網頁版，之後會推出APP

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:8ad682da15

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0047 [交易/下單] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 那未來一週, 我可以賣手上的CBAS嗎?

- Word所述: 依手冊，CBAS 有兩種交易指示方式：官方帳號內「交易指示表格」或在對話區寫明指示文字。文字指示需清楚寫明買賣別（買進/進/B/Buy 或 賣出/出/S/Sell）、可轉債代號/名稱、張數與價格，例如「288701 buy 5@102」。人工下單無法確保刪改單即時性，請預留刪改時間。

- 原chat回答: 可以喔，請在這裡下指示，我們盤後會與您電話錄音~

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:47956c7557

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0048 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 點進去,好像沒有像這樣可以自設?

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 目前沒有自選功能，之後app製作完成後會有

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:14bec1fb1a

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0049 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 10.00?

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 剛剛已上傳資料，集保一小時接收一次，這批等等10點之後可以撥

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:096d04d288

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0050 [可轉債知識] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 140201他最新的轉換價是? 45.4 OR 43.1

- Word所述: 依手冊，CB 發行後滿三個月之翌日起至到期日止可申請轉換；轉換股數可用 100,000 ÷ 轉換價格估算。轉換程序需聯絡所屬證券商分公司，攜帶集保存摺及原留印鑑辦理，約 3–5 個工作天，實際依股務代理程序為準。

- 原chat回答: 目前公開資訊觀測站尚未公告，可能要等公告比較準確

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:f1d7b0f3b5

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0051 [非FAQ/閒聊] risk=low suggestion=reject

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 14381？

- Word所述: 這筆較像閒聊、活動通知或非標準客服知識，不建議納入 FAQ。

- 原chat回答: 午安 明天季小姐新作14381三地開發一1000萬2% 後天洪先生新作同一檔，數量要調整嗎？

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:503ad4fe4b

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0052 [KYC/開戶] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 2026、4、10至什麼意思呢？

- Word所述: 依手冊，KYC（風險屬性等級）若有異動或未達積極型，不可承作可轉債資產交換選擇權（CBAS）。線上重作 KYC 須間隔七天；可從 e指發 APP「統一專區→KYC評估」或統一證券官網線上 KYC 評估作業更新。是否已符合承作資格仍需以系統/專人查核結果為準。

- 原chat回答: KYC通常為每年需更新一次(除非有不定期更新)，下次到期的日期2026/4/10，需重新測KYC(風險等級)

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:19b895f99e

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0053 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 2027？好久

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 對，沒辦法次期就是兩年後了 客戶還有時間可以想一下

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:78364d2595

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0054 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 22013還有嗎？

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 有，誰要? 要不要搭配23683一起做

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:d205a8d294

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0055 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 3033 真的沒了?

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 目前沒有了，有釋出我們再提供給您

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:e76414577c

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0056 [權利金/報價] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 3’我會注意我自己買的c b a s何時到期?

- Word所述: 依手冊，權利金＝[(成交價格－100)+百元報價]×1000，實際金額視成交價格與當天百元報價而定。若 CB 買在 100 元以下，成交總金額與成交張數×100,000 的差額可作為權利金減項；若計算後權利金為負，最低權利金為每張 100 元。百元價主要反映利息與手續費等因素，報價請以 CBAS 報價表/系統為準。

- 原chat回答: 這裡有一些基本的文章建議您可以先閱讀 [URL] [URL]

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:3a6039e605

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0057 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 4.變成完全沒有是嗎？

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 這裡有一些基本的文章建議您可以先閱讀 [URL] [URL]

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:3a6039e605

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0058 [可轉債/拆解] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 64512時何時可拆?

- Word所述: 依手冊，CB 發行日上市（櫃）屆滿 6 個交易日可拆解；個別標的實際日期仍需以官方/報價資訊與發行條件為準。

- 原chat回答: 明天可拆解: 64512 34341

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:ebe3a2563f

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0059 [CBAS設定/操作] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 66642群翊二 不能直接改價嗎?

- Word所述: 依手冊，客戶需先完成開戶、KYC 符合積極型、取得密碼並加入官方 LINE（LINE ID: PSC.CBAS），以開戶大名與留存 Mail 完成綁定。首次登入請先進統一 e指發或 e統金變更密碼，再進 CBAS 資訊網；後續可透過 LINE 功能查詢報價、部位、庫存與交易相關資訊。

- 原chat回答: 不好意思，設定的問題，再請您指示改價

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:02b4f5085e

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0060 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 67531 請問還有額嗎

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: **今日投標截止** 標的: 台郡五62695 截止日: 2024/07/18

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:9d62c146ec

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0061 [權利金/報價] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 8/1再決定可以嗎

- Word所述: 依手冊，權利金＝[(成交價格－100)+百元報價]×1000，實際金額視成交價格與當天百元報價而定。若 CB 買在 100 元以下，成交總金額與成交張數×100,000 的差額可作為權利金減項；若計算後權利金為負，最低權利金為每張 100 元。百元價主要反映利息與手續費等因素，報價請以 CBAS 報價表/系統為準。

- 原chat回答: 可以喔，那再麻煩13:00前通知我們，超過就自動到期囉~

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:c2d731290e

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0062 [可轉債知識] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 80273目前parity多少？

- Word所述: 依手冊，CB 發行後滿三個月之翌日起至到期日止可申請轉換；轉換股數可用 100,000 ÷ 轉換價格估算。轉換程序需聯絡所屬證券商分公司，攜帶集保存摺及原留印鑑辦理，約 3–5 個工作天，實際依股務代理程序為準。

- 原chat回答: 轉換價64.74 139.78

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:5cbe047dde

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0063 [交易/下單] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 80282 JIM得可以T0嗎

- Word所述: 依手冊，CBAS 有兩種交易指示方式：官方帳號內「交易指示表格」或在對話區寫明指示文字。文字指示需清楚寫明買賣別（買進/進/B/Buy 或 賣出/出/S/Sell）、可轉債代號/名稱、張數與價格，例如「288701 buy 5@102」。人工下單無法確保刪改單即時性，請預留刪改時間。

- 原chat回答: 做11.那批，10點15左右跟您錄音

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:a3c2ead0fd

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0064 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: @@ 你們是幾點扣的? 我大概8:30 以前就入帳了

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 可能剛好錯過，那我們請後台2扣看看

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:3d9f649d9c

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0065 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: @邱邱 你好 我們目前有另外的需求跟台網再申請了幾個網域 我想請問一下你們當初SSL是安裝在主機上還是在網路設備上呢？

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 邱邱 耀文 我禮拜一上午11:34有寄一封信給你們，現在可以幫我看一下嗎

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:4721b518f7

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0066 [可轉債知識] risk=low suggestion=edit/approve

- approve: [ ] yes  [v ] edit  [ ] reject

- 客戶問題: CB是沒配股息嗎？

- Word所述: 依手冊，CB 發行後滿三個月之翌日起至到期日止可申請轉換；轉換股數可用 100,000 ÷ 轉換價格估算。轉換程序需聯絡所屬證券商分公司，攜帶集保存摺及原留印鑑辦理，約 3–5 個工作天，實際依股務代理程序為準。

- 原chat回答: 沒有配息，CB = Convertible Bond 可轉換公司債，可參考發行時的資料，大部分CB為零息。

- 我edit過後的回答: 沒有配息，CB = Convertible Bond 可轉換公司債，可參考發行時的資料，大部分CB為零息。

- source_ref: history_csv:19b895f99e

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0067 [庫存/成交通知] risk=low suggestion=approve

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: Hi , sorry 問個問題！ 所以無法即時看到損益嗎？ 或是再哪裡可以看到？

- Word所述: 依手冊，當天有成交約下午三點寄發「當日成交明細」，內含新作權利金、應收應付交割資訊及已實現損益；下午三點半/四點左右寄發部位表，第一頁為最新庫存及參考未實現損益，第三頁可查已實現損益。也可使用官方 LINE 下方功能「部位查詢」查詢部位及參考未實現損益。

- 原chat回答: 不好意思，目前都只能自己用實收金額跟損益去算

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:3c360cb9f3

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0068 [KYC/開戶] risk=low suggestion=edit/approve

- approve: [ ] yes  [ v] edit  [ ] reject

- 客戶問題: KYC到期如何辦理

- Word所述: 依手冊，KYC（風險屬性等級）若有異動或未達積極型，不可承作可轉債資產交換選擇權（CBAS）。線上重作 KYC 須間隔七天；可從 e指發 APP「統一專區→KYC評估」或統一證券官網線上 KYC 評估作業更新。是否已符合承作資格仍需以系統/專人查核結果為準。

- 原chat回答: 您用統一證券的帳密，去統一e指發更新

- 我edit過後的回答: 用您用統一證券\登入CBAS資訊網的帳密，去統一e指發更新

- source_ref: history_csv:fb4187a1cb

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0069 [KYC/開戶] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: KYC穩健型就可以承作cbas了嗎

- Word所述: 依手冊，KYC（風險屬性等級）若有異動或未達積極型，不可承作可轉債資產交換選擇權（CBAS）。線上重作 KYC 須間隔七天；可從 e指發 APP「統一專區→KYC評估」或統一證券官網線上 KYC 評估作業更新。是否已符合承作資格仍需以系統/專人查核結果為準。

- 原chat回答: 提醒您要承作cbas商品。投資適性須為積極型

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:2eb106a028

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0070 [開戶/綁定] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [v] reject

- 客戶問題: LINE ID : stock-888,要另外加這個嗎?

- Word所述: 依手冊，自然人開戶需本人與被授權人身分證及第二身分證明文件、銀行存摺封面影本、集保存摺封面影本；法人另需公司登記/授權等文件。開戶完成約需兩週，銀行和印時間較不確定；完成後會收到兩份密碼條，官方 LINE 加入後請填開戶大名與留存 Mail 進行綁定。若急需下單，請洽交易室/專人協助。

- 原chat回答: 這是我個人的line，不佳沒關係

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:14bec1fb1a

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0071 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: buy 5 @114 這樣要準備多少錢？

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 14 + 7.12 = 21.12 21,120元

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:35e9a62a3c

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0072 [KYC/開戶] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: kyc 是不是只能有密碼後 線上做?

- Word所述: 依手冊，KYC（風險屬性等級）若有異動或未達積極型，不可承作可轉債資產交換選擇權（CBAS）。線上重作 KYC 須間隔七天；可從 e指發 APP「統一專區→KYC評估」或統一證券官網線上 KYC 評估作業更新。是否已符合承作資格仍需以系統/專人查核結果為準。

- 原chat回答: 也可以到各分點臨櫃做，但線上做還是比較方便喔

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:cf62b8567e

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0073 [扣款/交割] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: ⋯不能印出來，重新蓋一次嗎？到時候銀行審核又要解釋一次⋯

- Word所述: 依手冊，成交扣款為 T+2 日；若帳上無法扣到款項，早上會另行通知客戶將交割款匯入指定帳號。扣款授權尚未完成或急需交易時，須以匯款或轉帳方式交割。涉及客戶實際交割金額或帳務狀態，Bot 不直接回答金額，需轉由結算/專人確認。

- 原chat回答: 那我幫您再重印一份加蓋章給您，到時候就不掛號，再麻煩您去印出來

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:5e002071c8

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0074 [扣款/交割] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 一般的投資者，可以當固定收益投資人嗎？

- Word所述: 依手冊，成交扣款為 T+2 日；若帳上無法扣到款項，早上會另行通知客戶將交割款匯入指定帳號。扣款授權尚未完成或急需交易時，須以匯款或轉帳方式交割。涉及客戶實際交割金額或帳務狀態，Bot 不直接回答金額，需轉由結算/專人確認。

- 原chat回答: 對 然後有時候我們會把固定收益端再拋給其他投資人或銀行等等

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:7997bcbac0

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0075 [開戶/綁定] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 上表任一家都可以？

- Word所述: 依手冊，自然人開戶需本人與被授權人身分證及第二身分證明文件、銀行存摺封面影本、集保存摺封面影本；法人另需公司登記/授權等文件。開戶完成約需兩週，銀行和印時間較不確定；完成後會收到兩份密碼條，官方 LINE 加入後請填開戶大名與留存 Mail 進行綁定。若急需下單，請洽交易室/專人協助。

- 原chat回答: 這上面的銀行都可以，但如是線上的銀行帳戶，需請您先去臨櫃留存印鑑

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:236ff2f9b4

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0076 [庫存/成交通知] risk=low suggestion=approve

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 不好意思, 資金調度 我改成過兩天再轉CB可以嗎~

- Word所述: 依手冊，當天有成交約下午三點寄發「當日成交明細」，內含新作權利金、應收應付交割資訊及已實現損益；下午三點半/四點左右寄發部位表，第一頁為最新庫存及參考未實現損益，第三頁可查已實現損益。也可使用官方 LINE 下方功能「部位查詢」查詢部位及參考未實現損益。

- 原chat回答: 沒問題，您確定好再通知就可以了~

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:53087be3d1

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0077 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 不好意思、另外請教一下有沒有關於cbas 推薦的書籍資料或網站可以學習參考😅

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 這裡有一些基本的文章建議您可以先閱讀 [URL] [URL]

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:1a224518c7

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0078 [交易/下單] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 不好意思，可以錄音了

- Word所述: 依手冊，CBAS 有兩種交易指示方式：官方帳號內「交易指示表格」或在對話區寫明指示文字。文字指示需清楚寫明買賣別（買進/進/B/Buy 或 賣出/出/S/Sell）、可轉債代號/名稱、張數與價格，例如「288701 buy 5@102」。人工下單無法確保刪改單即時性，請預留刪改時間。

- 原chat回答: **今日投標截止** 標的: 康普四47394 截止日: 2025/12/04

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:e58dd1375a

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0079 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 不好意思，我媽媽手術還沒出來，現在可以接電話

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 不好意思，剛臨時有點事情耽擱，請問您現在方便通電話嗎

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:683de9a363

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0080 [開戶/綁定] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 不好意思，我忘記密碼了，能否先用紙本的方式，以及如何變換密碼，謝謝🙏

- Word所述: 依手冊，自然人開戶需本人與被授權人身分證及第二身分證明文件、銀行存摺封面影本、集保存摺封面影本；法人另需公司登記/授權等文件。開戶完成約需兩週，銀行和印時間較不確定；完成後會收到兩份密碼條，官方 LINE 加入後請填開戶大名與留存 Mail 進行綁定。若急需下單，請洽交易室/專人協助。

- 原chat回答: 紙本的可以，但你要去我們台中的分點臨櫃辦喔

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:46c5cc74f6

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0081 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 不好意思，請問這週四（4/30）下午兩點左右方便嗎？

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 方便跟您約14:30嗎，怕結帳太晚，會讓您等

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:236ff2f9b4

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0082 [可轉債知識] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 不是100?

- Word所述: 依手冊，CB 發行後滿三個月之翌日起至到期日止可申請轉換；轉換股數可用 100,000 ÷ 轉換價格估算。轉換程序需聯絡所屬證券商分公司，攜帶集保存摺及原留印鑑辦理，約 3–5 個工作天，實際依股務代理程序為準。

- 原chat回答: CB 2025/9/20 賣回，賣回價102.01

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:707c0cca63

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0083 [非CBAS範圍] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 不是在競拍截止日前就會知道轉換價嗎?例如33035，33466

- Word所述: 本服務主要回答 CBAS 開戶、報價、交易、扣款與可轉債資產交換相關問題；一般 CB 競拍、證券資料證明或非 CBAS 業務，請洽客戶所屬證券營業員/分公司。

- 原chat回答: 有公告的都在這裡 詢圈公告或是競拍公告裡面的pdf檔案裏面有 我們有看到幾乎都會更新，這裡的沒有的就沒有了

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:3be9139058

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0084 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 不知這樣可否？麻煩了

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 您有簽名的地方也幫我們蓋個章，有蓋章的也幫忙簽個名

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:0608487243

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0085 [開戶/綁定] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 不能和公司爭取和分戶帳一樣用ATM核印嗎？

- Word所述: 依手冊，自然人開戶需本人與被授權人身分證及第二身分證明文件、銀行存摺封面影本、集保存摺封面影本；法人另需公司登記/授權等文件。開戶完成約需兩週，銀行和印時間較不確定；完成後會收到兩份密碼條，官方 LINE 加入後請填開戶大名與留存 Mail 進行綁定。若急需下單，請洽交易室/專人協助。

- 原chat回答: 您的客戶被退件銀行只註記"其他錯誤"，若要確認錯誤原因需待紙本退回到我們手上，銀行通常會手寫註記原因在原文件上

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:8ef13fa028

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0086 [開戶/綁定] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 中午或下午時至統一新台中 簽屬創業板這樣的話你們來的及作業嗎?

- Word所述: 依手冊，自然人開戶需本人與被授權人身分證及第二身分證明文件、銀行存摺封面影本、集保存摺封面影本；法人另需公司登記/授權等文件。開戶完成約需兩週，銀行和印時間較不確定；完成後會收到兩份密碼條，官方 LINE 加入後請填開戶大名與留存 Mail 進行綁定。若急需下單，請洽交易室/專人協助。

- 原chat回答: 要看新台中那邊審核狀況喔。如果他們看文件都齊全，直接掃描給我們就可以做

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:096d04d288

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0087 [庫存/成交通知] risk=low suggestion=approve

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 之前有變更吧？

- Word所述: 依手冊，當天有成交約下午三點寄發「當日成交明細」，內含新作權利金、應收應付交割資訊及已實現損益；下午三點半/四點左右寄發部位表，第一頁為最新庫存及參考未實現損益，第三頁可查已實現損益。也可使用官方 LINE 下方功能「部位查詢」查詢部位及參考未實現損益。

- 原chat回答: 目前我們的是舊資料，我們也順便通知一下

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:bb445658eb

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0088 [交易/下單] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 之前的兩筆也續做呀，可以一起錄音

- Word所述: 依手冊，CBAS 有兩種交易指示方式：官方帳號內「交易指示表格」或在對話區寫明指示文字。文字指示需清楚寫明買賣別（買進/進/B/Buy 或 賣出/出/S/Sell）、可轉債代號/名稱、張數與價格，例如「288701 buy 5@102」。人工下單無法確保刪改單即時性，請預留刪改時間。

- 原chat回答: 好的 那我們就準備處理合約，待處理好跟你錄音

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:c9a6207fb7

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0089 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 之後調查資料會是什麼格式呢？

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: [ID] 這個客戶今天可以下62843，變成不能下84422了....

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:4721b518f7

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0090 [扣款/交割] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 也請銀行打給你們專員蔡先生問是否可以

- Word所述: 依手冊，成交扣款為 T+2 日；若帳上無法扣到款項，早上會另行通知客戶將交割款匯入指定帳號。扣款授權尚未完成或急需交易時，須以匯款或轉帳方式交割。涉及客戶實際交割金額或帳務狀態，Bot 不直接回答金額，需轉由結算/專人確認。

- 原chat回答: 這部分不好意思，客戶的留存的簽名是否成功不是我們說得算，我們都是寄去銀行與票交所請他們核印

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:675c6b7abc

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0091 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 了解 那人工單 有限額嗎?

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 會依據個別標的視情況，如有限額會跟您先說

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:6d059ff84d

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0092 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 了解，單面列印也行吧？超商好像不能印雙面

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 已收到您的資料，我們會盡快幫您處裡。

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:2b280a7866

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0093 [庫存/成交通知] risk=low suggestion=approve

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 亞通四還可以拆嗎？

- Word所述: 依手冊，當天有成交約下午三點寄發「當日成交明細」，內含新作權利金、應收應付交割資訊及已實現損益；下午三點半/四點左右寄發部位表，第一頁為最新庫存及參考未實現損益，第三頁可查已實現損益。也可使用官方 LINE 下方功能「部位查詢」查詢部位及參考未實現損益。

- 原chat回答: 不好意思 61794沒有喔，如有再通知您

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:7b32a907d6

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0094 [庫存/成交通知] risk=low suggestion=approve

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 今天47721台特化收125元， 貴公司傳給我的部位表，寫收123元， 是否有誤?

- Word所述: 依手冊，當天有成交約下午三點寄發「當日成交明細」，內含新作權利金、應收應付交割資訊及已實現損益；下午三點半/四點左右寄發部位表，第一頁為最新庫存及參考未實現損益，第三頁可查已實現損益。也可使用官方 LINE 下方功能「部位查詢」查詢部位及參考未實現損益。

- 原chat回答: 才剛陸續寄出，目前應該還沒寄給您，您點到的應該是昨天的日期

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:3ec61868b4

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0095 [可轉債/拆解] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 今天可以拆哲固ㄧ？

- Word所述: 依手冊，CB 發行日上市（櫃）屆滿 6 個交易日可拆解；個別標的實際日期仍需以官方/報價資訊與發行條件為準。

- 原chat回答: 今天可拆解 64512 34341 68541

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:7b32a907d6

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0096 [可轉債/拆解] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 今天有可拆解的嗎？

- Word所述: 依手冊，CB 發行日上市（櫃）屆滿 6 個交易日可拆解；個別標的實際日期仍需以官方/報價資訊與發行條件為準。

- 原chat回答: 今天無，這禮拜新拆解標的 : 大聯大E1 370201(1/21)、十銓四 49674(1/22)

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:4a3dcb06f0

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0097 [非CBAS範圍] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 今天有競拍的嗎?

- Word所述: 本服務主要回答 CBAS 開戶、報價、交易、扣款與可轉債資產交換相關問題；一般 CB 競拍、證券資料證明或非 CBAS 業務，請洽客戶所屬證券營業員/分公司。

- 原chat回答: 33763 新日興三 8/8~8/12 36913 碩禾三 8/15~8/19

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:ebe3a2563f

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0098 [非CBAS範圍] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 今天有競拍的截標日標的嗎?

- Word所述: 本服務主要回答 CBAS 開戶、報價、交易、扣款與可轉債資產交換相關問題；一般 CB 競拍、證券資料證明或非 CBAS 業務，請洽客戶所屬證券營業員/分公司。

- 原chat回答: 6425 64251 易發一 9/25-9/27競拍 6863 68631 永道一KY 9/25-9/27競拍 6197 61973 佳必琪三 9/25-9/27競拍

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:ebe3a2563f

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0099 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 今天的 要到下午幾點??

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 家怡抱歉，我忘記今天下午我們有課程，5：00下課回來馬上給你

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:93c4bebeb4

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0100 [可轉債/拆解] risk=low suggestion=edit/approve

- approve: [ ] yes  [v ] edit  [ ] reject

- 客戶問題: 今天那些當日掛牌?

- Word所述: 依手冊，CB 發行日上市（櫃）屆滿 6 個交易日可拆解；個別標的實際日期仍需以官方/報價資訊與發行條件為準。

- 原chat回答: 今天66241萬年清一 掛牌 7/12可以拆

- 我edit過後的回答: 可至我們CBAS官網做查詢

- source_ref: history_csv:ebe3a2563f

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0101 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 他們好像不太清楚後續怎麼處理。

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 請您現場稍後一下，他們會進行核印作業

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:c5c099927c

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0102 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 他連發兩檔?

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 更正 6/17是35831 6/26是35832

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:6ca1cba8f1

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0103 [KYC/開戶] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 但可以早上固定去查詢幾次 讓失敗的不要出現

- Word所述: 依手冊，KYC（風險屬性等級）若有異動或未達積極型，不可承作可轉債資產交換選擇權（CBAS）。線上重作 KYC 須間隔七天；可從 e指發 APP「統一專區→KYC評估」或統一證券官網線上 KYC 評估作業更新。是否已符合承作資格仍需以系統/專人查核結果為準。

- 原chat回答: 不過客戶也不會一直去查KYC阿，應該還好

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:4721b518f7

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0104 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 但如果券在永豐 可以撥去你家嗎?

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 永豐的好像是可以 可以跟永豐營業員確認看看

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:cf62b8567e

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0105 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 但怎麼只有33035沒有33466

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 33035/62(更正) 33466/38.8 貼到收盤價

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:3be9139058

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0106 [開戶/綁定] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 但是我沒有拿到密碼函怎麼進去呢？

- Word所述: 依手冊，自然人開戶需本人與被授權人身分證及第二身分證明文件、銀行存摺封面影本、集保存摺封面影本；法人另需公司登記/授權等文件。開戶完成約需兩週，銀行和印時間較不確定；完成後會收到兩份密碼條，官方 LINE 加入後請填開戶大名與留存 Mail 進行綁定。若急需下單，請洽交易室/專人協助。

- 原chat回答: 兩個方法補發密碼: 1. 臨櫃辦理 2. 我傳文件給你，你簽完名字寄回來給我們

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:03bed70419

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0107 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 住在台中市北屯區，那個據點比較方便呢？

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 台中我們有兩個分公司 台中市西區五權西路一段257號3樓 台中市西屯區文心路二段201號8樓

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:4ae2fade4d

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0108 [庫存/成交通知] risk=low suggestion=approve

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 你們做好是不是會給我一個序號 我要通知群益?

- Word所述: 依手冊，當天有成交約下午三點寄發「當日成交明細」，內含新作權利金、應收應付交割資訊及已實現損益；下午三點半/四點左右寄發部位表，第一頁為最新庫存及參考未實現損益，第三頁可查已實現損益。也可使用官方 LINE 下方功能「部位查詢」查詢部位及參考未實現損益。

- 原chat回答: 對，但這筆序號整點上傳一次，11點後再請您通知群益撥券看看

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:cf62b8567e

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0109 [可轉債/拆解] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 你們合勤五可以拆解嗎？

- Word所述: 依手冊，CB 發行日上市（櫃）屆滿 6 個交易日可拆解；個別標的實際日期仍需以官方/報價資訊與發行條件為準。

- 原chat回答: 和勤五 不行喔T8我們公司沒有辦法做

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:cab93c7e56

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0110 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 你好 現在官網異常？

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 您好，目前其他人使用正常，方便捷圖異常畫面嗎

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:1435a02fb0

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0111 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 你好 請問該怎麼後續呢

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 不好意思 我們資料還沒傳完 現在讀不了 晚點再上來讀取即可

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:ec83d5eca0

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0112 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ v] edit  [ ] reject

- 客戶問題: 你好 ，請問要變更通訊地址的話 要怎麼更改呢

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 填寫基本變更書+簽名，您目前的通訊地址為新北市新店區順安街，如需要變更，可以先提供給我們，我們幫您做填寫，您只要列印出來簽名並寄給我們即可

- 我edit過後的回答: 填寫基本變更書+簽名，您只要列印出來簽名並寄給我們即可

- source_ref: history_csv:9d62c146ec

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0113 [開戶/綁定] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 你好, 如上圖~ 因為我現在正在上班, 是會用電話聯絡還是加line呢?

- Word所述: 依手冊，自然人開戶需本人與被授權人身分證及第二身分證明文件、銀行存摺封面影本、集保存摺封面影本；法人另需公司登記/授權等文件。開戶完成約需兩週，銀行和印時間較不確定；完成後會收到兩份密碼條，官方 LINE 加入後請填開戶大名與留存 Mail 進行綁定。若急需下單，請洽交易室/專人協助。

- 原chat回答: 預計會請統一證 敦南分公司的人員聯繫您，方便提供您的大名與連絡電話嗎

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:857b2cf067

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0114 [可轉債/拆解] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 你好請問 一般來說超過轉換價30% 30個營業日 公司可以提前贖回 但如果他達到這個條件 又跌回去30%以下這樣會重算這個條件嗎

- Word所述: 依手冊，CB 發行日上市（櫃）屆滿 6 個交易日可拆解；個別標的實際日期仍需以官方/報價資訊與發行條件為準。

- 原chat回答: 您好，提供某一CB發行辦法給您參考，近年新掛牌的CB發行辦法條件內容多為一致

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:a4b2bfb361

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0115 [可轉債/拆解] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 你好👋 想請問一下 如果我們拆解的保瑞三 要轉換 確切的手續是什麼呢？

- Word所述: 依手冊，CB 發行日上市（櫃）屆滿 6 個交易日可拆解；個別標的實際日期仍需以官方/報價資訊與發行條件為準。

- 原chat回答: 跟我們做實物履約，可參考這篇連結的說明 [URL]

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:505a64675a

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0116 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 來億二不能改價?

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 您應該改過了，方便截圖不能改價的畫面嗎

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:c3f716d662

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0117 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 全部都是嗎??

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 是的，我們有分四筆解回，只要一有券就會撥給您們

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:93c4bebeb4

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0118 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 其他的有嗎 少量也可以QQ

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: T5/T6的過一兩天我們再評估一次您的需求喔，T7以上就是確定不會有了

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:096d04d288

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0119 [創新板] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 其他間都可以直接下了

- Word所述: 依手冊，創新板標的可轉債需先簽署創新板風險預告書，並符合兩年以上證券交易經驗及財力/所得條件之一。是否可承作仍需以實際文件與審核結果為準。

- 原chat回答: 還是需要簽署創新板風險預告書才能下喔，只是不用再附財力了~

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:a8cba138ab

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0120 [CBAS設定/操作] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 再15 可以嗎

- Word所述: 依手冊，客戶需先完成開戶、KYC 符合積極型、取得密碼並加入官方 LINE（LINE ID: PSC.CBAS），以開戶大名與留存 Mail 完成綁定。首次登入請先進統一 e指發或 e統金變更密碼，再進 CBAS 資訊網；後續可透過 LINE 功能查詢報價、部位、庫存與交易相關資訊。

- 原chat回答: 好的我幫您設定，您星期一可以下

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:4a3dcb06f0

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0121 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 剛剛看到你測試可以

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 好，再請您先人工指示，不好意思

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:ee47c917ee

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0122 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 卷如果在國泰證 可以做235撥券嗎？

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 可以，請您在提供國泰證的集保存摺封面，或e存摺封面

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:79ef29e592

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0123 [可轉債/拆解] risk=low suggestion=edit/approve

- approve: [ ] yes  [ v] edit  [ ] reject

- 客戶問題: 另外只要有擔保的話 一定都能拆解嗎？

- Word所述: 依手冊，CB 發行日上市（櫃）屆滿 6 個交易日可拆解；個別標的實際日期仍需以官方/報價資訊與發行條件為準。

- 原chat回答: 不一定，有些發行金額很小，我們也會用完。

- 我edit過後的回答: 不一定，還是得依我們當下的情況為主

- source_ref: history_csv:2688f16aaf

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0124 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 可以 申請匯到我凱基的戶頭嗎

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 需要先變更基本資料將集保改為凱基，才能匯撥到凱基

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:f1d7b0f3b5

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0125 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 可以 請打

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 議價單據編號10001，整點轉檔一次，12:15後可以撥券

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:56e98e063b

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0126 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 可以了 感恩

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 三重營業員之蘭 可能會再跟您聯絡 ，應該也是打個電話走流程這樣，我有跟他說您不是本人了

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:6ca1cba8f1

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0127 [可轉債知識] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 可以六換五嗎?

- Word所述: 依手冊，CB 發行後滿三個月之翌日起至到期日止可申請轉換；轉換股數可用 100,000 ÷ 轉換價格估算。轉換程序需聯絡所屬證券商分公司，攜帶集保存摺及原留印鑑辦理，約 3–5 個工作天，實際依股務代理程序為準。

- 原chat回答: 主旨： 公告世紀鋼股份有限公司國內第六次無擔保轉換公司債轉換公司債(簡稱：世紀鋼六，代碼：99586)發行公司行使債券贖回權暨訂於113年04月15日終止櫃檯買賣等相關事宜。

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:35fd570bf1

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0128 [非FAQ/閒聊] risk=low suggestion=reject

- approve: [ ] yes  [ v] edit  [ ] reject

- 客戶問題: 可以問你一下，要什麼樣的資格才能夠參加 CB詢價圈購呢？

- Word所述: 這筆較像閒聊、活動通知或非標準客服知識，不建議納入 FAQ。

- 原chat回答: 這我們也不太清楚，可以請教您的銷售人員

- 我edit過後的回答: 這個還請詢問您的證券業務員

- source_ref: history_csv:2033647c77

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0129 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 可以嗎？這會不會造成您們不方便～～

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 妳是我們重要的夥伴，客戶還給你ok的

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:8ef13fa028

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0130 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 可以多給嗎？

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: ❌ 查詢失敗 ━━━━━━━━━━━━━━ 資訊不完整：缺少標的 ━━━━━━━━━━━━━━ 請確認標的名稱後重新輸入。

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:175dbcd981

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0131 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 可以幫內湖客戶看一下嗎？

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 我作為一個智能助手，無法直接訪問您公司的客戶資料或任何實際的數據庫。我建議您使用您的內部系統或與相關部門聯繫，以安全合規的方式查詢內湖客戶的相關信息。 如果有其他問題或需要在查找資料的過程中需要理解的信息，請隨時告訴我，我會盡力提供幫助。

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:92608ed080

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0132 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 可以幫忙問一下這次出國的esim 商有沒有擋ip

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 不好意思，因資安需求，境外目前還是只有開放[日本、美國、加拿大、澳洲、紐西蘭、韓國]

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:626df58fe9

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0133 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 可以幫我查一下是什麼問題嗎？

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 已經撥券了，請營業員再確定一下

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:9d5ad7bb87

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0134 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 可以延期到什麼時候？

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 最長延到8/9 就補這幾天的利息

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:d9835293c6

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0135 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 可以改電話聯繫嗎

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 不好意思，我們盤中目前較忙，請問有什麼事可以協助您嗎

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:013702c2ce

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0136 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 可以是網銀帳戶截圖嗎

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 可以是網銀截圖，我們會請三重營業員跟您聯絡，請問您的連絡電話與方便聯絡的時間

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:59b177d057

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0137 [CBAS設定/操作] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 可以的話都需要15

- Word所述: 依手冊，客戶需先完成開戶、KYC 符合積極型、取得密碼並加入官方 LINE（LINE ID: PSC.CBAS），以開戶大名與留存 Mail 完成綁定。首次登入請先進統一 e指發或 e統金變更密碼，再進 CBAS 資訊網；後續可透過 LINE 功能查詢報價、部位、庫存與交易相關資訊。

- 原chat回答: 61255 提供您15，已設定好

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:3c2d4154c0

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0138 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 可以給10-20嗎

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 26417目前滿額，我們晚點再確定一下

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:4a3dcb06f0

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0139 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 可以請早上嗎？

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 請問您方便接電話的時間，因目前已接近中午

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:c87d44a78f

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0140 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 可是當天的怎麼還沒出來

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 當天的要等結帳，會晚點出來不好意思

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:aea4977846

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0141 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 可直接透過手機解鎖? 或要使用電腦? 因剛有試，但失敗

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 可以透過手機，您可以再試試看，如有不確定可以截圖失敗畫面給我們

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:fbd6460c54

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0142 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 哪裡的右邊?

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 是，有時出現錯誤404 有時恢復

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:4721b518f7

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0143 [KYC/開戶] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 嗨想請教一下這個，我好像沒收到KYC到期通知信，然後我上網站要做，它說要下載電子憑證，找不到在哪下載QQ 有空可以指引一下嗎

- Word所述: 依手冊，KYC（風險屬性等級）若有異動或未達積極型，不可承作可轉債資產交換選擇權（CBAS）。線上重作 KYC 須間隔七天；可從 e指發 APP「統一專區→KYC評估」或統一證券官網線上 KYC 評估作業更新。是否已符合承作資格仍需以系統/專人查核結果為準。

- 原chat回答: 妳可以到統一證券首頁，找到[憑證e總管] 試試下載

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:8efe177a0e

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0144 [非FAQ/閒聊] risk=low suggestion=reject

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 固定T6沒有? 還是每檔都可以問問看

- Word所述: 這筆較像閒聊、活動通知或非標準客服知識，不建議納入 FAQ。

- 原chat回答: 還是可以問問喔，但是機率不太高~

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:7383321dad

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0145 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 在哪裡簽呢？

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 統一e指發 ---功能總覽---我的---線上簽屬---期貨簽屬---第13 或洽您的期貨營業員詢問

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:2033647c77

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0146 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 大樹二有下嗎？

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 有 64692大樹二 <> B*10@100.1

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:7b32a907d6

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0147 [扣款/交割] risk=low suggestion=edit/approve

- approve: [ ] yes  [ v] edit  [ ] reject

- 客戶問題: 大約幾點入帳？

- Word所述: 依手冊，成交扣款為 T+2 日；若帳上無法扣到款項，早上會另行通知客戶將交割款匯入指定帳號。扣款授權尚未完成或急需交易時，須以匯款或轉帳方式交割。涉及客戶實際交割金額或帳務狀態，Bot 不直接回答金額，需轉由結算/專人確認。

- 原chat回答: 您好，我們9點會送出款資料給銀行，銀行會依照作業批次進行作業，若無問題的話大約都是9:30~10:00間完成

- 我edit過後的回答: 您好，我們9點會送出款資料給銀行，銀行會依照作業批次進行作業，若無問題的話大約都是9:30~10:00間完成

- source_ref: history_csv:e4196b88cc

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0148 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 好 可以了 感謝🙏

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 剛才來電詢問通ip事項 建議: 用證券相同規範來看待規定

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:6388168e08

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0149 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 好 是打給王董本人的手機嗎?

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 對，當初留存的連絡電話為[PHONE]

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:4255a42bcd

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0150 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 好 網頁也可以填嗎?

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 可以，如網頁遇到不能填寫的狀況，就可以去統一E指發上做更新

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:c3f716d662

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0151 [開戶/綁定] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 好 謝謝 這種多久會鎖一次？ 要多久提醒你們解鎖

- Word所述: 依手冊，自然人開戶需本人與被授權人身分證及第二身分證明文件、銀行存摺封面影本、集保存摺封面影本；法人另需公司登記/授權等文件。開戶完成約需兩週，銀行和印時間較不確定；完成後會收到兩份密碼條，官方 LINE 加入後請填開戶大名與留存 Mail 進行綁定。若急需下單，請洽交易室/專人協助。

- 原chat回答: 我們收到疑似洗錢高風險的通知 就會先鎖了 如果您有收到通知 後續盡職查訪表都簽核完 可以跟我們說要解鎖

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:e4196b88cc

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0152 [開戶/綁定] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 好,可以給我他的聯絡電話嗎

- Word所述: 依手冊，自然人開戶需本人與被授權人身分證及第二身分證明文件、銀行存摺封面影本、集保存摺封面影本；法人另需公司登記/授權等文件。開戶完成約需兩週，銀行和印時間較不確定；完成後會收到兩份密碼條，官方 LINE 加入後請填開戶大名與留存 Mail 進行綁定。若急需下單，請洽交易室/專人協助。

- 原chat回答: 陳瓊霞 她說妳應該有她的line [PHONE]分機3868

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:2033647c77

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0153 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 好了完成你可以開啟了

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 要等主管簽完，還要稍等，也要麻煩您跟客戶解釋一下

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:2253b42c23

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0154 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 好像沒有可以看

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 是的，這是excel檔案，請幫用電腦開開看

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:4b6cf7bbde

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0155 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 好可惜喔 那以後 可以許願 cbas資訊網多些功能嗎 ? 說實話你們這資訊網做得太棒了 一定要按讚

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 這是一定要的，記得多幫我們推廣

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:683de9a363

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0156 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 好喔...還有我可以先登錄cbas的看一看嗎？

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 要開好才能看 不好意思 您可以先看其他資料

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:72c479e9aa

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0157 [交易/下單] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 好的 那你在跟我說怎麼做 感謝

- Word所述: 依手冊，CBAS 有兩種交易指示方式：官方帳號內「交易指示表格」或在對話區寫明指示文字。文字指示需清楚寫明買賣別（買進/進/B/Buy 或 賣出/出/S/Sell）、可轉債代號/名稱、張數與價格，例如「288701 buy 5@102」。人工下單無法確保刪改單即時性，請預留刪改時間。

- 原chat回答: 跟後台拿235表單，我們跟您電話錄音後會給您單據編號，在請後台匯撥即可， 但是這已經200多元這樣沒有槓桿效果ㄝ

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:6831115cd4

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0158 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 好的 那我先排可以嗎

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 好的還請您見諒 請留下大名與行動電話我們請葉育與您聯繫

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:1bff32832a

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0159 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 好的, 先幫我保留好嗎? 感恩

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 好，但有客戶若要使用會先問過您

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:ebe3a2563f

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0160 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 好的謝謝，郵件會恢復嗎？

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 昨日有正常產出且有寄出一半以上，稍後需要查明為甚麼會卡住

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:9ad1addea3

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0161 [KYC/開戶] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 好👌，7日後重做！ （不知道，填完會是成長型，不是積極型…？

- Word所述: 依手冊，KYC（風險屬性等級）若有異動或未達積極型，不可承作可轉債資產交換選擇權（CBAS）。線上重作 KYC 須間隔七天；可從 e指發 APP「統一專區→KYC評估」或統一證券官網線上 KYC 評估作業更新。是否已符合承作資格仍需以系統/專人查核結果為準。

- 原chat回答: 在做完的時候會有畫面提示您這次評估的結果，若不是您預期的，可以不要送出再重做

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:00bbb67f57

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0162 [權利金/報價] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 如果剩6個月的,可以賭嗎?聽說有的快到期,會拉抬漲一波?

- Word所述: 依手冊，權利金＝[(成交價格－100)+百元報價]×1000，實際金額視成交價格與當天百元報價而定。若 CB 買在 100 元以下，成交總金額與成交張數×100,000 的差額可作為權利金減項；若計算後權利金為負，最低權利金為每張 100 元。百元價主要反映利息與手續費等因素，報價請以 CBAS 報價表/系統為準。

- 原chat回答: 這很難說會不會中獎，所以還是審慎評估喔

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:14bec1fb1a

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0163 [開戶/綁定] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 如果可以 我想爭取看看🥹

- Word所述: 依手冊，自然人開戶需本人與被授權人身分證及第二身分證明文件、銀行存摺封面影本、集保存摺封面影本；法人另需公司登記/授權等文件。開戶完成約需兩週，銀行和印時間較不確定；完成後會收到兩份密碼條，官方 LINE 加入後請填開戶大名與留存 Mail 進行綁定。若急需下單，請洽交易室/專人協助。

- 原chat回答: 您的客戶被退件銀行只註記"其他錯誤"，若要確認錯誤原因需待紙本退回到我們手上，銀行通常會手寫註記原因在原文件上

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:8ef13fa028

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0164 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 如果可以的話

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 早，這檔評估中，我們要確認一下，不好意思

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:ba07bd22b3

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0165 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 如果寄給我內容都一樣，這份我直接彩色印出來就可以了。 應該不用寄給我了。麻煩幫忙更正一下🙏

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 那我幫您再重印一份加蓋章給您，到時候就不掛號，再麻煩您去印出來

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:5e002071c8

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0166 [開戶/綁定] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 如果我臨櫃變更的話 下週就會生效嗎？

- Word所述: 依手冊，自然人開戶需本人與被授權人身分證及第二身分證明文件、銀行存摺封面影本、集保存摺封面影本；法人另需公司登記/授權等文件。開戶完成約需兩週，銀行和印時間較不確定；完成後會收到兩份密碼條，官方 LINE 加入後請填開戶大名與留存 Mail 進行綁定。若急需下單，請洽交易室/專人協助。

- 原chat回答: 臨櫃的話，分公司設定完就生效了

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:537157d673

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0167 [可轉債知識] risk=low suggestion=edit/approve

- approve: [ ] yes  [v ] edit  [ ] reject

- 客戶問題: CBAS如果我要換成現股 要怎麼做....沒用過

- Word所述: 依手冊，CB 發行後滿三個月之翌日起至到期日止可申請轉換；轉換股數可用 100,000 ÷ 轉換價格估算。轉換程序需聯絡所屬證券商分公司，攜帶集保存摺及原留印鑑辦理，約 3–5 個工作天，實際依股務代理程序為準。

- 原chat回答: 那要先實物履約，券到您的集保後再向您的營業員詢問轉股流程~

- 我edit過後的回答: 那要先實物履約，券到您的集保後再向您的營業員詢問轉股流程~

- source_ref: history_csv:aea4977846

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0168 [庫存/成交通知] risk=low suggestion=approve

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 如果有的話要在哪裡看呢？

- Word所述: 依手冊，當天有成交約下午三點寄發「當日成交明細」，內含新作權利金、應收應付交割資訊及已實現損益；下午三點半/四點左右寄發部位表，第一頁為最新庫存及參考未實現損益，第三頁可查已實現損益。也可使用官方 LINE 下方功能「部位查詢」查詢部位及參考未實現損益。

- 原chat回答: 目前大部分的時候沒有收三個月提前解約罰金，若有要收會另外事先跟客戶通知

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:7f386c76e6

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0169 [交易/下單] risk=low suggestion=edit/approve

- approve: [ ] yes  [ v] edit  [ ] reject

- 客戶問題: 如果有續要怎麼做

- Word所述: 依手冊，CBAS 有兩種交易指示方式：官方帳號內「交易指示表格」或在對話區寫明指示文字。文字指示需清楚寫明買賣別（買進/進/B/Buy 或 賣出/出/S/Sell）、可轉債代號/名稱、張數與價格，例如「288701 buy 5@102」。人工下單無法確保刪改單即時性，請預留刪改時間。

- 原chat回答: 這邊通知我們就可以了，收盤後會跟您錄音

- 我edit過後的回答: 這邊通知我們就可以了，我們會起新的契約並重新計算應收權利金

- source_ref: history_csv:c154c7e3de

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0170 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 委托查詢又壞了？

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 回報廠商中，如您需要刪減單再跟我們講，不好意思

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:c3f716d662

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0171 [非CBAS範圍] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 富旺CB雖然溢價105%發行，雖然符合詢圈承銷，但該公司是以競拍承銷發行的。 請問有詢圈資格承銷仍是可選擇競拍承銷是嗎？謝謝。

- Word所述: 本服務主要回答 CBAS 開戶、報價、交易、扣款與可轉債資產交換相關問題；一般 CB 競拍、證券資料證明或非 CBAS 業務，請洽客戶所屬證券營業員/分公司。

- 原chat回答: 富旺四 62194 您是說這個嗎

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:7c4c1caa2d

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0172 [開戶/綁定] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 對！可以掛號

- Word所述: 依手冊，自然人開戶需本人與被授權人身分證及第二身分證明文件、銀行存摺封面影本、集保存摺封面影本；法人另需公司登記/授權等文件。開戶完成約需兩週，銀行和印時間較不確定；完成後會收到兩份密碼條，官方 LINE 加入後請填開戶大名與留存 Mail 進行綁定。若急需下單，請洽交易室/專人協助。

- 原chat回答: 可以，要換銀行的話麻煩給我存摺，我幫你打文件

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:ea514d6c8b

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0173 [非FAQ/閒聊] risk=low suggestion=reject

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 已轉帳，要去分公司填表單嗎？

- Word所述: 這筆較像閒聊、活動通知或非標準客服知識，不建議納入 FAQ。

- 原chat回答: 早安，61394 實物履約已撥券

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:8f25fdbcd3

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0174 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 怎麼轉連都重複呢？

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 因為回報斷線，我們重開就會再傳送一次 還請見諒

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:19b895f99e

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0175 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 怎麼這麼晚還在上班

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 筠捷早，客戶楊宗翰 有疑似高風險，所以我們有先鎖了

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:2253b42c23

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0176 [可轉債知識] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 您之前說也可以幫忙買CB,所以有人請您們買過嗎?

- Word所述: 依手冊，CB 發行後滿三個月之翌日起至到期日止可申請轉換；轉換股數可用 100,000 ÷ 轉換價格估算。轉換程序需聯絡所屬證券商分公司，攜帶集保存摺及原留印鑑辦理，約 3–5 個工作天，實際依股務代理程序為準。

- 原chat回答: 我這裡只能做cbas(可轉換公司債資產交換)，現股的部分要洽營業員

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:14bec1fb1a

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0177 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 想在盤中的時候就可以看到了 這個差蠻多的(teardrop)

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 官網每天下午更新一次，不會及時

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:166671d9c7

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0178 [開戶/綁定] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 感恩，已經聯絡過了，因為她那一份文件一定需要正本，所以我要寄回給她。 因此順便一問，今早拍的文件是否就一併寄去，這樣貴公司就都有正本了，是嗎？

- Word所述: 依手冊，自然人開戶需本人與被授權人身分證及第二身分證明文件、銀行存摺封面影本、集保存摺封面影本；法人另需公司登記/授權等文件。開戶完成約需兩週，銀行和印時間較不確定；完成後會收到兩份密碼條，官方 LINE 加入後請填開戶大名與留存 Mail 進行綁定。若急需下單，請洽交易室/專人協助。

- 原chat回答: 是的我們會有正本，會在台中分公司作業喔

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:0608487243

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0179 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 慶豐富三可以拆嗎？

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 還有意點，但一樣需要等明天之後才能拆

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:7b32a907d6

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0180 [扣款/交割] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 應該只能去你們那裏辦?

- Word所述: 依手冊，成交扣款為 T+2 日；若帳上無法扣到款項，早上會另行通知客戶將交割款匯入指定帳號。扣款授權尚未完成或急需交易時，須以匯款或轉帳方式交割。涉及客戶實際交割金額或帳務狀態，Bot 不直接回答金額，需轉由結算/專人確認。

- 原chat回答: 好的 攜帶雙證件+集保存摺+銀行存摺

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:cf62b8567e

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0181 [KYC/開戶] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 應該可以 敦南分公司嗎

- Word所述: 依手冊，KYC（風險屬性等級）若有異動或未達積極型，不可承作可轉債資產交換選擇權（CBAS）。線上重作 KYC 須間隔七天；可從 e指發 APP「統一專區→KYC評估」或統一證券官網線上 KYC 評估作業更新。是否已符合承作資格仍需以系統/專人查核結果為準。

- 原chat回答: 8712-4668 請客戶協助您解鎖，載重新登錄做kyc變更

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:4dff13300d

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0182 [可轉債/拆解] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 應該說 無擔保轉換公司債 就都是不可以拆解的，對嗎

- Word所述: 依手冊，CB 發行日上市（櫃）屆滿 6 個交易日可拆解；個別標的實際日期仍需以官方/報價資訊與發行條件為準。

- 原chat回答: 有擔.無擔都可以拆 但是也需要看標的tcri的等級，所以才問哪一檔

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:68394430da

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0183 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 我上個月有搬家，新地址為;台北市士林區芝玉路一段226號9樓之二。請問原來在貴公司登錄的基本資料是否需更新，需要哪些程序？

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 宗燦大哥好，我們再寄回郵給您簽名，幫您變更 通訊地址

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:f63f72854e

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0184 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 我今天開始 一二三四五 然後下禮拜一二三四五 都在日本 可以麻煩你們打我日本電話嗎 然後235單 我會請我媽拿我印章 去統一寫 到時候 再請她打電話跟你們要 單據編號 這樣可以嗎

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 不好意思，因為我們要打建檔時留存的電話

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:56e98e063b

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0185 [開戶/綁定] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 我們後台說 對帳單一定是紙本對嗎？

- Word所述: 依手冊，自然人開戶需本人與被授權人身分證及第二身分證明文件、銀行存摺封面影本、集保存摺封面影本；法人另需公司登記/授權等文件。開戶完成約需兩週，銀行和印時間較不確定；完成後會收到兩份密碼條，官方 LINE 加入後請填開戶大名與留存 Mail 進行綁定。若急需下單，請洽交易室/專人協助。

- 原chat回答: 部位表是讓客戶知道目前部位損益如何，每天用mail寄出，但部位表不等於對帳單，如客戶需要對帳單，需自行私訊我們

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:e4196b88cc

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0186 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 我傳封面給你嗎？

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 要城中後台幫你變更，所以還是需要城中業務員協助處理

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:3222b45f66

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0187 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 我先看一下怎麼填

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 單據編號由我們提供，其他欄位就是按照範例

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:3a7fbc4d06

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0188 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 我剛找沒收到捏 可能那時候信箱滿了 可以再寄一次嗎

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 早，有客戶反映網頁右邊的圖跳不出來

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:4721b518f7

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0189 [開戶/綁定] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 我印象中你們會打電話確認，我能多留一隻手機?

- Word所述: 依手冊，自然人開戶需本人與被授權人身分證及第二身分證明文件、銀行存摺封面影本、集保存摺封面影本；法人另需公司登記/授權等文件。開戶完成約需兩週，銀行和印時間較不確定；完成後會收到兩份密碼條，官方 LINE 加入後請填開戶大名與留存 Mail 進行綁定。若急需下單，請洽交易室/專人協助。

- 原chat回答: 請您自設一個群組，再把我們官網line加入

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:8c75ab04db

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0190 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 我只是想知道 這樣以後介紹朋友開才可以跟他們說流程

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 原則上到分公司辦理會傾向希望有證券戶，到總公司可以

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:7383321dad

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0191 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 我可以在線上登錄集保

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 要城中後台幫你變更，所以還是需要城中業務員協助處理

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:3222b45f66

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0192 [開戶/綁定] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [v ] reject

- 客戶問題: 我可以換銀行吧？

- Word所述: 依手冊，自然人開戶需本人與被授權人身分證及第二身分證明文件、銀行存摺封面影本、集保存摺封面影本；法人另需公司登記/授權等文件。開戶完成約需兩週，銀行和印時間較不確定；完成後會收到兩份密碼條，官方 LINE 加入後請填開戶大名與留存 Mail 進行綁定。若急需下單，請洽交易室/專人協助。

- 原chat回答: 可以，要換銀行的話麻煩給我存摺，我幫你打文件

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:ea514d6c8b

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0193 [開戶/綁定] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 我密碼有問題，現在要重發密碼，上面兩欄要填什麼？

- Word所述: 依手冊，自然人開戶需本人與被授權人身分證及第二身分證明文件、銀行存摺封面影本、集保存摺封面影本；法人另需公司登記/授權等文件。開戶完成約需兩週，銀行和印時間較不確定；完成後會收到兩份密碼條，官方 LINE 加入後請填開戶大名與留存 Mail 進行綁定。若急需下單，請洽交易室/專人協助。

- 原chat回答: 這個是有證券帳戶的補發密碼，我請營業員盡速聯絡您

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:7b32a907d6

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0194 [可轉債知識] risk=low suggestion=edit/approve

- approve: [ ] yes  [ v] edit  [ ] reject

- 客戶問題: 我想問一下拿到券後申請轉換通常是幾天拿到股票啊?

- Word所述: 依手冊，CB 發行後滿三個月之翌日起至到期日止可申請轉換；轉換股數可用 100,000 ÷ 轉換價格估算。轉換程序需聯絡所屬證券商分公司，攜帶集保存摺及原留印鑑辦理，約 3–5 個工作天，實際依股務代理程序為準。

- 原chat回答: 通常是5天 (會在第四天下午到券，第五天可賣)

- 我edit過後的回答: 通常是5天 (會在第四天下午到券，第五天可賣)

- source_ref: history_csv:cf62b8567e

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0195 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 我想問下我本來留在你們那邊 就是永豐的證券戶頭對嗎?

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 永豐金經紀部 9A[NUMBER] 您留的是這個

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:cf62b8567e

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0196 [開戶/綁定] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 我想詢問一下，如果有想把我公司的line也放進來，要怎麼處理呢

- Word所述: 依手冊，自然人開戶需本人與被授權人身分證及第二身分證明文件、銀行存摺封面影本、集保存摺封面影本；法人另需公司登記/授權等文件。開戶完成約需兩週，銀行和印時間較不確定；完成後會收到兩份密碼條，官方 LINE 加入後請填開戶大名與留存 Mail 進行綁定。若急需下單，請洽交易室/專人協助。

- 原chat回答: 請您自設一個群組，再把我們官網line加入

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:6e89ad16ae

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0197 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 我打過去可以嗎

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 還是您方便撥進來 2746-3801

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:d19abd8a88

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0198 [需人工補充] risk=low suggestion=needs_admin_answer

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 我找不到路徑 是從線上簽署嗎？

- Word所述: 此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。

- 原chat回答: 不好意思 要有開證券戶才能簽，您沒有開證券戶要簽紙本的

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:175dbcd981

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0199 [扣款/交割] risk=low suggestion=edit/approve

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 我是不是要轉到國泰的戶頭？

- Word所述: 依手冊，成交扣款為 T+2 日；若帳上無法扣到款項，早上會另行通知客戶將交割款匯入指定帳號。扣款授權尚未完成或急需交易時，須以匯款或轉帳方式交割。涉及客戶實際交割金額或帳務狀態，Bot 不直接回答金額，需轉由結算/專人確認。

- 原chat回答: 是的 國泰世華商業銀行仁愛分行 201****30269

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:2253b42c23

- notes: docx_rewrite_preserved_owner_md_edits

## HQA-0200 [庫存/成交通知] risk=low suggestion=approve

- approve: [ ] yes  [ ] edit  [ v] reject

- 客戶問題: 我是今天都不能用 還是之後都不行?

- Word所述: 依手冊，當天有成交約下午三點寄發「當日成交明細」，內含新作權利金、應收應付交割資訊及已實現損益；下午三點半/四點左右寄發部位表，第一頁為最新庫存及參考未實現損益，第三頁可查已實現損益。也可使用官方 LINE 下方功能「部位查詢」查詢部位及參考未實現損益。

- 原chat回答: 我們已回報廠商請求盡快修復，修復後通知您喔

- 我edit過後的回答: （若選 edit，請在此填寫；匯入時以本欄為準）

- source_ref: history_csv:a3c1aae823

- notes: docx_rewrite_preserved_owner_md_edits
