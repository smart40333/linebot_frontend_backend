"""Take miner's clusters and turn them into KnowledgeDraft rows via LLM.

TODO. Each draft should include:
  - title, category, proposed_q, proposed_a
  - risk_level (low / medium / high)
  - source_task_ids, source_msg_ids
  - why_it_matters (LLM-written rationale)

risk_level rule of thumb:
  - low:    UI / how-to / no money implication
  - medium: order parsing / quota workflow
  - high:   settlement / payment / customer rights / regulatory
Medium and high require human approval before promotion to dbo.Knowledge.
"""

from __future__ import annotations


def main() -> None:
    raise NotImplementedError("qa_generator.py not implemented yet")


if __name__ == "__main__":
    main()
