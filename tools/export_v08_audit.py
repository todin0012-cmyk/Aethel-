#!/usr/bin/env python3
"""Export the fully patched Windows port's source for the v0.8 implementation audit."""
from pathlib import Path
import sys

root = Path(sys.argv[1]).resolve()
out = Path("v08-audit-snapshot.txt")
include_roots = [root / "include", root / "src", root / "tools", root / "tests"]
allowed = {".c", ".h", ".cpp", ".hpp", ".py", ".txt", ".cmake"}
fixed = [root / "CMakeLists.txt", root / "README-WINDOWS.txt"]
files = []
for base in include_roots:
    if base.exists():
        files.extend(p for p in base.rglob("*") if p.is_file() and (p.suffix.lower() in allowed or p.name == "CMakeLists.txt"))
files.extend(p for p in fixed if p.is_file())
files = sorted(set(files))
with out.open("w", encoding="utf-8", newline="\n") as dst:
    dst.write("AETHEL v0.7 patched Windows source snapshot\n")
    dst.write(f"ROOT={root}\nFILES={len(files)}\n")
    for path in files:
        try:
            data = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        rel = path.relative_to(root).as_posix()
        dst.write(f"\n\n===== FILE: {rel} ({len(data)} chars) =====\n")
        dst.write(data)
print(f"Exported {len(files)} files to {out} ({out.stat().st_size} bytes)")
