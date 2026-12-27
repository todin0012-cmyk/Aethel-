#!/usr/bin/env python3
"""Correctly map the refreshed item icons to AETHEL's actual weapon order."""
from pathlib import Path
import subprocess
import sys

def main():
    if len(sys.argv) != 2:
        raise SystemExit("Uso: fix_weapon_icon_mapping.py <pasta-do-port>")
    root = Path(sys.argv[1]).resolve()
    path = root / "tools" / "arte_criaturas.py"
    source = path.read_text(encoding="utf-8")
    old = '''GEAR_ICON_INDEX = {
    "w0": 0, "w1": 1, "w2": 2, "w3": 3,
    "w4": 4, "w5": 5, "w6": 6, "w7": 7, "w8": 8,
    "potion": 10, "herb": 13, "iron": 14,
}'''
    new = '''GEAR_ICON_INDEX = {
    "w0": 0, "w1": 2, "w2": 4, "w3": 1,
    "w4": 6, "w7": 3, "w8": 7,
    "potion": 10, "herb": 13, "iron": 14,
}'''
    if new not in source:
        if old not in source:
            raise SystemExit("Mapeamento de ícones não corresponde à versão esperada.")
        path.write_text(source.replace(old, new, 1), encoding="utf-8", newline="\n")
    subprocess.run([sys.executable, str(root / "tools" / "assets.py")], cwd=root, check=True)
    print("Ícones alinhados: espada, adaga, machado, arco curto, cajado, martelo, lâmina rúnica e arco longo.")

if __name__ == "__main__":
    main()
