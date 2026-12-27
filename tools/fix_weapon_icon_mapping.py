#!/usr/bin/env python3
"""Align the equipment icons and polish bow/magic projectile sprites."""
from pathlib import Path
import subprocess
import sys

def replace_once(source, old, new, label):
    if new in source:
        return source
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"Não encontrei exatamente uma versão de {label}: {count}.")
    return source.replace(old, new, 1)

def main():
    if len(sys.argv) != 2:
        raise SystemExit("Uso: fix_weapon_icon_mapping.py <pasta-do-port>")
    root = Path(sys.argv[1]).resolve()
    path = root / "tools" / "arte_criaturas.py"
    source = path.read_text(encoding="utf-8")
    old_icons = '''GEAR_ICON_INDEX = {
    "w0": 0, "w1": 1, "w2": 2, "w3": 3,
    "w4": 4, "w5": 5, "w6": 6, "w7": 7, "w8": 8,
    "potion": 10, "herb": 13, "iron": 14,
}'''
    new_icons = '''GEAR_ICON_INDEX = {
    "w0": 0, "w1": 2, "w2": 4, "w3": 1,
    "w4": 6, "w7": 3, "w8": 7,
    "potion": 10, "herb": 13, "iron": 14,
}'''
    source = replace_once(source, old_icons, new_icons, "mapeamento dos ícones")

    old_arrow = '''def arrow(f):
    im, d = new(12, 12)
    if f == 0:
        d.line((0, 6, 9, 6), fill=c("c89a64"), width=2)
        d.polygon([(8, 3), (11, 6), (8, 9)], fill=c("e8ecf4"))
    else:
        d.line((6, 0, 6, 9), fill=c("c89a64"), width=2)
        d.polygon([(3, 8), (6, 11), (9, 8)], fill=c("e8ecf4"))
    return outline(im)
'''
    new_arrow = '''def arrow(f):
    im, d = new(12, 12)
    wood, shaft = c("70472d"), c("d6a66d")
    steel, feather = c("dce8f5"), c("5b9860")
    if f == 0:
        d.line((1, 6, 8, 6), fill=wood, width=2)
        d.line((2, 5, 8, 5), fill=shaft)
        d.polygon([(8, 2), (11, 6), (8, 10), (7, 7), (7, 5)], fill=steel)
        d.line((1, 3, 4, 5), fill=feather, width=2)
        d.line((1, 9, 4, 7), fill=feather, width=2)
        d.point((9, 6), fill=c("ffffff"))
    else:
        d.line((6, 1, 6, 8), fill=wood, width=2)
        d.line((5, 2, 5, 8), fill=shaft)
        d.polygon([(2, 8), (6, 11), (10, 8), (7, 7), (5, 7)], fill=steel)
        d.line((3, 1, 5, 4), fill=feather, width=2)
        d.line((9, 1, 7, 4), fill=feather, width=2)
        d.point((6, 9), fill=c("ffffff"))
    return outline(im, c("3d2b29"))
'''
    source = replace_once(source, old_arrow, new_arrow, "sprite da flecha")

    old_orb = '''def orb(f):
    im, d = new(12, 12)
    d.ellipse((1 + f, 1 + f, 10 - f, 10 - f), fill=c("ff9a30"))
    d.ellipse((4, 4, 7, 7), fill=c("fff0a0"))
    return outline(im, c("a83818"))
'''
    new_orb = '''def orb(f):
    im, d = new(12, 12)
    d.ellipse((1, 1, 10, 10), fill=c("87321f"))
    if f == 0:
        d.ellipse((2, 2, 9, 9), fill=c("f06b25"))
        d.ellipse((4, 3, 8, 8), fill=c("ffd35b"))
        d.ellipse((4, 3, 6, 5), fill=c("fff8cf"))
        d.point((10, 3), fill=c("ffad45"))
        d.point((1, 8), fill=c("e94b2b"))
    else:
        d.ellipse((2, 2, 9, 9), fill=c("f78b2b"))
        d.ellipse((3, 4, 8, 8), fill=c("ffdf6d"))
        d.ellipse((5, 3, 7, 5), fill=c("ffffff"))
        d.point((10, 7), fill=c("ffb347"))
        d.point((1, 4), fill=c("e94b2b"))
    return outline(im, c("71301f"))
'''
    source = replace_once(source, old_orb, new_orb, "sprite da magia")

    path.write_text(source, encoding="utf-8", newline="\n")
    subprocess.run([sys.executable, str(root / "tools" / "assets.py")], cwd=root, check=True)
    print("Ícones corrigidos e sprites de flecha/magia renovados.")

if __name__ == "__main__":
    main()
