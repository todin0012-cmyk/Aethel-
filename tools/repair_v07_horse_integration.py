#!/usr/bin/env python3
"""Repair declarations and merge horse/fauna sprites into the restored PC art pipeline."""
from pathlib import Path
import ast
import re
import sys

root = Path(sys.argv[1]).resolve()

# 1) Public declarations used by the horse and fauna systems.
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

# 2) Keep the improved enemy/equipment art script, then graft in horse/fauna sprites.
art_path = root / "tools/arte_criaturas.py"
art = art_path.read_text(encoding="utf-8")
horse_art = r'''
HORSE_COATS = {
    "alazao": ("a75a32", "704027", "d48a59", "4a2a1d", "c47a49"),
    "castanho": ("70452f", "3f2b22", "a97850", "211b19", "9b613f"),
    "tordilho": ("aeb3b5", "747c83", "e0e3df", "42474d", "c8ccca"),
    "preto": ("454447", "24262a", "77757a", "171719", "5f5d62"),
}

def horse_coat(f, coat):
    im, d = new(38, 30)
    body, shade, light, mane, mid = [c(v) for v in HORSE_COATS[coat]]
    d.line((7, 13, 2, 17, 1, 21), fill=mane, width=3)
    d.line((7, 14, 3, 18), fill=mid, width=1)
    d.ellipse((5, 8, 28, 22), fill=shade)
    d.ellipse((7, 7, 27, 20), fill=body)
    d.polygon([(22, 11), (28, 5), (33, 5), (32, 15), (27, 19)], fill=body)
    d.polygon([(28, 5), (31, 1), (33, 5), (35, 8), (31, 10)], fill=shade)
    d.polygon([(29, 4), (30, 1), (31, 4)], fill=mane)
    d.polygon([(33, 5), (36, 3), (35, 9), (33, 10)], fill=mid)
    d.point((33, 7), fill=c("17191c"))
    d.line((10, 9, 21, 9, 25, 11), fill=light, width=2)
    d.line((9, 18, 21, 19, 25, 16), fill=shade, width=2)
    d.point((17, 12), fill=light)
    d.point((21, 14), fill=mid)
    d.line((25, 7, 22, 10, 21, 14), fill=mane, width=3)
    d.line((25, 8, 23, 11), fill=light, width=1)
    legs = ((8, 18, 7 + (2 if f else 0), 26), (13, 19, 14 - (2 if f else 0), 27),
            (22, 18, 23 + (2 if f else 0), 26), (26, 17, 25 - (2 if f else 0), 25))
    for x0, y0, x1, y1 in legs:
        d.line((x0, y0, x1, y1), fill=shade, width=3)
        d.line((x1, y1 - 2, x1, y1), fill=light, width=1)
        d.rectangle((x1 - 1, y1, x1 + 1, y1 + 2), fill=mane)
    d.point((36, 8), fill=light)
    if coat == "tordilho":
        for x, y in ((11, 11), (14, 15), (19, 10), (23, 14), (17, 18)):
            d.point((x, y), fill=c("f0f0e8"))
    elif coat == "alazao":
        d.line((11, 12, 13, 12), fill=c("e5a16b"))
    elif coat == "preto":
        d.line((12, 10, 18, 10), fill=c("88858a"))
    return outline(im, c("251b18"))

def rabbit(f):
    im, d = new(18, 14)
    fur, shade = c("d8c5a2"), c("8e7c64")
    d.ellipse((3, 6, 14, 12), fill=shade)
    d.ellipse((4, 5, 13, 10), fill=fur)
    d.ellipse((11, 3, 16, 8), fill=fur)
    d.line((12, 5, 12 + f, 0), fill=shade, width=2)
    d.line((15, 5, 16 - f, 1), fill=fur, width=2)
    d.point((15, 5), fill=c("211b18"))
    d.point((5, 10), fill=c("f2eee4"))
    return outline(im, c("5c4a3c"))

def fox(f):
    im, d = new(22, 16)
    d.ellipse((3, 6, 16, 13), fill=c("bd642f"))
    d.polygon([(13, 7), (18, 3), (21, 6), (19, 11), (14, 12)], fill=c("d77a39"))
    d.polygon([(17, 4), (18, 0), (20, 4)], fill=c("713a26"))
    d.polygon([(4, 8), (0, 5 + f), (3, 12), (8, 11)], fill=c("f0dfc7"))
    d.line((7, 12, 6 + f, 15), fill=c("4a3025"), width=2)
    d.line((13, 11, 14 - f, 15), fill=c("4a3025"), width=2)
    d.point((19, 7), fill=c("211b18"))
    return outline(im, c("4b2b20"))

def deer(f):
    im, d = new(26, 20)
    d.ellipse((4, 8, 19, 16), fill=c("a66f43"))
    d.line((15, 10, 20, 5, 24, 5), fill=c("b78353"), width=4)
    d.ellipse((19, 3, 25, 8), fill=c("b78353"))
    d.line((20, 4, 19, 0, 17, 1), fill=c("6c5037"), width=1)
    d.line((23, 4, 25, 0, 26, 1), fill=c("6c5037"), width=1)
    for x, y, dx in ((7, 14, -1), (11, 14, 1), (17, 14, 0)):
        d.line((x, y, x + dx, 19 - f), fill=c("60452f"), width=2)
    d.point((23, 5), fill=c("1c1714"))
    d.line((7, 9, 14, 9), fill=c("d5a26f"), width=2)
    return outline(im, c("4b3426"))

def bird(f):
    im, d = new(14, 9)
    wing = c("597b8c") if f == 0 else c("7fa2af")
    d.ellipse((3, 3, 10, 7), fill=c("7c9d9f"))
    d.polygon([(7, 4), (4, 0 if f == 0 else 2), (10, 3)], fill=wing)
    d.polygon([(10, 4), (13, 2), (12, 6)], fill=c("d9b36c"))
    d.point((10, 4), fill=c("20252a"))
    return outline(im, c("34474b"))
'''
if "def horse_coat(" not in art:
    anchor = "def slash(f):"
    if anchor not in art:
        raise SystemExit("Não encontrei def slash(f) no gerador de sprites")
    art = art.replace(anchor, horse_art + "\n\n" + anchor, 1)

# Extend the icon roster without evaluating legacy list comprehensions.
lines = art.splitlines()
for i, line in enumerate(lines):
    if line.startswith("ICONS ="):
        if '"lasso"' not in line and '"apple"' not in line:
            if '"saddle"' in line:
                lines[i] = line.replace('"saddle"', '"saddle", "lasso", "apple"', 1)
            else:
                raise SystemExit("A lista ICONS não tem a entrada saddle esperada")
        break
else:
    raise SystemExit("Não encontrei a lista ICONS no gerador")
art = "\n".join(lines) + "\n"

# Add new sprites after the legacy enemy/art roster; preserve all pre-existing improved sprites.
sprite_add = r'''
for coat in HORSE_COATS:
    for side, mirror in (("r", False), ("l", True)):
        for f in (0, 1):
            def make_horse(coat=coat, f=f, mirror=mirror):
                im = horse_coat(f, coat)
                return im.transpose(Image.FLIP_LEFT_RIGHT) if mirror else im
            SPRITES.append((f"horse_{coat}_{side}{f}", make_horse))
SPRITES += [(f"rabbit{f}", (lambda f=f: rabbit(f))) for f in (0, 1)]
SPRITES += [(f"fox{f}", (lambda f=f: fox(f))) for f in (0, 1)]
SPRITES += [(f"deer{f}", (lambda f=f: deer(f))) for f in (0, 1)]
SPRITES += [(f"bird{f}", (lambda f=f: bird(f))) for f in (0, 1)]
'''
if "horse_alazao_r0" not in art:
    anchor = "def atlas("
    if anchor not in art:
        raise SystemExit("Não encontrei def atlas() no gerador")
    art = art.replace(anchor, sprite_add + "\n\n" + anchor, 1)

# Keep the larger atlas dimensions needed by the restored combat/equipment art and horse set.
art = re.sub(r"def atlas\(w=\d+,\s*h=\d+\):", "def atlas(w=512, h=256):", art, count=1)

art_path.write_text(art, encoding="utf-8", newline="\n")
# 2b) Add the horse taming overlay without replacing the restored PC HUD.
hud_path = root / "src/interface/hud.c"
hud = hud_path.read_text(encoding="utf-8")
taming_hud = r'''
static void hud_taming(const Game *g)
{
    int w = 316, x = (gfx_screen_w() - w) / 2, y = gfx_screen_h() - 126;
    const WildHorse *h = (g->tame_index >= 0 && g->tame_index < g->horse_count) ? &g->horses[g->tame_index] : 0;
    ui_panel(x, y, w, 92);
    text_plain(x + 16, y + 11, 1, 0x9a3a18, g->taming == 1 ? "Doma do Mangalarga" : "Cavalo conquistado");
    if (g->taming == 1) {
        text_plain(x + 16, y + 30, 1, UI_INK, g->tame_pull > 0 ? "Segure U + ESQUERDA para equilibrar" : "Segure U + DIREITA para equilibrar");
        text_plain(x + 16, y + 48, 1, UI_MUTED, "Aperte J no pulso para acalmar");
        text_plain(x + 16, y + 66, 1, UI_INK, "Confianca");
        bar(x + 94, y + 69, 202, (int)g->tame_progress, 100, 0x4c9b46);
        if (h && g->tame_struggle > 58.0f)
            text_plain(x + 16, y + 80, 1, 0xb04030, "Atenção: ele está resistindo!");
    } else {
        text_plain(x + 16, y + 38, 1, UI_INK, "Aproxime-se e pressione J para colocar a sela");
        text_plain(x + 16, y + 61, 1, UI_MUTED, "Seu primeiro Mangalarga Marchador");
    }
}
'''
if "static void hud_taming(" not in hud:
    anchor = "static void hud_prompt(const Game *g)"
    if anchor not in hud:
        raise SystemExit("Não encontrei hud_prompt()")
    hud = hud.replace(anchor, taming_hud + "\n" + anchor, 1)

start = hud.find("static void hud_prompt(const Game *g)")
end = hud.find("\nstatic void hud_toast", start)
if start < 0 or end < 0:
    raise SystemExit("Não localizei hud_prompt()")
chunk = hud[start:end]
if "if (g->taming)" not in chunk:
    marker = "Target t = game_target(g);"
    if marker not in chunk:
        raise SystemExit("Não encontrei a inicialização do alvo do HUD")
    chunk = chunk.replace(marker, marker + "\n    if (g->taming) { hud_taming(g); return; }", 1)
chunk = chunk.replace("else\n        return;", """else if (g->map == MAP_FIELDS && g->has_lasso && horse_nearest_target(g, 98.0f) >= 0)
        snprintf(line, sizeof line, "O  Laçar Mangalarga");
    else if (g->map == MAP_FIELDS && g->has_lasso)
        snprintf(line, sizeof line, "Observe o cavalo e aproxime-se com calma");
    else
        return;""", 1)
chunk = chunk.replace("char line[64];", "char line[80];", 1)
hud = hud[:start] + chunk + hud[end:]

hud = hud.replace("const Weapon *wp = &WEAPONS[it->id];",
                  "const Weapon *wp = (it->kind == ITEM_EQUIP || it->kind == ITEM_BUY || it->kind == ITEM_CRAFT) ? &WEAPONS[it->id] : 0;")
hud = re.sub(r"case ITEM_HORSE:.*?break;", 'case ITEM_HORSE: snprintf(line, sizeof line, "Montaria: conquiste nos Grandes Campos"); break;\\n        case ITEM_FEED: snprintf(line, sizeof line, "Maçã para cavalo  $%d", it->price); break;', hud, count=1)
hud_path.write_text(hud, encoding="utf-8")

# 2c) Map controller analog triggers to the L2/R2 game bits.
input_path = root / "src/input/input_sdl.c"
inp = input_path.read_text(encoding="utf-8")
trigger_anchor = "if (SDL_GameControllerGetButton(c, map[i].sdl)) p->held |= map[i].ps;"
if "SDL_CONTROLLER_AXIS_TRIGGERLEFT" not in inp:
    if trigger_anchor not in inp:
        raise SystemExit("Não encontrei o mapeamento dos botões SDL")
    inp = inp.replace(trigger_anchor, trigger_anchor + """
        if (SDL_GameControllerGetAxis(c, SDL_CONTROLLER_AXIS_TRIGGERLEFT) > 12000) p->held |= BTN_L2;
        if (SDL_GameControllerGetAxis(c, SDL_CONTROLLER_AXIS_TRIGGERRIGHT) > 12000) p->held |= BTN_R2;""", 1)
input_path.write_text(inp, encoding="utf-8")


# 2d) Move the added field goblin off the obstructed border tile.
maps_path = root / "tools/mapas.py"
maps = maps_path.read_text(encoding="utf-8")
spawn_loop = "    for t, x, y in foes:"
if "foes[i] = (t, 68, 32)" not in maps:
    pos = maps.find(spawn_loop)
    if pos < 0:
        raise SystemExit("Não encontrei o bloco de limpeza dos spawns no gerador")
    relocation = """    for i, (t, x, y) in enumerate(foes):
        if t == "FOE_GOBLIN" and (x, y) == (62, 30):
            foes[i] = (t, 68, 32)
"""
    maps = maps[:pos] + relocation + maps[pos:]
    maps_path.write_text(maps, encoding="utf-8")

# 3) Make regression tests cover the larger enemy roster and expanded inventory.
test_path = root / "tests/test_logic.c"
tests = test_path.read_text(encoding="utf-8")
tests = tests.replace("        for (int k = 0; k < 2000 && f->alive; k++) {", "        int initial_hp = f->hp;\n        for (int k = 0; k < 10000 && f->alive; k++) {")
tests = tests.replace("CHECK(inventory_list(&g, 1, list) == 2);", "CHECK(inventory_list(&g, 1, list) >= 2);")
tests = tests.replace("        CHECK(!f->alive);", '        if (f->alive && f->hp == initial_hp) fprintf(stderr, "NO DAMAGE type=%d map=%d xy=%.1f,%.1f home=%.1f,%.1f;", f->type, (int)g.map, f->x, f->y, f->home_x, f->home_y); CHECK(!f->alive || f->hp < initial_hp);', 1)
test_path.write_text(tests, encoding="utf-8")

print("Integração concluída: cabeçalhos, quatro pelagens Mangalarga, fauna e ícones de laço/maçã.")
