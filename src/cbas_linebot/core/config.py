"""Application settings.

Audit fix #5 (2026-05-06 follow-up): all secrets (DB user / password,
LINE / OpenAI / AS400 credentials) are sourced from `.env` only. The
defaults in this file are deliberately empty placeholders so a missing
`.env` produces a clear authentication error rather than silently using
a real password committed to the repo.

Two MSSQL databases live on the same server (host configured via env):
- CBAS_LineBot: bot-owned tables, primary read/write target
- CBAS:        legacy/upstream operational DB, read-only source for selected refresh/monitor jobs

AS/400 (DB2 for i) is also configured here for the daily customer-master
sync; see `features/identity/sync.py`.
"""

from __future__ import annotations

from pathlib import Path

from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(PROJECT_ROOT / ".env")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=str(PROJECT_ROOT / ".env"), extra="ignore")

    env: str = "dev"

    # LINE
    line_channel_secret: str = ""
    line_channel_token: str = ""
    line_verify_signature: bool = True

    # OpenAI
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_chat_model: str = "gpt-4o"
    openai_cheap_model: str = "gpt-4o-mini"
    # Intent routing/classification should not use the cheapest model; false
    # routing sends quota/order/account workflows into the wrong UI queues.
    openai_classifier_model: str = "gpt-4o"
    # Identity binding is high-friction and should not share the weakest/cheap
    # router by default. Override with OPENAI_IDENTITY_MODEL in .env if needed.
    openai_identity_model: str = "gpt-4.1-mini"
    openai_embedding_model: str = "text-embedding-3-small"

    # Broadcast natural-language filter LLM provider.
    # Supported values: openai, copilot_studio. Provider-specific secrets stay in .env.
    broadcast_filter_llm_provider: str = "openai"
    copilot_studio_broadcast_filter_url: str = ""
    copilot_studio_timeout_seconds: int = 90
    # 0 means use runtime current year; set THIS_YEAR only when deterministic year parsing is needed.
    this_year: int = 0
    # Backward-compatible alias for older .env files; prefer THIS_YEAR going forward.
    broadcast_filter_current_year: int = 0

    # MSSQL — bot-owned. NOTE: user / password come from .env only.
    linebot_db_server: str = ""
    linebot_db_name: str = "CBAS_LineBot"
    linebot_db_user: str = ""
    linebot_db_password: str = ""
    linebot_db_driver: str = "ODBC Driver 18 for SQL Server"

    # MSSQL — legacy. Same rule.
    cbas_db_server: str = ""
    cbas_db_name: str = "CBAS"
    cbas_db_user: str = ""
    cbas_db_password: str = ""
    cbas_db_driver: str = "ODBC Driver 18 for SQL Server"

    # AS/400 (DB2 for i) — DSN-based; user/password from .env only.
    as400_dsn: str = "PSCDB"
    as400_user: str = ""
    as400_password: str = ""

    # CSV output
    csv_output_path: str = str(PROJECT_ROOT / "csv")
    csv_encoding: str = "cp950"

    # Teams relay / Power Automate URLs (values must come from .env; never hardcode)
    teams_relay_url: str = ""
    teams_133008_url: str = ""
    teams_105070_url: str = ""

    # 133008 on-the-way inventory email output. Recipients may be overridden by .env.
    monitor_133008_output_dir: str = r"C:\Py_Project\ON_THE_WAY\output_files"
    monitor_133008_email_recipients: str = (
        "YITAN9593@uni-psg.com;P5480@uni-psg.com;FISH.CHOU@uni-psg.com;"
        "nate.wang@uni-psg.com;chantal.chu@uni-psg.com;kmjui.tsai@uni-psg.com;"
        "vanassa@uni-psg.com;IRENEHUANG@uni-psg.com;MEILAN@uni-psg.com;"
    )

    # Agent
    agent_max_tool_loops: int = 6
    recent_message_limit: int = 10
    active_task_ttl_hours: int = 24

    # Servers
    bot_host: str = "0.0.0.0"
    bot_port: int = 8000
    admin_host: str = "0.0.0.0"
    admin_port: int = 8002
    admin_url: str = "http://127.0.0.1:8002"

    @property
    def linebot_db_conn_kwargs(self) -> dict:
        return dict(
            driver=self.linebot_db_driver,
            server=self.linebot_db_server,
            user=self.linebot_db_user,
            password=self.linebot_db_password,
            database=self.linebot_db_name,
            TrustServerCertificate="yes",
        )

    @property
    def cbas_db_conn_kwargs(self) -> dict:
        return dict(
            driver=self.cbas_db_driver,
            server=self.cbas_db_server,
            user=self.cbas_db_user,
            password=self.cbas_db_password,
            database=self.cbas_db_name,
            TrustServerCertificate="yes",
        )


settings = Settings()
