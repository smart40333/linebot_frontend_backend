#!/bin/bash
# One-off: copy karpathy-guidelines skill into ~/hermes_context/skills/
# and update setup_context_for_hermes.sh so future syncs include it.

set -e

SRC="/mnt/c/Users/wayne.huang/.claude/plugins/cache/karpathy-skills/andrej-karpathy-skills/1.0.0/skills/karpathy-guidelines"
DST="$HOME/hermes_context/skills/karpathy-guidelines"

echo "[1/3] copying skill ..."
mkdir -p "$DST"
cp -r "$SRC"/* "$DST"/
echo "  copied to $DST"
ls -la "$DST"

echo "[2/3] verifying SKILL.md ..."
head -6 "$DST/SKILL.md"

echo "[3/3] done. Now update setup_context_for_hermes.sh to include karpathy-guidelines in the skills loop."
