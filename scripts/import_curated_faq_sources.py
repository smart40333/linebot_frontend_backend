"""Deprecated FAQ import entrypoint.

The active FAQ database is rebuilt only from:
  learning_material/FAQ/cbas_faq_embedding_corpus.jsonl
using:
  tools/db/import_faq_embedding_corpus.py

This file is kept as a fail-fast guard so older runbooks cannot import legacy
Word/PPT/history-review sources into dbo.FAQ with the wrong schema.
"""

from __future__ import annotations

import sys


def main(argv: list[str] | None = None) -> int:
    raise SystemExit(
        "Deprecated. Use tools/db/import_faq_embedding_corpus.py after editing "
        "learning_material/FAQ/cbas_faq_learning_final.md and "
        "cbas_faq_embedding_corpus.jsonl."
    )


if __name__ == "__main__":
    main(sys.argv[1:])
