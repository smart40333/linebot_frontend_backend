import asyncio, sys, traceback
sys.path.insert(0, r'D:\Claude_Code\Hermes\LineBot\src')
from cbas_linebot.api import admin_app
async def main():
    try:
        data = await admin_app.overview_watch()
        print(data)
    except Exception:
        traceback.print_exc()
asyncio.run(main())
