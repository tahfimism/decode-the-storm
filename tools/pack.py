#!/usr/bin/env python3
"""Single-file submission packager & official sandbox verifier for Decode the Storm.

Copies `submissions/team_bot.py` -> `dist/<team_code>.py`, validates AST security
against `skyfleet/security.py`, and runs `run.py --bot ... --check --all`.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import tempfile
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from skyfleet.security import validate_bot_source  # noqa: E402
from tools.bench import public_maps  # noqa: E402


def check_source(data):
    source = data.decode("utf-8-sig")
    ok, errors = validate_bot_source(source)
    if not ok:
        raise ValueError("AST validation failed: " + ", ".join(errors))
    classes = [n for n in ast.parse(source).body
               if isinstance(n, ast.ClassDef) and n.name == "SkyFleetController"]
    if len(classes) != 1:
        raise ValueError("Expected one SkyFleetController class")
    methods = {n.name: n for n in classes[0].body if isinstance(n, ast.FunctionDef)}
    for name in ("__init__", "decide", "select_fleet"):
        if name == "select_fleet" and name not in methods:
            continue
        if name not in methods:
            raise ValueError(f"Missing {name}")
        args = methods[name].args
        count = len(args.posonlyargs) + len(args.args)
        if (count - len(args.defaults) > 2 or (count < 2 and not args.vararg)
                or any(v is None for v in args.kw_defaults)):
            raise ValueError(f"Invalid signature for {name}")


def package(args):
    code = args.team_code
    normalized = re.sub("[-_]", "", code.upper())
    if (not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}", code)
            or normalized in {"TEAM", "TEAMCODE", "YOURTEAMCODE", "ACTUALASSIGNEDCODE",
                              "PLACEHOLDER", "EXAMPLE", "TBD", "TODO", "NONE", "TEST"}
            or re.fullmatch(r"CON|AUX|PRN|NUL|COM[0-9]|LPT[0-9]", code.upper())):
        raise ValueError("Provide a safe assigned --team-code")
    src = (ROOT / args.bot).resolve()
    data = src.read_bytes()
    check_source(data)
    sha = hashlib.sha256(data).hexdigest()
    if args.verify:
        public_maps(ROOT)
    directory = args.output_dir.absolute()
    out = directory / (code + ".py")
    if directory.resolve() != directory or out.is_symlink() or out.resolve() == src:
        raise ValueError("Unsafe output path")
    directory.mkdir(parents=True, exist_ok=True)
    previous = out.read_bytes() if out.exists() else None
    if previous is not None and previous != data and not args.replace:
        raise ValueError("Different package already exists. Explicit --replace required.")
    print(f"code={code} source={src} output={out} bytes={len(data)} AST=PASS sha256={sha}", flush=True)
    with tempfile.TemporaryDirectory(dir=directory) as tmp:
        stage = Path(tmp) / out.name
        stage.write_bytes(data)
        if stage.read_bytes() != data:
            raise ValueError("Staged bytes differ")
        rollback = Path(tmp) / "previous"
        if previous is not None:
            rollback.write_bytes(previous)
        success = False
        changed = previous != data
        if changed:
            stage.replace(out)
        try:
            if args.verify:
                proc = subprocess.run(
                    [sys.executable, str(ROOT / "run.py"), "--bot", str(out), "--check", "--all"],
                    cwd=ROOT, timeout=300, check=False)
                print(f"verification_exit={proc.returncode}")
                if proc.returncode:
                    return proc.returncode
            output_hash = hashlib.sha256(out.read_bytes()).hexdigest()
            if output_hash != sha or src.read_bytes() != data:
                raise ValueError("Controller or package changed during verification")
            success = True
        finally:
            if not success and changed:
                if previous is None:
                    out.unlink(missing_ok=True)
                else:
                    rollback.replace(out)
    mode = "TEST ONLY" if code.upper().startswith("TEST") or directory != ROOT / "dist" else "LOCAL PACKAGE"
    print(mode, "verification and determinism PASS" if args.verify else "verification NOT RUN",
          "output_sha256=" + output_hash)
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bot", default="submissions/team_bot.py")
    parser.add_argument("--team-code", default="")
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--replace", action="store_true", help="Permit replacing a different local package")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "dist")
    try:
        return package(parser.parse_args())
    except (OSError, ValueError, SyntaxError, subprocess.TimeoutExpired) as exc:
        print(f"[pack] FAIL {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
