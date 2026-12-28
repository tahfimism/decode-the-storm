---
name: Task Slice (M1-M4)
about: Non-overlapping autonomous algorithm, simulator, QA, or video slice
title: "[M?] <short slice title>"
labels: ready-for-agent
---

## Owner & Branch
- **Owner:** `M1` | `M2` | `M3` | `M4`
- **Branch:** `feat/m?-slice`
- **AI Tool Tag:** `[Claude]` | `[Gemini]` | `[Codex]` | `[ChatGPT]`

## Scope (Owned Files Only)
- 

## Do Not Touch
- Shared files owned by other members (post a 3-line request below instead).

## Spec & Success Criteria
- Requirement / invariant from `docs/SPEC_SHEET.md`:
- Target metric delta on `synthetic` + `adversarial` (never public-only):
- Must keep `violations == 0` and `timeouts == 0`.

## Verification Command
```bash
python3 scripts/sync_skills.py --check
python3 tools/bench.py --solver python --suite all
```

## Shared-File Requests (3 lines max)
- None
