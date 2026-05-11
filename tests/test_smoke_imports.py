"""Cheap smoke import test — fails loudly on syntax / import-time errors."""

from __future__ import annotations


def test_import_all():
    import cbas_linebot
    from cbas_linebot import agent, api, core, domain, features, integrations, intents, storage  # noqa: F401
    from cbas_linebot.agent import orchestrator  # noqa: F401
    from cbas_linebot.api import admin_app, bot_app  # noqa: F401
    from cbas_linebot.intents import classifier, router  # noqa: F401

    # Shared cross-cutting repos
    from cbas_linebot.storage.repos import (  # noqa: F401
        handoff_log, llm_run, message_log, task, tool_call_log,
    )

    # Per-feature modules — handler + repo + admin
    from cbas_linebot.features.faq import admin, handler, repo, search  # noqa: F401
    from cbas_linebot.features.identity import (  # noqa: F401
        admin, handler, intake, notifications, repo, scheduler, sync,
    )
    from cbas_linebot.features.order import admin, handler, repo  # noqa: F401
    from cbas_linebot.features.quota import admin, handler, repo  # noqa: F401
    from cbas_linebot.features.settlement import admin, handler, repo  # noqa: F401
    from cbas_linebot.features.unclear import handler  # noqa: F401

    assert cbas_linebot.__version__
