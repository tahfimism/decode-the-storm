#!/usr/bin/env bash
set -euo pipefail

echo "[init] Checking required runtimes..."
python3 --version
if command -v g++ >/dev/null 2>&1; then
  g++ --version | head -n 1
else
  echo "[init] WARNING: g++ not found (C++ fallback unavailable on this machine)."
fi
if command -v ffmpeg >/dev/null 2>&1; then
  echo "[init] ffmpeg available for video replay/compression."
fi

echo "[init] Syncing .agents/skills/ -> .claude/skills/..."
python3 scripts/sync_skills.py

if [ -d ".git" ]; then
  chmod +x .githooks/pre-push
  git config core.hooksPath .githooks
  echo "[init] Enabled .githooks/pre-push (set ALLOW_MAIN_PUSH=1 only for bootstrap/hotfix)."
else
  echo "[init] Skipping git hook setup (no .git directory yet)."
fi

echo "[init] Ready. Next: python3 run.py --bot submissions/team_bot.py --check --all && python3 tools/bench.py --bot submissions/team_bot.py --suite all"
