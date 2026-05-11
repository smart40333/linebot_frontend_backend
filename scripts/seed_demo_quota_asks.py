from datetime import date, timedelta
from cbas_linebot.storage.db_linebot import connect

rows = [
    (0, 'W200362017', 'Demo客戶A', '16095', '大亞五', 12, 'DEMO-HERMES: 客戶問大亞五還有沒有額度，想要12張'),
    (1, 'W200362017', 'Demo客戶A', '16095', '大亞五', 8, 'DEMO-HERMES: 客戶追問大亞五可否再給8張'),
    (2, 'W200362017', 'Demo客戶A', '15142', '亞力二', 5, 'DEMO-HERMES: 詢問亞力二5張額度'),
    (3, 'W200362017', 'Demo客戶A', '11011', '台泥一乙', 20, 'DEMO-HERMES: 詢問台泥一乙20張'),
    (5, 'W200362017', 'Demo客戶A', '24552', '全新二', 10, 'DEMO-HERMES: 想問全新二10張可不可以'),
    (7, 'W200362017', 'Demo客戶A', '23291', '華泰一', 6, 'DEMO-HERMES: 華泰一詢問6張'),
    (10, 'W200362017', 'Demo客戶A', '16095', '大亞五', 15, 'DEMO-HERMES: 兩週內第三次詢問大亞五15張'),
    (12, 'W200362017', 'Demo客戶A', '24552', '全新二', 4, 'DEMO-HERMES: 全新二再問4張'),
]
with connect() as conn:
    cur = conn.cursor()
    cur.execute("DELETE FROM dbo.Quota_Asking WHERE Chat LIKE 'DEMO-HERMES:%'")
    for days_ago, cusid, name, code, code_name, qty, chat in rows:
        cur.execute(
            """
            INSERT INTO dbo.Quota_Asking
                ([Date], [CUSID], [Name], [Underlying], [HowMany], [Chat], [UnderlyingName])
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (date.today() - timedelta(days=days_ago), cusid, name, code, qty, chat, code_name),
        )
    conn.commit()
print(f"seeded {len(rows)} DEMO-HERMES quota asks")
