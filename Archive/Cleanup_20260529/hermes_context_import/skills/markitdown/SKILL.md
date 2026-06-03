---
name: markitdown
description: Convert non-trivial document files (DOCX, PPTX, HTML, large PDFs, EPub) and YouTube URLs into Markdown for reading, summarizing, or feeding to sub-agents. Trigger this skill SPONTANEOUSLY — without waiting for the user to ask — whenever the user references such a file or URL in a context where the content needs to be read, summarized, analyzed, quoted, or compared. Also trigger when the user mentions 法說會 / 法說 / 研究報告 / 投顧 / 簡報 / 法人說明會 alongside a file path. Do NOT use it for plain text/code, small PDFs (<10 pages — the native Read tool handles those), or XLSX containing numeric financial data that needs exact precision (use pandas instead — see "When NOT to use" below).
---

# markitdown — file → Markdown for LLM consumption

Microsoft's [markitdown](https://github.com/microsoft/markitdown) is installed locally as Python package `markitdown` (v0.1.5+). Use it as a **preprocessing step** so I can read rich document formats with the same Read tool I use for source code.

## Why this exists

The Read tool natively handles `.txt`, `.md`, source code, images, and small PDFs — but it cannot read `.docx`, `.pptx`, `.html`, `.epub`, or YouTube transcripts. And on PDFs >10 pages it forces page-range reading. markitdown converts all of these into one clean Markdown file in seconds, which I can then read in full and grep through.

The user explicitly asked for this skill so I would invoke it **without being prompted**. Treat it as default behavior, not an opt-in tool.

## When to use (be aggressive)

Trigger immediately, no need to ask permission, when ANY of these hold:

| Situation | Example user message |
|---|---|
| User attaches/cites a `.docx` / `.pptx` / `.epub` and wants content | "看一下 法說會.pptx 的重點" |
| Large PDF (>10 pages, or unknown size) needing full read or summary | "幫我整理這份券商研究報告 PDF" |
| Local `.html` saved page or scraped content | "解析一下這個 投顧週報.html" |
| YouTube URL where the user wants the transcript / 摘要 | "這支影片在講什麼 https://youtube.com/watch?v=…" |
| Any document that will be fed to a sub-agent (Agent tool) — convert first so the sub-agent can Read it cheaply | spawning `Explore` over a 50-page PDF |
| `.xlsx` where the user wants a **qualitative** read of the layout/text content (e.g., a 法說會議程表) | "這份 xlsx 在講什麼" |

If in doubt and the file isn't trivially readable, **convert first, then proceed.** It's faster than guessing.

## When NOT to use

Skip markitdown — the cost (slow magika startup, lossy stringification) isn't worth it — when:

- File is plain text / source code / small `.md` → use Read directly.
- Small PDF (≤10 pages) → Read tool handles PDFs natively and gives you images too.
- **`.xlsx` with numeric financial data needing exact values** (財報, 回測結果, factor tables, FinLab parquet→xlsx exports). markitdown stringifies numbers and loses dtype info. **Use `pandas.read_excel` instead.** This matches the user's standing rule (`feedback_backtest_*` memories): precision matters for trading data.
- User wants a **specific cell range / pivot / formula evaluation** → pandas / openpyxl is precise; markitdown is fuzzy.
- Scanned image-only PDF without a text layer → markitdown's basic OCR is weak. Either use Azure Document Intelligence integration, or tell the user the PDF needs OCR first.
- Audio/video transcription (`.mp3` / `.wav`) — `ffmpeg` is not installed; markitdown's audio path will fail. Tell the user, don't try silently.

## How to invoke

The CLI `markitdown.exe` is installed but **not on PATH**. Always use one of these forms (Windows-safe, UTF-8 safe):

### Preferred: Python one-liner (safest for Chinese / CJK content)

```bash
python -c "from markitdown import MarkItDown; r=MarkItDown().convert(r'INPUT_PATH'); open(r'OUTPUT_PATH','w',encoding='utf-8').write(r.text_content)"
```

The `r'...'` raw strings handle Windows backslashes; explicit `encoding='utf-8'` avoids the cp950 console crash that bites on 中文 PDFs.

### CLI form (when output is small and ASCII-safe)

```bash
python -m markitdown "INPUT_PATH" -o "OUTPUT_PATH"
```

### YouTube

```bash
python -c "from markitdown import MarkItDown; r=MarkItDown().convert('https://www.youtube.com/watch?v=VIDEO_ID'); open('youtube_transcript.md','w',encoding='utf-8').write(r.text_content)"
```

## Standard workflow

1. **Pick output path** — drop the `.md` in the same directory as the source, or in `D:/Claude_Code/_tmp/` for one-off scratch work. Reuse the source filename: `法說會.pdf` → `法說會.md`.
2. **Convert** — run the one-liner above. First run takes ~5–10s (magika model loads); subsequent runs are fast.
3. **Read the .md** with the Read tool, then proceed with whatever the user actually asked (summarize / quote / compare / extract).
4. **Don't delete the .md** unless the user asks — they may want to search it again or feed it to another tool.
5. **One-line status update** is enough: "Converted `法說會.pptx` → `法說會.md`, reading now." Do not narrate the install or dependency chain.

## Failure modes & fixes

- `UnicodeEncodeError` / `cp950` error → you used the bare CLI with `>` redirect. Switch to the Python one-liner form.
- `ModuleNotFoundError: magika` → run `pip install magika` once; markitdown 0.1.5+ requires it.
- `ffmpeg not found` warning → harmless unless converting audio. Don't try to install ffmpeg without asking the user.
- YouTube returns empty / "no transcript available" → the video has no captions; tell the user, don't fabricate content.
- Output is suspiciously short or "image of a slide" placeholders → the source is image-only (scanned PDF / image-heavy slides). Tell the user OCR is needed; don't pretend the conversion succeeded.

## Interaction with the user's other rules

- **Trading data precision (`feedback_backtest_fixed_capital_return`)** — never run markitdown on a backtest result xlsx and reason from the stringified numbers. Always pandas.
- **FinLab DataFrames / parquet** — markitdown does not handle parquet at all. Use pandas/finlab APIs.
- **MC / PowerLanguage exports (`feedback_strategy_mc_powerlanguage_gotchas`)** — if the user gives an MC report PDF/DOCX, convert and read, but flag the known MC gotchas (5min 右標, setstoploss PerPosition, cost calc) when summarizing.
