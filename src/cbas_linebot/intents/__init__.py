"""Top-level conversation classifier + dispatch table.

Architecture:

    user msg
        ↓
    classify_message(text, bound, active_task)   ← single cheap LLM call, JSON only
        ↓
    IntentResult(intent="identity"|"order"|"quota"|"settlement"|
                       "cbas_qa"|"system_help"|"unclear",
                 extracted slots)
        ↓
    router.dispatch(...)   ← deterministic Python; per-feature handler
        ↓
    handler may use focused LLM calls for sub-tasks (slot filling, answer phrasing)
    handler pushes the customer-facing message itself
"""

from cbas_linebot.intents.classifier import (  # noqa: F401
    Intent,
    IntentResult,
    classify_message,
)
