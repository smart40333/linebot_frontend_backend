#!/usr/bin/env python3
"""Safe pre-commit secret scanner: reports filenames/rules only, never secret values."""
from __future__ import annotations
import pathlib, re, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
patterns = [
    ("private_key_block", re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH |DSA |)?PRIVATE KEY-----")),
    ("github_token", re.compile(rb"ghp_[A-Za-z0-9_]{20,}")),
    ("line_channel_token_literal", re.compile(rb"(?m)^LINE_CHANNEL_TOKEN[ \t]*=[ \t]*\S+")),
    ("line_channel_secret_literal", re.compile(rb"(?m)^LINE_CHANNEL_SECRET[ \t]*=[ \t]*\S+")),
    ("openai_key_literal", re.compile(rb"(?m)^OPENAI_API_KEY[ \t]*=[ \t]*sk-[A-Za-z0-9_-]+")),
    ("teams_flow_url", re.compile(rb"https://[^\s\"']*logic\.azure\.com/[^\s\"']+")),
    ("power_automate_url", re.compile(rb"https://[^\s\"']*powerautomate\.com/[^\s\"']+")),
    ("password_assignment", re.compile(rb"(?i)(password|passwd|pwd)\s*=\s*['\"][^'\"]{6,}['\"]")),
]
text_suffixes = {'.py','.ps1','.md','.txt','.sql','.toml','.yaml','.yml','.json','.csv','.html','.js','.css','.bat','.example'}

proc = subprocess.run(['git','ls-files','--cached','--others','--exclude-standard','-z'], cwd=ROOT, check=True, stdout=subprocess.PIPE)
files = [f for f in proc.stdout.decode('utf-8', errors='ignore').split('\0') if f]
hits = []
for rel in files:
    p = ROOT / rel
    if not p.is_file():
        continue
    if p.stat().st_size > 2_000_000:
        continue
    if p.suffix.lower() not in text_suffixes and p.name not in {'.gitignore'}:
        continue
    data = p.read_bytes()
    for name, pat in patterns:
        if pat.search(data):
            hits.append((rel, name))

if hits:
    print('Potential secret patterns found (values suppressed):')
    for rel, name in hits:
        print(f'- {rel}: {name}')
    sys.exit(1)
print(f'No high-risk secret patterns found in {len(files)} candidate files.')
