#!/usr/bin/env python3
"""AETHEL v1.2: fix HUD text collisions and make inventory input/layout reliable."""
from pathlib import Path
import sys

root = Path(sys.argv[1]).resolve()

def read(rel):
    p = root / rel
    if not p.is_file():
        raise SystemExit("Arquivo ausente: " + rel)
    return p.read_text(encoding="utf-8")

def write(rel, value):
    (root / rel).write_text(value, encoding="utf-8", newline="\n")

def once(source, old, new, label):
    n = source.count(old)
    if n != 1:
        raise SystemExit(f"{label}: esperava 1 ocorrência, encontrei {n}")
    return source.replace(old, new, 1)

def replace_c_function(source, signature, replacement, label):
    start = source.find(signature)
    if start < 0:
        raise SystemExit(label + ": função não encontrada")
    brace = source.find("{", start)
    if brace < 0:
        raise SystemExit(label + ": abertura não encontrada")
    depth = 0
    end = -1
    for i in range(brace, len(source)):
        if source[i] == "{":
            depth += 1
        elif source[i] == "}":
            depth -= 1
            if depth == 0:
                end = i + 1
                break
    if end < 0:
        raise SystemExit(label + ": fechamento não encontrado")
    return source[:start] + replacement.rstrip() + source[end:]

# ---------------------------------------------------------------------
# 1) F1 alterna o grimório. Ele deixa de ocupar permanentemente a HUD.
# ---------------------------------------------------------------------
p = "include/aethel/input.h"
s = read(p)
s = once(s, "    int key_backspace_pressed;",
             "    int key_backspace_pressed;\n    int magic_guide_pressed;",
             "evento F1")
write(p, s)

p = "include/aethel/game.h"
s = read(p)
s = once(s, "    int test_profile;",
             "    int test_profile, magic_guide_visible;",
             "visibilidade do grimório")
write(p, s)

p = "src/input/input_sdl.c"
s = read(p)
s = once(s, "static int key_backspace_event;",
             "static int key_backspace_event;\nstatic int key_magic_guide_event;",
             "evento F1 no SDL")
s = once(s, "    key_backspace_event = 0;",
             "    key_backspace_event = 0;\n    key_magic_guide_event = 0;",
             "reset do evento F1")
s = once(s,
"""        if (ev.type == SDL_KEYDOWN && ev.key.keysym.scancode == SDL_SCANCODE_BACKSPACE)
            key_backspace_event = 1;""",
"""        if (ev.type == SDL_KEYDOWN && ev.key.keysym.scancode == SDL_SCANCODE_BACKSPACE)
            key_backspace_event = 1;
        if (ev.type == SDL_KEYDOWN && ev.key.repeat == 0 &&
            ev.key.keysym.scancode == SDL_SCANCODE_F1)
            key_magic_guide_event = 1;""",
"captura da tecla F1")
s = once(s, "    p->key_backspace_pressed = key_backspace_event;",
             "    p->key_backspace_pressed = key_backspace_event;\n    p->magic_guide_pressed = key_magic_guide_event;",
             "entrega do evento F1 ao jogo")
write(p, s)

p = "src/engine/game.c"
s = read(p)
s = once(s, "    g->frame++;\n    if (pressed & BTN_SELECT)",
"""    g->frame++;
    if (p->magic_guide_pressed && g->mode == GAME_WORLD) {
        g->magic_guide_visible = !g->magic_guide_visible;
        game_toast(g, g->magic_guide_visible ? "Grimório aberto (F1 fecha)" : "Grimório fechado");
    }
    if (pressed & BTN_SELECT)""",
"alternância F1 do grimório")
write(p, s)

# ---------------------------------------------------------------------
# 2) Grimório afastado do prompt e desenhado antes dos textos prioritários.
# ---------------------------------------------------------------------
p = "src/interface/hud.c"
s = read(p)
s = once(s, "    int y = gfx_screen_h() - h - 18;",
             "    int y = gfx_screen_h() - h - 70;",
             "grimório acima da faixa de interação")
s = once(s, "text_plain(x + 13, y + 9, 1, 0x8d3d9d, \"GRIMÓRIO — COMBOS DE MÃO\");",
             "text_plain(x + 13, y + 9, 1, 0x8d3d9d, \"GRIMÓRIO — COMBOS DE MÃO (F1 fecha)\");",
             "instrução para fechar grimório")
s = once(s,
"""    hud_status(g);
    hud_tracker(g);
    if (g->mode == GAME_WORLD)
        hud_prompt(g);
    hud_toast(g);
    if (g->mode == GAME_WORLD) hud_magic_guide(g);""",
"""    if (g->mode == GAME_WORLD && g->magic_guide_visible)
        hud_magic_guide(g);
    hud_status(g);
    hud_tracker(g);
    if (g->mode == GAME_WORLD)
        hud_prompt(g);
    hud_toast(g);""",
"ordem sem sobreposição da HUD")
write(p, s)

# ---------------------------------------------------------------------
# 3) Inventário: lista e cursor nunca apontam para uma célula vazia.
#    Q/I mudam abas; U/O mudam páginas; WASD navega; E usa/equipa.
# ---------------------------------------------------------------------
p = "src/inventory/inventory.c"
s = read(p)
s = replace_c_function(s, "void inventory_update(Game *g, unsigned pressed, unsigned nav)",
r'''
void inventory_update(Game *g, unsigned pressed, unsigned nav)
{
    int list[ITEM_DEFS];
    int total = inventory_list(g, g->inv_tab, list);
    int pages = (total + INV_PAGE_SIZE - 1) / INV_PAGE_SIZE;
    if (pages < 1) pages = 1;

    if (pressed & BTN_L1) {
        g->inv_tab = (g->inv_tab + INV_TABS - 1) % INV_TABS;
        g->inv_page = 0;
        g->inv_cursor = 0;
    }
    if (pressed & BTN_R1) {
        g->inv_tab = (g->inv_tab + 1) % INV_TABS;
        g->inv_page = 0;
        g->inv_cursor = 0;
    }

    total = inventory_list(g, g->inv_tab, list);
    pages = (total + INV_PAGE_SIZE - 1) / INV_PAGE_SIZE;
    if (pages < 1) pages = 1;
    if (pressed & BTN_L2) {
        g->inv_page = (g->inv_page + pages - 1) % pages;
        g->inv_cursor = 0;
    }
    if (pressed & BTN_R2) {
        g->inv_page = (g->inv_page + 1) % pages;
        g->inv_cursor = 0;
    }

    if (g->inv_page >= pages) g->inv_page = pages - 1;
    if (g->inv_page < 0) g->inv_page = 0;
    int page_start = g->inv_page * INV_PAGE_SIZE;
    int page_items = total - page_start;
    if (page_items > INV_PAGE_SIZE) page_items = INV_PAGE_SIZE;
    if (page_items < 0) page_items = 0;
    if (page_items == 0) g->inv_cursor = 0;
    else if (g->inv_cursor >= page_items) g->inv_cursor = page_items - 1;
    else if (g->inv_cursor < 0) g->inv_cursor = 0;

    if (page_items > 0) {
        int current = page_start + g->inv_cursor;
        if (nav & BTN_LEFT) current = current > 0 ? current - 1 : total - 1;
        if (nav & BTN_RIGHT) current = current + 1 < total ? current + 1 : 0;
        if ((nav & BTN_UP) && current >= INV_COLS) current -= INV_COLS;
        if ((nav & BTN_DOWN) && current + INV_COLS < total) current += INV_COLS;
        g->inv_page = current / INV_PAGE_SIZE;
        g->inv_cursor = current % INV_PAGE_SIZE;
    }

    if ((pressed & BTN_CROSS) && total > 0) {
        int index = g->inv_page * INV_PAGE_SIZE + g->inv_cursor;
        if (index >= 0 && index < total) {
            int item = list[index];
            if (item < WEAPON_COUNT || item >= IT_GEAR_FIRST)
                inventory_equip(g, item);
            else if (item == IT_POTION)
                combat_potion(g);
            else if (item == IT_APPLE)
                horse_feed(g);
        }
        /* Usar/equipar pode retirar o item da lista: corrige página e cursor. */
        total = inventory_list(g, g->inv_tab, list);
        pages = (total + INV_PAGE_SIZE - 1) / INV_PAGE_SIZE;
        if (pages < 1) pages = 1;
        if (g->inv_page >= pages) g->inv_page = pages - 1;
        page_start = g->inv_page * INV_PAGE_SIZE;
        page_items = total - page_start;
        if (page_items > INV_PAGE_SIZE) page_items = INV_PAGE_SIZE;
        if (page_items <= 0) g->inv_cursor = 0;
        else if (g->inv_cursor >= page_items) g->inv_cursor = page_items - 1;
    }

    if (pressed & (BTN_CIRCLE | BTN_START))
        g->mode = GAME_WORLD;
}
''', "navegação do inventário")
write(p, s)

# ---------------------------------------------------------------------
# 4) Mouse usa exatamente a geometria desenhada: abas de 70x66 e células
#    de 44x44 em grade 49x48. Antes, os hitboxes usavam 82/58 pixels.
# ---------------------------------------------------------------------
p = "src/engine/game.c"
s = read(p)
old_case = """    case GAME_INVENTORY:
        if (mouse_in_rect(p, 196, 68, 410, 28)) {
            int tab = (x - 196) / 82;
            if (tab >= 0 && tab < INV_TABS) {
                g->inv_tab = tab;
                g->inv_cursor = 0;
                selected = 1;
                *pressed &= (unsigned)~BTN_CROSS;
            }
        } else if (mouse_in_rect(p, 196, 104, 406, 174)) {
            int col = (x - 196) / 58;
            int row = (y - 104) / 58;
            if (col >= 0 && col < INV_COLS && row >= 0 && row < INV_ROWS) {
                g->inv_cursor = row * INV_COLS + col;
                selected = 1;
            }
        }
        break;"""
new_case = """    case GAME_INVENTORY: {
        int tab_hit = 0;
        for (int tab = 0; tab < INV_TABS; ++tab) {
            int tx = 196 + tab * 70;
            if (mouse_in_rect(p, tx, 68, 66, 26)) {
                g->inv_tab = tab;
                g->inv_page = 0;
                g->inv_cursor = 0;
                selected = tab_hit = 1;
                *pressed &= (unsigned)~BTN_CROSS;
                break;
            }
        }
        if (!tab_hit && mouse_in_rect(p, 196, 104, INV_COLS * 49, INV_ROWS * 48)) {
            int col = (x - 196) / 49;
            int row = (y - 104) / 48;
            int list[ITEM_DEFS];
            int count = inventory_list(g, g->inv_tab, list);
            int index = g->inv_page * INV_PAGE_SIZE + row * INV_COLS + col;
            if (col >= 0 && col < INV_COLS && row >= 0 && row < INV_ROWS && index < count) {
                g->inv_cursor = row * INV_COLS + col;
                selected = 1;
            } else {
                selected = 1;
                *pressed &= (unsigned)~BTN_CROSS;
            }
        }
        break;
    }"""
s = once(s, old_case, new_case, "hitboxes do inventário")
write(p, s)

# ---------------------------------------------------------------------
# 5) Painel de detalhes do item com descrição quebrada em linhas e
#    instruções corretas. O rodapé não fica sobre os dados do item.
# ---------------------------------------------------------------------
p = "src/interface/hud.c"
s = read(p)
a = s.find("void render_inventory(const Game *g)")
if a < 0:
    raise SystemExit("hud.c: render_inventory não encontrada")
b = s.find("\n}", a) + 2
if b < 2:
    raise SystemExit("hud.c: fechamento do render_inventory não encontrado")
inv = r'''
void render_inventory(const Game *g)
{
    static const char *const tabs[INV_TABS] = {"Tudo", "Armas", "Uso", "Material", "Missão", "Equip."};
    static const char *const gear[GEAR_COUNT] = {"Cabeça","Peito","Pernas","Mãos","Pés","Anel","Amuleto"};
    const Character *c = &g->slot[0].ch;
    int w = gfx_screen_w(), h = gfx_screen_h(), list[ITEM_DEFS];
    int n = inventory_list(g, g->inv_tab, list);
    int pages = (n + INV_PAGE_SIZE - 1) / INV_PAGE_SIZE;
    if (pages < 1) pages = 1;
    int page = g->inv_page < 0 ? 0 : g->inv_page;
    if (page >= pages) page = pages - 1;
    int cursor = g->inv_cursor;
    int page_items = n - page * INV_PAGE_SIZE;
    if (page_items > INV_PAGE_SIZE) page_items = INV_PAGE_SIZE;
    if (page_items < 0) page_items = 0;
    if (page_items == 0) cursor = 0;
    else if (cursor >= page_items) cursor = page_items - 1;
    char line[160];

    gfx_fill(0, 0, w, h, 0x100818, 64);
    ui_panel(16, 16, w - 32, h - 32);
    text_plain(36, 30, 2, 0x9a3a18, "Inventário");
    snprintf(line, sizeof line, "$ %d", c->coins);
    text_plain(w - 40 - text_width(line, 2), 30, 2, 0x9a6a00, line);

    for (int i = 0; i < INV_TABS; ++i) {
        int x = 196 + i * 70;
        gfx_fill(x, 68, 66, 26, i == g->inv_tab ? 0xa65e2a : 0xdfbd80, 128);
        text_plain(x + (66 - text_width(tabs[i], 1)) / 2, 72, 1,
                   i == g->inv_tab ? UI_CREAM : UI_INK, tabs[i]);
    }

    slot_box(36, 68, 144, 0);
    ui_hero(60, 78, 4, (g->frame / 70) % 4 == 3 ? DIR_LEFT : (int)((g->frame / 70) % 4), 0);
    slot_box(36, 218, 42, 0);
    if (c->weapon >= 0 && c->weapon < WEAPON_COUNT) {
        icon(ITEMS[c->weapon].icon, 41, 223, 2);
        text_plain(88, 228, 1, UI_INK, ITEMS[c->weapon].name);
    }
    for (int i = 0; i < GEAR_COUNT; ++i) {
        int y = 254 + i * 21;
        gfx_fill(36, y, 144, 18, 0xd8b878, 96);
        text_plain(42, y + 1, 1, UI_MUTED, gear[i]);
        if (c->gear[i] >= IT_GEAR_FIRST && c->gear[i] < ITEM_DEFS)
            text_plain(100, y + 1, 1, UI_INK, ITEMS[c->gear[i]].name);
        else
            text_plain(148, y + 1, 1, UI_MUTED, "-");
    }

    int start = page * INV_PAGE_SIZE;
    for (int i = 0; i < INV_PAGE_SIZE; ++i) {
        int x = 196 + (i % INV_COLS) * 49;
        int y = 104 + (i / INV_COLS) * 48;
        int index = start + i;
        if (index >= n) break;
        int item = list[index];
        slot_box(x, y, 44, i == cursor && page == g->inv_page);
        icon(ITEMS[item].icon, x + 6, y + 6, 2);
        int equipped = item < WEAPON_COUNT ? item == c->weapon :
            (item >= IT_GEAR_FIRST && item < ITEM_DEFS &&
             ITEMS[item].gear_slot >= 0 && ITEMS[item].gear_slot < GEAR_COUNT &&
             c->gear[ITEMS[item].gear_slot] == item);
        if (equipped) {
            text_draw(x + 4, y + 3, 1, UI_GOLD, "E");
        } else if (item_count(g, item) > 1) {
            snprintf(line, sizeof line, "%d", item_count(g, item));
            text_draw(x + 34 - text_width(line, 1), y + 27, 1, 0xffffff, line);
        }
    }

    gfx_fill(196, 300, w - 232, 2, 0xa65e2a, 128);
    if (n > 0 && start + cursor < n) {
        int item = list[start + cursor];
        int qty = item_count(g, item);
        text_plain(198, 307, 1, 0x9a3a18, ITEMS[item].name);

        WrapLine wrapped[2];
        int rows = text_wrap(ITEMS[item].desc, 66, wrapped, 2);
        if (rows < 1) rows = 1;
        for (int i = 0; i < rows && i < 2; ++i)
            text_plain(198, 324 + i * 13, 1, UI_INK, wrapped[i]);

        int detail_y = 324 + rows * 13;
        if (item >= IT_GEAR_FIRST && item < ITEM_DEFS) {
            snprintf(line, sizeof line, "ATQ +%d   DEF +%d   MAG +%d   Raridade %d   Qtd %d",
                     ITEMS[item].atk, ITEMS[item].defense, ITEMS[item].magic,
                     ITEMS[item].rarity + 1, qty);
            text_plain(198, detail_y, 1, UI_INK, line);
            text_plain(198, detail_y + 15, 1, UI_MUTED, "E: equipar / trocar");
        } else if (item < WEAPON_COUNT) {
            snprintf(line, sizeof line, "Ataque %d   Alcance %d   Qtd %d",
                     WEAPONS[item].atk, WEAPONS[item].range, qty);
            text_plain(198, detail_y, 1, UI_INK, line);
            text_plain(198, detail_y + 15, 1, UI_MUTED, "E: equipar");
        } else {
            snprintf(line, sizeof line, "Quantidade: %d", qty);
            text_plain(198, detail_y, 1, UI_INK, line);
            if (item == IT_POTION || item == IT_APPLE)
                text_plain(198, detail_y + 15, 1, UI_MUTED, "E: usar");
            else
                text_plain(198, detail_y + 15, 1, UI_MUTED, "Item de missão / recurso");
        }
    } else {
        text_plain(198, 307, 1, UI_MUTED, "Nenhum item nesta aba.");
        text_plain(198, 324, 1, UI_MUTED, "Derrote criaturas, colete saques ou visite o ferreiro.");
    }

    snprintf(line, sizeof line, "Página %d/%d   Itens: %d", page + 1, pages, n);
    text_plain(198, 389, 1, UI_MUTED, line);
    text_plain(198, 404, 1, UI_MUTED,
               "WASD mover | Q/I abas | U/O páginas | E usar/equipar | Esc voltar");
}
'''
s = s[:a] + inv + s[b:]
s = once(s,
"""    snprintf(line, sizeof line, "Página %d/%d   Itens %d   Q/E abas   U/O páginas",
             g->inv_page + 1, pages, n);""",
"""    snprintf(line, sizeof line, "Página %d/%d   Itens %d",
             g->inv_page + 1, pages, n);""",
"texto antigo de paginação não deve reaparecer")
write(p, s)

# ---------------------------------------------------------------------
# 6) Teste automático da paginação e da troca de equipamento no inventário.
# ---------------------------------------------------------------------
p = "tests/test_logic.c"
s = read(p)
anchor = """    CHECK(h->weapon == list[0]);
    press(BTN_CIRCLE);
    CHECK(g.mode == GAME_WORLD);

    /* derrota:"""
test = """    CHECK(h->weapon == list[0]);

    /* v1.2: 40 peças no inventário exercitam a segunda página e o cursor. */
    g.inv_tab = 5;
    g.inv_page = 0;
    g.inv_cursor = 0;
    for (int i = 0; i < 40; ++i)
        h->items[IT_GEAR_FIRST + i] = 1;
    CHECK(inventory_list(&g, 5, list) >= 40);
    inventory_update(&g, BTN_R2, 0);
    CHECK(g.inv_page == 1 && g.inv_cursor == 0);
    inventory_update(&g, 0, BTN_RIGHT);
    CHECK(g.inv_cursor == 1);
    inventory_update(&g, BTN_L2, 0);
    CHECK(g.inv_page == 0 && g.inv_cursor == 1);
    g.inv_cursor = 0;
    inventory_update(&g, BTN_CROSS, 0);
    CHECK(h->gear[ITEMS[IT_GEAR_FIRST].gear_slot] == IT_GEAR_FIRST);
    CHECK(item_count(&g, IT_GEAR_FIRST) == 0);
    inventory_update(&g, BTN_CIRCLE, 0);
    CHECK(g.mode == GAME_WORLD);

    /* derrota:"""
s = once(s, anchor, test, "teste de paginação e equipamento")
write(p, s)

print("AETHEL v1.2 UI/Inventory patch applied: F1 grimório toggle, collision-free HUD, corrected mouse hitboxes, safe page navigation, wrapped item details and regression checks.")
