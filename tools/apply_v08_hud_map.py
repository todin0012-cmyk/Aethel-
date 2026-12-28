#!/usr/bin/env python3
"""AETHEL v0.8: Skyrim-inspired compass/HUD, full-screen menu map and horse breeds."""
from pathlib import Path
import re
import sys

root = Path(sys.argv[1]).resolve()

def edit(rel, transform):
    p = root / rel
    if not p.is_file():
        raise SystemExit(f"Arquivo ausente: {rel}")
    s = p.read_text(encoding="utf-8")
    out = transform(s)
    if out != s:
        p.write_text(out, encoding="utf-8", newline="\n")
    return out

def once(s, old, new, label):
    if new in s:
        return s
    n = s.count(old)
    if n != 1:
        raise SystemExit(f"Patch {label}: esperado 1 trecho, encontrado {n}")
    return s.replace(old, new, 1)

# Core state: compass waypoint, full-screen map cursor and stamina.
def game_header(s):
    s = once(s,
        "typedef enum { GAME_TITLE, GAME_CREATE, GAME_WORLD, GAME_DIALOGUE, GAME_PAUSE, GAME_QUESTS, GAME_SHEET, GAME_SHOP, GAME_INVENTORY } GameMode;",
        "typedef enum { GAME_TITLE, GAME_CREATE, GAME_WORLD, GAME_DIALOGUE, GAME_PAUSE, GAME_QUESTS, GAME_SHEET, GAME_SHOP, GAME_INVENTORY, GAME_MAP } GameMode;",
        "GameMode")
    anchor = "    int inv_tab, inv_cursor;\n} Game;"
    s = once(s, anchor,
        "    int inv_tab, inv_cursor;\n"
        "    int waypoint_active;\n"
        "    float waypoint_x, waypoint_y;\n"
        "    int map_cursor_x, map_cursor_y;\n"
        "} Game;", "Game waypoint fields")
    return s
edit("include/aethel/game.h", game_header)

def horse_header(s):
    return once(s,
        "    HORSE_BREED_MANGALARGA_MARCHADOR = 0,\n    HORSE_BREED_COUNT",
        "    HORSE_BREED_MANGALARGA_MARCHADOR = 0,\n"
        "    HORSE_BREED_ARABE,\n    HORSE_BREED_QUARTO_DE_MILHA,\n"
        "    HORSE_BREED_CRIOULO,\n    HORSE_BREED_APPALOOSA,\n"
        "    HORSE_BREED_COUNT", "horse breed enum")
edit("include/aethel/horse.h", horse_header)

def player_header(s):
    return once(s, "    float speed;\n} Player;", "    float speed;\n    float stamina;\n} Player;", "player stamina")
edit("include/aethel/player.h", player_header)

def input_header(s):
    return once(s, "    int key_backspace_pressed;\n} PadState;",
                "    int key_backspace_pressed;\n    int sprint;\n} PadState;", "sprint input")
edit("include/aethel/input.h", input_header)

def player_source(s):
    return once(s, "    p->speed = PLAYER_SPEED;\n}",
                "    p->speed = PLAYER_SPEED;\n    p->stamina = 100.0f;\n}", "initial stamina")
edit("src/characters/player.c", player_source)

def input_source(s):
    s = once(s,
        "    if (key_down(keys, SDL_SCANCODE_U)) p->held |= BTN_L2;",
        "    if (key_down(keys, SDL_SCANCODE_U)) p->held |= BTN_L2;\n"
        "    p->sprint = key_down(keys, SDL_SCANCODE_LSHIFT) || key_down(keys, SDL_SCANCODE_RSHIFT);",
        "shift sprint")
    return once(s,
        "        if (SDL_GameControllerGetButton(c, map[i].sdl)) p->held |= map[i].ps;",
        "        if (SDL_GameControllerGetButton(c, map[i].sdl)) p->held |= map[i].ps;\n"
        "        if (SDL_GameControllerGetButton(c, SDL_CONTROLLER_BUTTON_LEFTSTICK)) p->sprint = 1;",
        "controller sprint")
edit("src/input/input_sdl.c", input_source)

# Add a sixth pause-menu row and the menu-only full world map.
def game_source(s):
    s = once(s, '#include "aethel/gfx.h"\n',
        '#include "aethel/gfx.h"\n\n#define V08_MAP_X 38\n#define V08_MAP_Y 82\n#define V08_MAP_W 564\n#define V08_MAP_H 282\n', "map constants")
    old_mouse = '''    case GAME_PAUSE:
        if (mouse_in_rect(p, screen_w / 2 - 116, screen_h / 2 - 46, 232, 132)) {
            int row = (y - (screen_h / 2 - 40) + 8) / 25;
            if (row >= 0 && row < 5) { g->menu = row; selected = 1; }
        }
        break;'''
    new_mouse = '''    case GAME_PAUSE:
        if (mouse_in_rect(p, screen_w / 2 - 116, screen_h / 2 - 76, 232, 156)) {
            int row = (y - (screen_h / 2 - 62) + 8) / 25;
            if (row >= 0 && row < 6) { g->menu = row; selected = 1; }
        }
        break;
    case GAME_MAP:
        if (p->mouse_clicked && mouse_in_rect(p, V08_MAP_X, V08_MAP_Y, V08_MAP_W, V08_MAP_H)) {
            float tx = (float)(x - V08_MAP_X) * WORLD.w / (float)V08_MAP_W;
            float ty = (float)(y - V08_MAP_Y) * WORLD.h / (float)V08_MAP_H;
            g->map_cursor_x = (int)tx;
            g->map_cursor_y = (int)ty;
            if (g->map_cursor_x < 0) g->map_cursor_x = 0;
            if (g->map_cursor_x >= WORLD.w) g->map_cursor_x = WORLD.w - 1;
            if (g->map_cursor_y < 0) g->map_cursor_y = 0;
            if (g->map_cursor_y >= WORLD.h) g->map_cursor_y = WORLD.h - 1;
            selected = 1;
        }
        break;'''
    s = once(s, old_mouse, new_mouse, "pause/map mouse selection")
    old_pause = '''    case GAME_PAUSE:
        if (nav & BTN_UP) g->menu = (g->menu + 4) % 5;
        if (nav & BTN_DOWN) g->menu = (g->menu + 1) % 5;
        if (pressed & (BTN_CIRCLE | BTN_START)) {
            g->mode = GAME_WORLD;
        } else if (pressed & BTN_CROSS) {
            static const GameMode to[5] = {GAME_WORLD, GAME_INVENTORY, GAME_SHEET, GAME_QUESTS, GAME_TITLE};
            g->mode = to[g->menu];
            g->menu = g->mode == GAME_TITLE ? 1 : 0;
            if (g->mode == GAME_INVENTORY)
                inventory_open(g);
        }
        break;'''
    new_pause = '''    case GAME_PAUSE:
        if (nav & BTN_UP) g->menu = (g->menu + 5) % 6;
        if (nav & BTN_DOWN) g->menu = (g->menu + 1) % 6;
        if (pressed & (BTN_CIRCLE | BTN_START)) {
            g->mode = GAME_WORLD;
        } else if (pressed & BTN_CROSS) {
            static const GameMode to[6] = {GAME_WORLD, GAME_INVENTORY, GAME_SHEET, GAME_MAP, GAME_QUESTS, GAME_TITLE};
            g->mode = to[g->menu];
            g->menu = g->mode == GAME_TITLE ? 1 : 0;
            if (g->mode == GAME_INVENTORY)
                inventory_open(g);
            if (g->mode == GAME_MAP) {
                g->map_cursor_x = (int)(g->slot[0].body.x / TILE_SIZE);
                g->map_cursor_y = (int)(g->slot[0].body.y / TILE_SIZE);
            }
        }
        break;
    case GAME_MAP:
        if (nav & BTN_LEFT)  g->map_cursor_x--;
        if (nav & BTN_RIGHT) g->map_cursor_x++;
        if (nav & BTN_UP)    g->map_cursor_y--;
        if (nav & BTN_DOWN)  g->map_cursor_y++;
        if (g->map_cursor_x < 0) g->map_cursor_x = 0;
        if (g->map_cursor_x >= WORLD.w) g->map_cursor_x = WORLD.w - 1;
        if (g->map_cursor_y < 0) g->map_cursor_y = 0;
        if (g->map_cursor_y >= WORLD.h) g->map_cursor_y = WORLD.h - 1;
        if ((pressed & (BTN_CROSS | BTN_START)) && !p->mouse_clicked) {
            g->waypoint_x = g->map_cursor_x * TILE_SIZE + TILE_SIZE * 0.5f;
            g->waypoint_y = g->map_cursor_y * TILE_SIZE + TILE_SIZE * 0.5f;
            g->waypoint_active = 1;
            g->mode = GAME_WORLD;
            game_toast(g, "Destino marcado na bússola");
        } else if (pressed & (BTN_CIRCLE | BTN_TRIANGLE)) {
            g->mode = GAME_WORLD;
        }
        break;'''
    s = once(s, old_pause, new_pause, "pause and map state")
    # Drain stamina only while sprinting; recover while walking normally or resting.
    needle = '''    WildHorse *mount = horse_owned(g);
    s->body.speed = CLASSES[s->ch.cls].speed * (g->mounted ? horse_mount_multiplier(mount) : 1.0f);
    if (p->mx < -0.3f) g->face_left = 1;'''
    repl = '''    WildHorse *mount = horse_owned(g);
    s->body.speed = CLASSES[s->ch.cls].speed * (g->mounted ? horse_mount_multiplier(mount) : 1.0f);
    int moving_input = fabsf(p->mx) + fabsf(p->my) > 0.12f;
    if (p->sprint && moving_input && s->body.stamina > 0.5f) {
        s->body.speed *= 1.48f;
        s->body.stamina -= dt * 23.0f;
        if (g->mounted && mount) {
            mount->stamina_now -= dt * 18.0f;
            if (mount->stamina_now < 0.0f) mount->stamina_now = 0.0f;
        }
    } else {
        s->body.stamina += dt * 15.0f;
        if (g->mounted && mount) {
            mount->stamina_now += dt * 8.0f;
            if (mount->stamina_now > 100.0f) mount->stamina_now = 100.0f;
        }
    }
    if (s->body.stamina < 0.0f) s->body.stamina = 0.0f;
    if (s->body.stamina > 100.0f) s->body.stamina = 100.0f;
    if (p->mx < -0.3f) g->face_left = 1;'''
    s = once(s, needle, repl, "stamina sprint gameplay")
    return s
edit("src/engine/game.c", game_source)

# Minimal HUD with health, stamina, magicka and a directional compass. No on-screen minimap.
def hud_source(s):
    new_hud = r'''
static void hud_meter_clean(int x, int y, int w, float value, float maximum, uint32_t color)
{
    int fill = maximum > 0.0f ? (int)(w * value / maximum) : 0;
    if (fill < 0) fill = 0;
    if (fill > w) fill = w;
    gfx_fill(x, y, w, 7, 0x111820, 112);
    gfx_fill(x, y, fill, 7, color, 128);
    if (fill > 1) gfx_fill(x, y, fill, 1, 0xffffff, 46);
}

static float compass_wrap(float a)
{
    const float pi = 3.14159265358979323846f;
    while (a > pi) a -= 2.0f * pi;
    while (a < -pi) a += 2.0f * pi;
    return a;
}

static void hud_skyrim_compass(const Game *g)
{
    const Player *p = &g->slot[0].body;
    const float pi = 3.14159265358979323846f;
    float heading = p->dir == DIR_UP ? 0.0f :
                    p->dir == DIR_RIGHT ? pi * 0.5f :
                    p->dir == DIR_DOWN ? pi : -pi * 0.5f;
    int w = 320, x = (gfx_screen_w() - w) / 2, y = 10, cx = gfx_screen_w() / 2;
    gfx_fill(x, y, w, 24, 0x101820, 112);
    gfx_fill(x + 12, y + 17, w - 24, 1, 0xd8d5c7, 90);
    for (int i = -6; i <= 6; ++i) {
        int tx = cx + i * 23;
        gfx_fill(tx, y + (i == 0 ? 5 : 11), 1, i == 0 ? 10 : 5, i == 0 ? 0xffffff : 0xb8c1c8, 112);
    }
    static const char *const labels[4] = {"N", "L", "S", "O"};
    const float bearings[4] = {0.0f, pi * 0.5f, pi, -pi * 0.5f};
    for (int i = 0; i < 4; ++i) {
        float rel = compass_wrap(bearings[i] - heading);
        if (fabsf(rel) <= pi * 0.92f) {
            int px = cx + (int)(rel / pi * (w * 0.47f));
            text_centered(px, y + 2, 1, 0xe3e5dc, labels[i]);
        }
    }
    if (g->waypoint_active) {
        float dx = g->waypoint_x - p->x, dy = g->waypoint_y - p->y;
        float bearing = atan2f(dx, -dy);
        float rel = compass_wrap(bearing - heading);
        int mx = cx + (int)(rel / pi * (w * 0.47f));
        gfx_fill(mx - 3, y + 6, 7, 7, 0xf2c14a, 128);
        gfx_fill(mx - 1, y + 8, 3, 3, 0x5a3b19, 128);
        char d[24];
        snprintf(d, sizeof d, "%dm", (int)(sqrtf(dx * dx + dy * dy) / 16.0f));
        text_plain(x + w - 42, y + 2, 1, 0xf2c14a, d);
    }
}

static void hud_skyrim_meters(const Game *g)
{
    const Character *c = &g->slot[0].ch;
    const Player *p = &g->slot[0].body;
    const WildHorse *h = g->mounted ? horse_owned_const(g) : 0;
    int w = 132, gap = 18, total = w * 3 + gap * 2;
    int x = (gfx_screen_w() - total) / 2, y = gfx_screen_h() - 28;
    float vigor = h ? h->stamina_now : p->stamina;
    text_plain(x, y - 14, 1, 0xe6e2d8, "VIDA");
    text_plain(x + w + gap, y - 14, 1, 0xe6e2d8, "VIGOR");
    text_plain(x + (w + gap) * 2, y - 14, 1, 0xe6e2d8, "MAGIA");
    hud_meter_clean(x, y, w, (float)c->hp, (float)hero_max_hp(c), 0xc94c45);
    hud_meter_clean(x + w + gap, y, w, vigor, 100.0f, 0x4c9b63);
    hud_meter_clean(x + (w + gap) * 2, y, w, (float)c->mp, (float)hero_max_mp(c), 0x497fce);
}

static void render_full_map_menu(const Game *g)
{
    int sw = gfx_screen_w(), sh = gfx_screen_h();
    const int mx = 38, my = 82, mw = 564, mh = 282;
    gfx_fill(0, 0, sw, sh, 0x11191b, 126);
    text_centered(sw / 2, 24, 2, 0xe6d9b8, "MAPA DO MUNDO");
    text_centered(sw / 2, 51, 1, 0xb6c2ad, "Escolha um ponto; a bússola mostrará o caminho");
    gfx_fill(mx - 5, my - 5, mw + 10, mh + 10, 0x252a24, 128);
    gfx_fill(mx - 2, my - 2, mw + 4, mh + 4, 0xc6b58e, 128);
    static const struct { char ch; uint32_t color; } palette[] = {
        {'.',0x668b4b},{',',0x9bae65},{'*',0xc3c47a},{';',0x4d713e},
        {':',0xb7a078},{'=',0x8caaad},{'~',0x4387a1},{'_',0x756c62},
        {'T',0x254b32},{'O',0x315c36},{'t',0x477345},{'b',0x6d8a4b},
        {'r',0x8d8a73},{'R',0x696e69},{'s',0x77786b},{'f',0x526c45},
        {'L',0x9b8358},{'g',0xc5b47a},{'D',0x315d37},{'F',0x406a3d}
    };
    for (int ty = 0; ty < WORLD.h; ++ty) {
        int y0 = my + ty * mh / WORLD.h;
        int y1 = my + (ty + 1) * mh / WORLD.h;
        for (int tx = 0; tx < WORLD.w; ++tx) {
            char ch = map_char(&WORLD, tx, ty);
            uint32_t color = 0x668b4b;
            for (unsigned k = 0; k < sizeof palette / sizeof palette[0]; ++k)
                if (palette[k].ch == ch) { color = palette[k].color; break; }
            int x0 = mx + tx * mw / WORLD.w;
            int x1 = mx + (tx + 1) * mw / WORLD.w;
            gfx_fill(x0, y0, x1 - x0 + 1, y1 - y0 + 1, color, 128);
        }
    }
    for (int i = 0; i < MAP_COUNT; ++i) {
        const MapRegion *r = &REGIONS[i];
        int tx = (r->x0 + r->x1) / 2, ty = (r->y0 + r->y1) / 2;
        int px = mx + tx * mw / WORLD.w;
        int py = my + ty * mh / WORLD.h;
        text_centered(px, py - 4, 1, 0xf1e4c5, r->name);
    }
    if (g->waypoint_active) {
        int tx = (int)(g->waypoint_x / TILE_SIZE), ty = (int)(g->waypoint_y / TILE_SIZE);
        int px = mx + tx * mw / WORLD.w, py = my + ty * mh / WORLD.h;
        gfx_fill(px - 4, py - 1, 9, 3, 0xf2c14a, 128);
        gfx_fill(px - 1, py - 4, 3, 9, 0xf2c14a, 128);
    }
    {
        int tx = (int)(g->slot[0].body.x / TILE_SIZE), ty = (int)(g->slot[0].body.y / TILE_SIZE);
        int px = mx + tx * mw / WORLD.w, py = my + ty * mh / WORLD.h;
        gfx_fill(px - 3, py - 3, 7, 7, 0xe8f3ff, 128);
        gfx_fill(px - 1, py - 1, 3, 3, 0x2452a2, 128);
    }
    {
        int px = mx + g->map_cursor_x * mw / WORLD.w;
        int py = my + g->map_cursor_y * mh / WORLD.h;
        gfx_fill(px - 5, py - 1, 11, 2, 0xffffff, 128);
        gfx_fill(px - 1, py - 5, 2, 11, 0xffffff, 128);
    }
#ifdef AETHEL_PC_CONTROLS
    text_centered(sw / 2, sh - 45, 1, 0xe6d9b8, "Clique ou use as setas para escolher   E: marcar destino   Esc: voltar");
#else
    text_centered(sw / 2, sh - 45, 1, 0xe6d9b8, "Direcional: escolher   X: marcar destino   Círculo: voltar");
#endif
    if (g->waypoint_active)
        text_centered(sw / 2, sh - 25, 1, 0xf2c14a, "Um destino já está marcado na bússola");
}
'''
    pat = r"void render_hud\(const Game \*g, const PadState pads\[PAD_COUNT\], int fps\)\n\{.*?\n\}\n\nstatic void dialogue_box"
    if re.search(pat, s, re.S):
        s = re.sub(pat, new_hud + "\nvoid render_hud(const Game *g, const PadState pads[PAD_COUNT], int fps)\n{\n"
                   "    char line[80];\n    hud_skyrim_compass(g);\n    hud_skyrim_meters(g);\n"
                   "    if (g->mode == GAME_WORLD) hud_prompt(g);\n    hud_toast(g);\n"
                   "    if (g->debug) {\n"
                   "        snprintf(line, sizeof line, \"FPS %d  J1: %s  J2: %s\", fps, pad_label(&pads[0]), pad_label(&pads[1]));\n"
                   "        text_draw(24, gfx_screen_h() - 58, 1, 0xffffff, line);\n"
                   "    }\n}\n\nstatic void dialogue_box",
                   s, count=1, flags=re.S)
    elif "static void render_full_map_menu(" not in s:
        raise SystemExit("Não encontrei render_hud para substituir")
    s = once(s,
        'static const char *const items[5] = {"Continuar", "Inventário", "Personagem", "Missões", "Voltar ao título"};',
        'static const char *const items[6] = {"Continuar", "Inventário", "Personagem", "Mapa", "Missões", "Voltar ao título"};',
        "pause menu labels")
    s = once(s,
        "    ui_panel(w / 2 - 130, h / 2 - 96, 260, 192);\n"
        '    text_plain(w / 2 - 50, h / 2 - 80, 2, 0x9a3a18, "PAUSA");\n'
        "    for (int i = 0; i < 5; i++) {\n"
        "        int y = h / 2 - 40 + i * 25;",
        "    ui_panel(w / 2 - 130, h / 2 - 118, 260, 236);\n"
        '    text_plain(w / 2 - 50, h / 2 - 102, 2, 0x9a3a18, "PAUSA");\n'
        "    for (int i = 0; i < 6; i++) {\n"
        "        int y = h / 2 - 72 + i * 25;",
        "pause menu layout")
    s = once(s, "text_centered(w / 2, h / 2 + 82, 1, UI_MUTED, \"WASD / roda: navegar   Enter / clique: selecionar\");",
                "text_centered(w / 2, h / 2 + 104, 1, UI_MUTED, \"WASD / roda: navegar   Enter / clique: selecionar\");",
                "pause footer")
    s = once(s, "    case GAME_PAUSE: pause_menu(g); break;",
                "    case GAME_PAUSE: pause_menu(g); break;\n    case GAME_MAP: render_full_map_menu(g); break;",
                "map overlay")
    # Refine taming instructions and show tension as well as trust.
    s = s.replace('"Aperte J no pulso para acalmar"', '"Aperte E no momento certo para acalmar"')
    s = s.replace('"Doma do Mangalarga"', '"Doma: observe a puxada do cavalo"')
    s = s.replace('"Seu primeiro Mangalarga Marchador"', '"Segure a corda, equilibre e acalme o animal"')
    s = once(s,
        '        bar(x + 94, y + 69, 202, (int)g->tame_progress, 100, 0x4c9b46);',
        '        bar(x + 94, y + 69, 202, (int)g->tame_progress, 100, 0x4c9b46);\n'
        '        text_plain(x + 16, y + 82, 1, UI_MUTED, "Resistência");\n'
        '        bar(x + 94, y + 84, 202, (int)g->tame_struggle, 100, 0xc94c45);',
        "taming struggle meter")
    return s
edit("src/interface/hud.c", hud_source)

# Breed-aware pixel art: five silhouettes, four coats, two facings and two animation frames.
def art_source(s):
    if "def horse_breed_coat(" not in s:
        add = r'''
HORSE_BREED_KEYS = ("mangalarga", "arabe", "quarto", "crioulo", "appaloosa")

def horse_breed_coat(f, coat, breed):
    im = horse_coat(f, coat)
    from PIL import ImageDraw
    d = ImageDraw.Draw(im)
    body, shade, light, mane, mid = [c(v) for v in HORSE_COATS[coat]]
    if breed == "arabe":
        d.ellipse((7, 8, 26, 19), fill=body)
        d.polygon([(20, 11), (25, 2), (29, 0), (31, 4), (27, 16)], fill=body)
        d.line((26, 4, 22, 12, 20, 15), fill=mane, width=2)
        d.line((7, 12, 1, 16, 0, 20), fill=mane, width=2)
        d.line((9, 18, 8, 27), fill=shade, width=2)
    elif breed == "quarto":
        d.ellipse((3, 8, 30, 23), fill=shade)
        d.ellipse((5, 7, 29, 21), fill=body)
        d.polygon([(21, 11), (27, 4), (33, 5), (32, 17), (26, 20)], fill=body)
        d.line((8, 19, 8, 25), fill=shade, width=4)
        d.line((13, 19, 14, 25), fill=shade, width=4)
        d.line((22, 19, 23, 25), fill=shade, width=4)
        d.line((27, 18, 26, 24), fill=shade, width=4)
        d.line((10, 10, 24, 10), fill=light, width=2)
    elif breed == "crioulo":
        d.ellipse((4, 8, 29, 22), fill=shade)
        d.ellipse((6, 7, 28, 20), fill=body)
        d.polygon([(21, 10), (26, 4), (32, 4), (31, 16), (26, 19)], fill=body)
        d.line((24, 6, 21, 12, 20, 15), fill=mane, width=4)
        d.line((7, 13, 2, 17, 1, 22), fill=mane, width=4)
        d.line((9, 18, 8, 25), fill=shade, width=4)
        d.line((24, 18, 24, 25), fill=shade, width=4)
    elif breed == "appaloosa":
        d.ellipse((5, 8, 28, 21), fill=body)
        d.ellipse((15, 9, 27, 20), fill=light)
        for x, y in ((17, 12), (21, 15), (24, 11), (19, 18), (14, 15)):
            d.ellipse((x, y, x + 2, y + 1), fill=shade)
        d.line((9, 18, 9, 26), fill=shade, width=3)
        d.line((24, 18, 24, 25), fill=shade, width=3)
    else:  # Mangalarga Marchador: silhueta alongada e membros de marcha
        d.ellipse((5, 8, 28, 21), fill=body)
        d.line((11, 18, 9 + f * 2, 27), fill=shade, width=3)
        d.line((22, 18, 24 - f * 2, 26), fill=shade, width=3)
        d.line((25, 7, 22, 10, 21, 14), fill=mane, width=3)
    return outline(im, c("251b18"))

for breed in HORSE_BREED_KEYS:
    for coat in HORSE_COATS:
        for side, mirror in (("r", False), ("l", True)):
            for f in (0, 1):
                def make_breed_horse(breed=breed, coat=coat, f=f, mirror=mirror):
                    im = horse_breed_coat(f, coat, breed)
                    return im.transpose(Image.FLIP_LEFT_RIGHT) if mirror else im
                SPRITES.append((f"horse_{breed}_{coat}_{side}{f}", make_breed_horse))
'''
        anchor = 'SPRITES += [(f"bird{f}", (lambda f=f: bird(f))) for f in (0, 1)]'
        if anchor not in s:
            raise SystemExit("Âncora dos sprites de fauna ausente")
        s = s.replace(anchor, anchor + "\n" + add, 1)
    return re.sub(r"def atlas\(w=\d+,\s*h=\d+\):", "def atlas(w=768, h=512):", s, count=1)
edit("tools/arte_criaturas.py", art_source)

def map_source(s):
    s = once(s, "fx0, fy0, fw, fh = 60, 0, 132, 36",
                "fx0, fy0, fw, fh = 60, 4, 132, 44", "larger relocated field dimensions")
    s = once(s, "for yy in range(20, 36): field[yy][64] = \":\"",
                "for yy in range(28, 44): field[yy][64] = \":\"", "longer southern trail")
    s = once(s, "field[35][64] = \":\"\n    field[34][64] = \":\"",
                "field[43][64] = \":\"\n    field[42][64] = \":\"", "field exit")
    s = once(s, '(60, 0, 191, 35, "Campos Verdes", 0, 0)',
                '(60, 4, 191, 47, "Campos Verdes", 0, 0)', "map field region")
    s = once(s, "for y in range(2, 45):", "for y in range(2, 49):", "north pasture fill")
    s = once(s, "in_fields = 60 <= x < WW and 2 <= y < 45",
                "in_fields = 60 <= x < WW and 4 <= y < 48", "pasture water bounds")
    s = once(s, "(178, 31, 3, 2)):",
                "(178, 31, 3, 2), (150, 36, 5, 3), (178, 8, 4, 2)):",
                "additional pasture ponds")
    # The larger field is shifted south four tiles, with extra water pockets in its east pasture.
    s = once(s,
        'for cx, cy, rx, ry in ((82, 18, 7, 4), (170, 30, 8, 5), (118, 48, 4, 3), (48, 20, 3, 5),',
        'for cx, cy, rx, ry in ((82, 18, 7, 4), (170, 30, 8, 5), (118, 48, 4, 3), (48, 20, 3, 5),',
        "map water anchor")
    return s
edit("tools/mapas.py", map_source)

def horse_source(s):
    s = once(s, "#define FIELD_Y0 2\n#define FIELD_Y1 43",
                "#define FIELD_Y0 6\n#define FIELD_Y1 47", "horse pasture bounds")
    s = once(s, "static const int centers[HORSE_BAND_COUNT][2] = {{75, 12}, {124, 10}, {168, 15}};",
                "static const int centers[HORSE_BAND_COUNT][2] = {{75, 15}, {124, 25}, {168, 36}};", "relocated horse herds")
    s = once(s, "a->y = (float)(5 + (i * 11) % 28) * 16.0f;",
                "a->y = (float)(9 + (i * 11) % 28) * 16.0f;", "relocated fauna")
    s = once(s,
        '            h->breed = HORSE_BREED_MANGALARGA_MARCHADOR;',
        '            h->breed = (uint8_t)(rng_next(&seed) % HORSE_BREED_COUNT);',
        "randomized horse breeds")
    s = once(s,
        '            h->ease_of_taming = (uint8_t)(30 + rng_next(&seed) % 65);',
        '            h->ease_of_taming = (uint8_t)(30 + rng_next(&seed) % 65);\n'
        '            if (h->breed == HORSE_BREED_ARABE) { h->speed += 10; h->stamina += 3; }\n'
        '            else if (h->breed == HORSE_BREED_QUARTO_DE_MILHA) { h->stamina += 12; h->temperament += 5; }\n'
        '            else if (h->breed == HORSE_BREED_CRIOULO) { h->ease_of_taming += 12; h->stamina += 7; }\n'
        '            else if (h->breed == HORSE_BREED_APPALOOSA) { h->speed += 5; h->courage += 10; }',
        "breed attributes")
    if "const char *horse_breed_name(" not in s:
        s = once(s, "WildHorse *horse_owned(Game *g)\n{",
            'const char *horse_breed_name(int breed)\n{\n'
            '    static const char *const names[HORSE_BREED_COUNT] = {\n'
            '        "Mangalarga Marchador", "Árabe", "Quarto de Milha", "Crioulo", "Appaloosa"\n'
            '    };\n'
            '    return breed >= 0 && breed < HORSE_BREED_COUNT ? names[breed] : "Cavalo";\n'
            '}\n\nWildHorse *horse_owned(Game *g)\n{',
            "horse breed names")
    s = s.replace('"Sua primeira montaria: Mangalarga Marchador"', '"Sua nova montaria: %s"')
    s = s.replace('game_toast(g, "Sua nova montaria: %s");', 'game_toast(g, "Sua nova montaria: %s", horse_breed_name(h->breed));')
    return s
edit("src/animals/horse.c", horse_source)

def horse_decl(s):
    return once(s, "void horses_init(struct Game *g);",
        "const char *horse_breed_name(int breed);\nvoid horses_init(struct Game *g);", "horse name API")
edit("include/aethel/horse.h", horse_decl)

# Render distinct horse silhouettes by breed and coat; seat the hero while a horse bucks.
def render_source(s):
    old = '''static int horse_sprite_id(const WildHorse *h, int left, int frame)
{
    static const int base[HORSE_COAT_COUNT] = {
        SPR_HORSE_ALAZAO_R0, SPR_HORSE_CASTANHO_R0,
        SPR_HORSE_TORDILHO_R0, SPR_HORSE_PRETO_R0
    };
    if (!h) return SPR_HORSE_ALAZAO_R0 + (left ? 2 : 0) + (frame & 1);
    int coat = h->coat < HORSE_COAT_COUNT ? h->coat : 0;
    return base[coat] + (left ? 2 : 0) + (frame & 1);
}'''
    rows = []
    breeds = ["MANGALARGA", "ARABE", "QUARTO", "CRIOULO", "APPALOOSA"]
    coats = ["ALAZAO", "CASTANHO", "TORDILHO", "PRETO"]
    for breed in breeds:
        rows.append("        {" + ", ".join("SPR_HORSE_"+breed+"_"+coat+"_R0" for coat in coats) + "}")
    new = '''static int horse_sprite_id(const WildHorse *h, int left, int frame)
{
    static const int base[HORSE_BREED_COUNT][HORSE_COAT_COUNT] = {
''' + ",\n".join(rows) + '''
    };
    int breed = h && h->breed < HORSE_BREED_COUNT ? h->breed : 0;
    int coat = h && h->coat < HORSE_COAT_COUNT ? h->coat : 0;
    return base[breed][coat] + (left ? 2 : 0) + (frame & 1);
}'''
    s = once(s, old, new, "breed-aware sprite selection")
    # Draw a rider during the active lasso struggle; don't draw a second hero on foot.
    anchor = '''    foe_sprite(spr, sx_of(s, h->x - r->w / 2), sy_of(s, h->y - r->h + 1),
               h->state == HORSE_FLEEING && (s->g->frame / 4) % 2 ? 0xffe6d8 : 0xffffff, 128);
    if (h->state == HORSE_LASSOED) {'''
    rider = '''    int buck = h->state == HORSE_LASSOED
        ? (int)(sinf(s->g->tame_clock * 9.0f) * (2.0f + s->g->tame_struggle * 0.035f)) : 0;
    foe_sprite(spr, sx_of(s, h->x - r->w / 2), sy_of(s, h->y - r->h + 1 + buck),
               h->state == HORSE_FLEEING && (s->g->frame / 4) % 2 ? 0xffe6d8 : 0xffffff, 128);
    if (s->g->taming == 1 && s->g->tame_index >= 0 &&
        h == &s->g->horses[s->g->tame_index]) {
        gfx_sprite(TEX_HERO, 0, (h->vx < -0.5f ? DIR_LEFT : DIR_RIGHT) * CHAR_H,
                   CHAR_W, 24, sx_of(s, h->x - 12), sy_of(s, h->y - 40 + buck),
                   S, 0xffffff, 128);
    }
    if (h->state == HORSE_LASSOED) {'''
    s = once(s, anchor, rider, "taming rider overlay")
    hero_anchor = '''    const Game *g = s->g;
    int flicker = g->invul > 0 && (g->invul / 4) % 2;'''
    hero_new = '''    const Game *g = s->g;
    if (g->taming == 1) return;
    int flicker = g->invul > 0 && (g->invul / 4) % 2;'''
    s = once(s, hero_anchor, hero_new, "hide foot hero during mount struggle")
    return s
edit("src/graphics/render.c", render_source)

# Let the HUD show the dynamically selected breed name during the minigame.
def hud_breed(s):
    s = s.replace('g->taming == 1 ? "Doma: observe a puxada do cavalo" : "Cavalo conquistado"',
                  'g->taming == 1 && h ? "Doma: observe o cavalo" : "Cavalo conquistado"')
    s = s.replace('"Segure a corda, equilibre e acalme o animal"',
                  'h ? horse_breed_name(h->breed) : "Equilibre e acalme o cavalo"')
    return s
edit("src/interface/hud.c", hud_breed)


# Update logic tests for the sixth pause row and multiple horse breeds.
test_path = root / "tests/test_logic.c"
tests = test_path.read_text(encoding="utf-8")
tests = tests.replace(
    "press(BTN_DOWN); press(BTN_DOWN); press(BTN_DOWN); press(BTN_DOWN); press(BTN_CROSS);",
    "press(BTN_DOWN); press(BTN_DOWN); press(BTN_DOWN); press(BTN_DOWN); press(BTN_DOWN); press(BTN_CROSS);"
)
tests = tests.replace(
    "CHECK(g.horses[0].breed == HORSE_BREED_MANGALARGA_MARCHADOR);",
    "CHECK(g.horses[0].breed < HORSE_BREED_COUNT);"
)
tests = tests.replace(
    "        CHECK(bfs(&WORLD, WORLD.spawn_tx, WORLD.spawn_ty, WORLD.foes[i].tx, WORLD.foes[i].ty, path) >= 0);",
    "        int reachable = bfs(&WORLD, WORLD.spawn_tx, WORLD.spawn_ty, WORLD.foes[i].tx, WORLD.foes[i].ty, path);\\n"
    "        if (reachable < 0) fprintf(stderr, \\"UNREACHABLE FOE type=%d tile=%d,%d char=%c\\\\n\\", WORLD.foes[i].type, WORLD.foes[i].tx, WORLD.foes[i].ty, map_char(&WORLD, WORLD.foes[i].tx, WORLD.foes[i].ty));\\n"
    "        CHECK(reachable >= 0);"
)
test_path.write_text(tests, encoding="utf-8", newline="\n")
old_bfs = "        CHECK(bfs(&WORLD, WORLD.spawn_tx, WORLD.spawn_ty, WORLD.foes[i].tx, WORLD.foes[i].ty, path) >= 0);"
new_bfs = """        int reachable = bfs(&WORLD, WORLD.spawn_tx, WORLD.spawn_ty, WORLD.foes[i].tx, WORLD.foes[i].ty, path);
        if (reachable < 0) fprintf(stderr, "UNREACHABLE FOE type=%d tile=%d,%d char=%c\\n", WORLD.foes[i].type, WORLD.foes[i].tx, WORLD.foes[i].ty, map_char(&WORLD, WORLD.foes[i].tx, WORLD.foes[i].ty));
        CHECK(reachable >= 0);"""
tests = tests.replace(old_bfs, new_bfs)
test_path.write_text(tests, encoding="utf-8", newline="\\n")

# Ensure the regenerated map's new region has correct bounds and the world build is visibly v0.8.
readme = root / "README-WINDOWS.txt"
if readme.exists():
    t = readme.read_text(encoding="utf-8")
    t = t.replace("v0.7", "v0.8")
    readme.write_text(t, encoding="utf-8", newline="\n")

print("AETHEL v0.8 patch applied: clean Skyrim HUD, menu-only full map, compass waypoint, sprint stamina, expanded fields and five horse breeds.")
