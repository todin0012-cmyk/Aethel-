#!/usr/bin/env python3
from pathlib import Path
import os
root = Path(os.environ["AETHEL_SOURCE"]).resolve()
print("=== SOURCE FILE TREE ===", flush=True)
for p in sorted(root.rglob("*")):
    if p.is_file() and any(part in p.parts for part in ("include", "src", "tests")):
        print(p.relative_to(root).as_posix(), flush=True)
print("=== ALL PUBLIC HEADERS ===", flush=True)
for p in sorted((root / "include" / "aethel").glob("*.h")):
    print(f"\\n===== {p.relative_to(root)} =====", flush=True)
    print(p.read_text(encoding="utf-8", errors="replace"), flush=True)
print("=== CORE GAME SOURCE (first 520 lines) ===", flush=True)
for rel in ["src/engine/game.c", "src/characters/player.c", "tests/test_logic.c"]:
    p = root / rel
    if p.is_file():
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        print(f"\\n===== {rel} ({len(lines)} lines) =====", flush=True)
        for i, line in enumerate(lines[:520], 1):
            print(f"{i:04d}: {line}", flush=True)
print("=== FEATURE SOURCE FILES ===", flush=True)
for p in sorted((root / "src").rglob("*.c")):
    name = p.name.lower()
    if any(k in name for k in ("inventory","item","shop","combat","foe","enemy","magic","spell","dialogue","world","map")):
        lines=p.read_text(encoding="utf-8", errors="replace").splitlines()
        print(f"\\n===== {p.relative_to(root)} ({len(lines)} lines) =====", flush=True)
        for i,line in enumerate(lines[:520],1):
            print(f"{i:04d}: {line}", flush=True)
print("=== END SOURCE INSPECTION ===", flush=True)
