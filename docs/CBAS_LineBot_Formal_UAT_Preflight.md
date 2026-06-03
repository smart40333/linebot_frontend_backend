# CBAS LineBot Formal UAT / Go-Live Preflight Checklist

Scope for first formal environment test:

- LINE Bot can write order CSV to the correct directory.
- LINE Bot records customer quota/security inquiries.
- Admin can reply quota quantity to the customer.
- Customer unresolved questions are retained for FAQ learning.
- Customer ID binding works.
- 133008 / 105070 monitors run formally and send Teams group-chat notifications during 08:35–13:30.

Out of current go-live scope:

- Teams confirmation writeback to Admin dashboard.
- Settlement relay automation, until FAQ/intent quality is mature enough to avoid noisy backend reviews.
- Full Admin auth hardening, as long as Admin remains internal/LAN only.

---

## 1. Process health

Startup runbook:

```text
D:\Claude_Code\Hermes\LineBot\docs\runbooks\CBAS_LineBot_Startup_Runbook.md
```

LINE Developers Console Webhook URL:

```text
https://bot.psccbas.com/webhook/line-bot
```

Run:

```powershell
D:\Claude_Code\Hermes\LineBot\scripts\uat_preflight.ps1
```

Expected:

- Bot `/health` OK.
- Bot health shows `monitor_scheduler.running=true`.
- Monitor scheduler window is `08:35` to `13:30`.
- Admin `/health` OK.
- Admin APIs reachable.
- 133008/105070 dry-run checks return without exception.

---

## 2. Order CSV smoke

Test through LINE with one safe UAT order message.

Expected:

- Bot asks final confirmation before CSV.
- If customer cancels with `不要` / `取消`, no CSV is created.
- If customer confirms, CSV is written to configured output directory.
- Bot does not send a misleading LINE success reply after CSV generation.
- Admin Orders tab shows OrderLog row with CSV path and status.

---

## 3. Quota inquiry smoke

Test through LINE:

```text
33881 有額度嗎
```

Expected:

- Bound customer inquiry is recorded in `Quota_Asking`.
- Admin quota tab shows recent inquiry.
- Clicking inquiry pre-fills CUSID/security.
- Inventory/quota decision loads.
- Admin can input actual approved quantity and send LINE reply.
- Reply format:

```text
此檔OOO（CODE）可以給您XX張額度。
```

---

## 4. FAQ learning capture smoke

Test unresolved/non-FAQ customer question.

Expected:

- MessageLog records user message and fallback/assistant response.
- FAQ Learning tab can load candidates for the day.
- Candidate remains learning-only; it is not automatically promoted to active FAQ.
- Active FAQ maintenance source is `learning_material/FAQ/cbas_faq_learning_final.md`; vector-ingestion source is `learning_material/FAQ/cbas_faq_embedding_corpus.jsonl`. Old template/review files are archived outside the active project tree.

---

## 5. Binding smoke

Expected:

- Unbound user appears in Admin overview.
- Pending identity works.
- Already-bound user cannot re-bind or overwrite binding.
- Customer search displays readonly bank/contact fields.
- Only `AuctionNofi`, `IPO_Info`, `ready_to_pay` switches are editable.

---

## 6. 133008 / 105070 monitor smoke

During 08:35–13:30:

- Bot health should show scheduler in-window after a tick.
- Admin Monitor tab can manually check both monitor codes.
- Formal send goes to Teams group chat.
- Teams message format:
  - 133008: `CBAS 在途庫存新增通知` with 商品代碼/CLN/ASW/合計/檔案.
  - 105070: `⚠️ 處置股票申請開放通知` with application stock list and email/蓋章 note.
- Duplicate successful notification for same day/event does not spam Teams.

---

## 7. Go / No-Go

Go if:

- Preflight script passes.
- Bot/Admin health OK.
- CSV path verified: `\\10.72.228.228\Users\wayne.huang\AppData\Local\CBAS\自動匯入`.
- Quota inquiry + Admin reply works with one real bound UAT user.
- 133008/105070 Teams test received.
- No `.env` secret is exposed in logs/docs/chat.

No-Go if:

- Bot health down.
- Admin health down.
- CSV path wrong.
- Duplicate webhook creates duplicate CSV.
- Monitor sends repeated duplicate Teams alerts.
- Quota reply marks DB replied before LINE push succeeds.
