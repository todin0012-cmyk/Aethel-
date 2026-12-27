#!/usr/bin/env python3
"""Repair header declarations skipped where the legacy PC-art patches overlap."""
from pathlib import Path
import re, sys

root = Path(sys.argv[1]).resolve()
path = root / "include/aethel/game.h"
s = path.read_text(encoding="utf-8")

horse_include = '#include "aethel/horse.h"'
if horse_include not in s:
    anchor = '#include "aethel/quest.h"'
    if anchor not in s:
        raise SystemExit("Não encontrei o bloco de includes de game.h")
    s = s.replace(anchor, anchor + "\n" + horse_include, 1)

if "ITEM_FEED" not in s:
    s, n = re.subn(
        r"enum\s*\{\s*ITEM_BUY,\s*ITEM_CRAFT,\s*ITEM_EQUIP,\s*ITEM_POTION,\s*ITEM_SELL,\s*ITEM_HORSE,\s*ITEM_BREAD\s*\};",
        "enum { ITEM_BUY, ITEM_CRAFT, ITEM_EQUIP, ITEM_POTION, ITEM_SELL, ITEM_HORSE, ITEM_BREAD, ITEM_FEED };",
        s,
        count=1,
    )
    if n != 1:
        raise SystemExit("Não encontrei a enumeração de itens da loja para incluir ITEM_FEED")

path.write_text(s, encoding="utf-8", newline="\n")
print("Headers de cavalos/fauna e alimentação sincronizados.")
