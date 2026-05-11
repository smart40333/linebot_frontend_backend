"""Launch the LINE webhook server."""

from __future__ import annotations

import uvicorn

from cbas_linebot.core.config import settings


def main() -> None:
    uvicorn.run(
        "cbas_linebot.api.bot_app:app",
        host=settings.bot_host,
        port=settings.bot_port,
        reload=False,
    )


if __name__ == "__main__":
    main()
