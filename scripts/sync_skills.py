#!/usr/bin/env python3
"""Mirror canonical .agents/skills/ -> .claude/skills/ as real files (stdlib only).

Usage:
    python3 scripts/sync_skills.py          # Sync mirror
    python3 scripts/sync_skills.py --check  # Exit 1 if any drift exists
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / ".agents" / "skills"
DST = ROOT / ".claude" / "skills"
CHECK_ONLY = "--check" in sys.argv[1:]


def list_files(base: Path) -> dict[str, Path]:
    if not base.exists():
        return {}
    out: dict[str, Path] = {}
    for path in sorted(base.rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts:
            out[path.relative_to(base).as_posix()] = path
    return out


def main() -> int:
    if not SRC.exists():
        print(f"[sync_skills] Missing canonical directory: {SRC}", file=sys.stderr)
        return 1

    src_files = list_files(SRC)

    if CHECK_ONLY:
        dst_files = list_files(DST)
        drifts: list[str] = []

        for rel, src_path in src_files.items():
            dst_path = dst_files.get(rel)
            if dst_path is None:
                drifts.append(f"MISSING in .claude/skills/: {rel}")
            elif src_path.read_bytes() != dst_path.read_bytes():
                drifts.append(f"CONTENT MISMATCH: {rel}")

        for rel in dst_files:
            if rel not in src_files:
                drifts.append(f"EXTRA in .claude/skills/: {rel}")

        if drifts:
            print("[sync_skills] DRIFT DETECTED (.agents/skills <-> .claude/skills):", file=sys.stderr)
            for item in drifts:
                print(f"  - {item}", file=sys.stderr)
            print("Run `python3 scripts/sync_skills.py` to fix.", file=sys.stderr)
            return 1

        print(f"[sync_skills] OK — {len(src_files)} files in sync (.agents/skills <-> .claude/skills).")
        return 0

    if DST.exists():
        shutil.rmtree(DST)
    DST.mkdir(parents=True, exist_ok=True)

    for rel, src_path in src_files.items():
        dst_path = DST / rel
        dst_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_path, dst_path)

    print(f"[sync_skills] Synced {len(src_files)} files from .agents/skills/ -> .claude/skills/.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
