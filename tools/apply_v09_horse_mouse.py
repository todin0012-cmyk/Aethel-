#!/usr/bin/env python3
"""AETHEL v0.9: visible fullscreen cursor, world mouse interaction, horse call,
automatic saddle, first-ride minigame and upgraded original pixel-art animals."""
from pathlib import Path
import re
import sys

root = Path(sys.argv[1]).resolve()

def edit(rel, transform):
    path = root / rel
    if not path.is_file():
        raise SystemExit(f"Arquivo ausente: {rel}")
    source = path.read_text(encoding="utf-8")
    updated = transform(source)
    if updated != source:
        path.write_text(updated, encoding="utf-8", newline="\n")
    return updated

def once(source, old, new, label):
    if new in source:
        return source
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"Patch {label}: esperado 1 trecho, encontrado {count}")
    return source.replace(old, new, 1)

def replace_function(source, signature, next_signature, replacement, label):
    start = source.find(signature)
    if start < 0:
        if replacement.strip() in source:
            return source
        raise SystemExit(f"Patch {label}: função inicial não encontrada")
    end = source.find(next_signature, start + len(signature))
    if end < 0:
        raise SystemExit(f"Patch {label}: próxima função não encontrada")
    return source[:start] + replacement + "\n\n" + source[end:]

# 1) State and public API for the post-taming ride trial and horse call button.
def game_header(s):
    s = once(s,
        "    float tame_progress, tame_struggle, tame_clock;\n    int tame_pull;",
        "    float tame_progress, tame_struggle, tame_clock;\n    int tame_pull;\n"
        "    float ride_progress, ride_struggle, ride_clock;\n"
        "    int ride_pull;",
        "ride minigame state")
    return s
edit("include/aethel/game.h", game_header)

def input_header(s):
    return once(s,
        "    int key_backspace_pressed;\n} PadState;",
        "    int key_backspace_pressed;\n    int key_horse_call_pressed;\n} PadState;",
        "horse call input")
edit("include/aethel/input.h", input_header)

def horse_header(s):
    return once(s,
        "void horse_saddle(struct Game *g);\nint horse_feed(struct Game *g);",
        "void horse_saddle(struct Game *g);\n"
        "void horse_riding_update(struct Game *g, unsigned held, unsigned pressed, float dt);\n"
        "void horse_call(struct Game *g);\n"
        "int horse_feed(struct Game *g);",
        "horse ride/call API")
edit("include/aethel/horse.h", horse_header)

# 2) Make mouse coordinates match the actual 768x432 SDL logical canvas,
# use SDL's renderer conversion (also handles letterboxing/high-DPI), and
# never hide or capture the pointer when entering fullscreen.
def gfx_header(s):
    return once(s,
        "int gfx_is_fullscreen(void);\nint gfx_screen_w(void);",
        "int gfx_is_fullscreen(void);\nint gfx_window_to_logical(int window_x, int window_y, int *logical_x, int *logical_y);\nint gfx_screen_w(void);",
        "window-to-logical API")
edit("include/aethel/gfx.h", gfx_header)

def gfx_source(s):
    s = once(s,
        "int gfx_is_fullscreen(void) { return fullscreen; }\nSDL_Window *gfx_window_handle(void) { return window; }",
        "int gfx_is_fullscreen(void) { return fullscreen; }\n"
        "int gfx_window_to_logical(int window_x, int window_y, int *logical_x, int *logical_y)\n"
        "{\n"
        "    if (!renderer || !logical_x || !logical_y) return 0;\n"
        "    float x = 0.0f, y = 0.0f;\n"
        "    SDL_RenderWindowToLogical(renderer, window_x, window_y, &x, &y);\n"
        "    *logical_x = (int)x;\n"
        "    *logical_y = (int)y;\n"
        "    return 1;\n"
        "}\n"
        "SDL_Window *gfx_window_handle(void) { return window; }",
        "SDL logical mouse conversion")
    s = once(s,
        "    fullscreen = next;\n    SDL_ShowCursor(fullscreen ? SDL_DISABLE : SDL_ENABLE);\n    return fullscreen;",
        "    fullscreen = next;\n"
        "    /* AETHEL is always mouse-driven on PC: keep the cursor visible in both modes. */\n"
        "    SDL_ShowCursor(SDL_ENABLE);\n"
        "    SDL_SetRelativeMouseMode(SDL_FALSE);\n"
        "    SDL_CaptureMouse(SDL_FALSE);\n"
        "    return fullscreen;",
        "fullscreen cursor visibility")
    return s
edit("src/graphics/gfx_sdl.c", gfx_source)

def input_source(s):
    s = once(s, "#define LOGICAL_W 640\n#define LOGICAL_H 448",
                "#define LOGICAL_W 768\n#define LOGICAL_H 432", "actual SDL canvas dimensions")
    s = once(s, "static int key_backspace_event;",
                "static int key_backspace_event;\nstatic int key_horse_call_event;",
                "horse call event state")
    s = once(s,
        "    SDL_ShowCursor(SDL_ENABLE);\n    open_controllers();",
        "    SDL_ShowCursor(SDL_ENABLE);\n"
        "    SDL_SetRelativeMouseMode(SDL_FALSE);\n"
        "    SDL_CaptureMouse(SDL_FALSE);\n"
        "    open_controllers();",
        "input cursor initialization")
    s = once(s,
        "    key_backspace_event = 0;",
        "    key_backspace_event = 0;\n    key_horse_call_event = 0;",
        "reset horse call event")
    s = once(s,
        "        if (ev.type == SDL_KEYDOWN && ev.key.keysym.scancode == SDL_SCANCODE_BACKSPACE)\n            key_backspace_event = 1;",
        "        if (ev.type == SDL_KEYDOWN && ev.key.repeat == 0 && ev.key.keysym.scancode == SDL_SCANCODE_F)\n"
        "            key_horse_call_event = 1;\n"
        "        if (ev.type == SDL_WINDOWEVENT &&\n"
        "            (ev.window.event == SDL_WINDOWEVENT_FOCUS_GAINED || ev.window.event == SDL_WINDOWEVENT_ENTER)) {\n"
        "            SDL_ShowCursor(SDL_ENABLE);\n"
        "            SDL_SetRelativeMouseMode(SDL_FALSE);\n"
        "        }\n"
        "        if (ev.type == SDL_KEYDOWN && ev.key.keysym.scancode == SDL_SCANCODE_BACKSPACE)\n"
        "            key_backspace_event = 1;",
        "horse call and focus cursor event")
    s = once(s,
        "    if (!initialized) input_init();\n    const Uint8 *keys = SDL_GetKeyboardState(NULL);",
        "    if (!initialized) input_init();\n"
        "    SDL_ShowCursor(SDL_ENABLE);\n"
        "    const Uint8 *keys = SDL_GetKeyboardState(NULL);",
        "always show mouse cursor")
    s = once(s,
        "    if (key_down(keys, SDL_SCANCODE_E)) p->held |= BTN_CROSS;",
        "    if (key_down(keys, SDL_SCANCODE_E)) p->held |= BTN_CROSS;\n"
        "    if (key_down(keys, SDL_SCANCODE_C)) p->held |= BTN_CIRCLE;",
        "C mount/dismount key")
    s = once(s,
        "    p->key_backspace_pressed = key_backspace_event;",
        "    p->key_backspace_pressed = key_backspace_event;\n"
        "    p->key_horse_call_pressed = key_horse_call_event;",
        "publish horse call key")
    old_mouse = '''static void mouse_to_logical(PadState *p)
{
    int wx = 0, wy = 0, ww = 0, wh = 0;
    SDL_Window *window = gfx_window_handle();
    if (!window) return;

    SDL_GetMouseState(&wx, &wy);
    SDL_GetWindowSize(window, &ww, &wh);
    if (ww <= 0 || wh <= 0) return;

    /* Reproduz o viewport letterbox de SDL_RenderSetLogicalSize. */
    float sx = (float)ww / (float)LOGICAL_W;
    float sy = (float)wh / (float)LOGICAL_H;
    float scale = sx < sy ? sx : sy;
    float ox = ((float)ww - LOGICAL_W * scale) * 0.5f;
    float oy = ((float)wh - LOGICAL_H * scale) * 0.5f;
    float lx = ((float)wx - ox) / scale;
    float ly = ((float)wy - oy) / scale;

    p->mouse_x = (int)lx;
    p->mouse_y = (int)ly;
    p->mouse_valid = lx >= 0.0f && ly >= 0.0f && lx < LOGICAL_W && ly < LOGICAL_H;
    p->mouse_moved = mouse_motion;
    p->mouse_clicked = mouse_left_click;
}'''
    new_mouse = '''static void mouse_to_logical(PadState *p)
{
    int wx = 0, wy = 0, lx = 0, ly = 0;
    SDL_GetMouseState(&wx, &wy);
    if (!gfx_window_to_logical(wx, wy, &lx, &ly)) return;
    p->mouse_x = lx;
    p->mouse_y = ly;
    p->mouse_valid = lx >= 0 && ly >= 0 && lx < LOGICAL_W && ly < LOGICAL_H;
    p->mouse_moved = mouse_motion;
    p->mouse_clicked = mouse_left_click;
}'''
    s = once(s, old_mouse, new_mouse, "mouse-to-logical conversion")
    return s
edit("src/input/input_sdl.c", input_source)

# 3) Ten distinctly colored horse coats instead of four nearly identical options.
def horse_header_coats(s):
    return once(s,
        "    HORSE_COAT_TORDILHO,\n    HORSE_COAT_PRETO,\n    HORSE_COAT_COUNT",
        "    HORSE_COAT_TORDILHO,\n    HORSE_COAT_PRETO,\n"
        "    HORSE_COAT_PALOMINO,\n    HORSE_COAT_BAIO,\n"
        "    HORSE_COAT_ROSILHO,\n    HORSE_COAT_APPALOOSA,\n"
        "    HORSE_COAT_PAMPA,\n    HORSE_COAT_LOBUNO,\n"
        "    HORSE_COAT_COUNT",
        "extended horse coat enum")
edit("include/aethel/horse.h", horse_header_coats)

# 4) Horse logic: auto-equip the saddle as soon as doma succeeds, then start a
# short first-ride balance trial. Failure only ends the trial; it never un-tames
# or deletes the saddled horse. The horse can always be called back with F.
def horse_source(s):
    ride_func = r'''
void horse_riding_update(Game *g, unsigned held, unsigned pressed, float dt)
{
    if (!g || g->taming != 3) return;
    WildHorse *h = horse_owned(g);
    if (!h || !h->saddled) {
        g->taming = 0;
        g->mounted = 0;
        return;
    }

    g->ride_clock += dt;
    g->ride_pull = (((int)(g->ride_clock / 1.08f) & 1) == 0) ? 1 : -1;

    unsigned counter = g->ride_pull > 0 ? BTN_LEFT : BTN_RIGHT;
    int balanced = (held & counter) != 0;
    if (balanced) {
        g->ride_progress += dt * (7.0f + h->ease_of_taming * 0.025f);
        g->ride_struggle -= dt * 6.5f;
    } else {
        g->ride_struggle += dt * (5.8f + h->temperament * 0.045f);
        g->ride_progress -= dt * 0.9f;
    }

    float phase_time = g->ride_clock + h->id * 0.031f;
    float pulse = fmodf(phase_time, 1.95f);
    if (pressed & BTN_CROSS) {
        if (pulse < 0.46f) {
            g->ride_progress += 13.0f;
            g->ride_struggle -= 12.0f;
            if (h->bond < 96) h->bond += 4;
        } else {
            g->ride_struggle += 8.0f;
        }
    }

    if (g->ride_progress < 0.0f) g->ride_progress = 0.0f;
    if (g->ride_struggle < 0.0f) g->ride_struggle = 0.0f;
    if (pressed & (BTN_CIRCLE | BTN_START)) {
        g->taming = 0;
        g->ride_progress = g->ride_struggle = 0.0f;
        g->mounted = 1;
        h->state = HORSE_OWNED;
        game_toast(g, "Treino encerrado. O cavalo continua domado e selado.");
        return;
    }
    if (g->ride_struggle >= 100.0f) {
        g->taming = 0;
        g->ride_progress = g->ride_struggle = 0.0f;
        g->mounted = 0;
        h->state = HORSE_FOLLOWING;
        h->bond = h->bond < 40 ? 40 : h->bond;
        game_toast(g, "Você caiu, mas o cavalo continua seu e já está selado. Chame com F.");
        return;
    }
    if (g->ride_progress >= 100.0f) {
        g->taming = 0;
        g->ride_progress = g->ride_struggle = 0.0f;
        g->mounted = 1;
        h->state = HORSE_OWNED;
        h->bond = h->bond > 84 ? 100 : h->bond + 16;
        game_toast(g, "Primeira montaria concluída! O cavalo está treinado e selado.");
    }
}

void horse_call(Game *g)
{
    if (!g) return;
    WildHorse *h = horse_owned(g);
    if (!h || !h->saddled) {
        game_toast(g, "Você ainda não tem um cavalo domado e selado.");
        return;
    }
    Player *p = &g->slot[0].body;
    if (g->mounted) {
        g->mounted = 0;
        h->x = p->x;
        h->y = p->y + 3.0f;
        h->state = HORSE_FOLLOWING;
        game_toast(g, "Você desmontou. Pressione C para montar novamente.");
        return;
    }

    static const float offsets[12][2] = {
        {-36,-8},{36,-8},{-30,18},{30,18},{0,-42},{0,42},
        {-54,0},{54,0},{-42,-32},{42,-32},{-42,32},{42,32}
    };
    for (int i = 0; i < 12; ++i) {
        float x = p->x + offsets[i][0], y = p->y + offsets[i][1];
        if (!map_box_blocked(&WORLD, x - 7.0f, y - 6.0f, x + 7.0f, y + 3.0f)) {
            h->x = x;
            h->y = y;
            h->target_x = x;
            h->target_y = y;
            h->vx = h->vy = 0.0f;
            h->state = HORSE_FOLLOWING;
            h->state_timer = 0.0f;
            h->think_timer = 0.0f;
            game_toast(g, "Seu cavalo veio até você! Pressione C para montar.");
            return;
        }
    }
    game_toast(g, "Não há espaço livre para chamar o cavalo aqui.");
}
'''
    old_tame_clock = """    g->tame_clock += dt;
    if (g->tame_clock >= 1.18f) {
        g->tame_clock -= 1.18f;
        g->tame_pull = -g->tame_pull;
    }"""
    new_tame_clock = """    g->tame_clock += dt;
    g->tame_pull = (((int)(g->tame_clock / 1.18f) & 1) == 0) ? 1 : -1;"""
    s = once(s, old_tame_clock, new_tame_clock, "stable taming cue timing")
    if "void horse_riding_update(" not in s:
        anchor = "\nint horse_feed(Game *g)\n{"
        s = once(s, anchor, "\n" + ride_func + anchor, "ride trial and summon functions")
    old_success = '''    if (g->tame_progress >= 100.0f) {
        g->tame_progress = 100.0f;
        g->taming = 2;
        h->state = HORSE_TAMED;
        h->domesticated = 1;
        h->bond = h->bond < 25 ? 25 : h->bond;
        reset_motion(h);
        game_toast(g, "Você conquistou a confiança dele! Aproxime-se e pressione J para selar");
        quest_event(g, EV_TAME, 0);
    }'''
    new_success = '''    if (g->tame_progress >= 100.0f) {
        g->tame_progress = 100.0f;
        g->taming = 2;
        h->state = HORSE_TAMED;
        h->domesticated = 1;
        h->bond = h->bond < 25 ? 25 : h->bond;
        reset_motion(h);
        quest_event(g, EV_TAME, 0);

        /* A sela é colocada imediatamente: o animal nunca fica num estado invisível. */
        horse_saddle(g);
        g->mounted = 1;
        g->taming = 3;
        g->ride_progress = 0.0f;
        g->ride_struggle = 22.0f + h->temperament * 0.10f;
        g->ride_clock = 0.0f;
        g->ride_pull = 1;
        game_toast(g, "Sela colocada! Primeira montaria: equilibre e acalme o cavalo.");
    }'''
    s = once(s, old_success, new_success, "auto saddle after taming")
    # Ensure horse_saddle keeps the owned animal visible and its real coat name.
    s = s.replace('game_toast(g, "Sua primeira montaria: Mangalarga Marchador");',
                  'game_toast(g, "Sela equipada: %s", horse_breed_name(h->breed));')
    return s
edit("src/animals/horse.c", horse_source)

# 5) Game input: call horse, run the second trial, and support direct world clicks
# on NPCs, quest spots, wild horses, owned horse and enemies.
def game_source(s):
    s = once(s,
        '''    if (g->taming == 1) {
        horse_taming_update(g, p->held, p->pressed, dt);
        horses_update(g, dt);
        follow(g);
        return;
    }''',
        '''    if (g->taming == 1) {
        horse_taming_update(g, p->held, p->pressed, dt);
        horses_update(g, dt);
        follow(g);
        return;
    }
    if (g->taming == 3) {
        horse_riding_update(g, p->held, p->pressed, dt);
        horses_update(g, dt);
        follow(g);
        return;
    }
    if (p->key_horse_call_pressed) {
        horse_call(g);
        horses_update(g, dt);
        follow(g);
        return;
    }''',
        "ride trial and horse call input")
    # Automatic saddle means there is no longer a manual saddle interaction state.
    s = s.replace('''        } else if (g->taming == 2) {
            game_toast(g, "Aproxime-se do cavalo e pressione J para colocar a sela");
        } else {''',
                  '''        } else {''')
    old_tame_cross = '''        if (g->taming == 2 && g->tame_index >= 0 && g->tame_index < g->horse_count) {
            WildHorse *h = &g->horses[g->tame_index];
            float dx = h->x - s->body.x, dy = h->y - s->body.y;
            if (dx * dx + dy * dy <= 43.0f * 43.0f) {
                horse_saddle(g);
                horses_update(g, dt);
                follow(g);
                return;
            }
            game_toast(g, "Chegue perto do cavalo para colocar a sela");
            return;
        }
'''
    s = s.replace(old_tame_cross, "")
    return s
edit("src/engine/game.c", game_source)

# Mouse-to-world conversion follows the same GFX_SCALE and camera math as render.c.
def mouse_world_code():
    return r'''
static int mouse_world_click(Game *g, const PadState *p)
{
    if (!g || !p || !p->mouse_valid || g->taming) return 0;
    Slot *slot = &g->slot[0];
    Player *hero = &slot->body;
    float wx = slot->cam.x + (float)p->mouse_x / (float)GFX_SCALE;
    float wy = slot->cam.y + (float)p->mouse_y / (float)GFX_SCALE;

    /* NPC: clicar no corpo abre a conversa, sem exigir que o herói esteja virado para ele. */
    for (int n = 0; n < NPC_COUNT; ++n) {
        float nx, ny;
        npc_feet(n, &nx, &ny);
        float dx = nx - hero->x, dy = ny - hero->y;
        if (dx * dx + dy * dy > 86.0f * 86.0f) continue;
        if (fabsf(wx - nx) <= 22.0f && fabsf(wy - (ny - 17.0f)) <= 26.0f) {
            if (fabsf(dx) > fabsf(dy)) hero->dir = dx < 0 ? DIR_LEFT : DIR_RIGHT;
            else hero->dir = dy < 0 ? DIR_UP : DIR_DOWN;
            dialogue_talk(g, n);
            return 1;
        }
    }

    /* Itens de missão e pontos do cenário são clicáveis diretamente. */
    for (int i = 0; i < SPOT_DEF_COUNT; ++i) {
        const Spot *spot = &SPOTS[i];
        if (!game_spot_visible(g, spot->id)) continue;
        float x0 = spot->tx * TILE_SIZE, y0 = spot->ty * TILE_SIZE;
        float x1 = (spot->tx + spot->w) * TILE_SIZE;
        float y1 = (spot->ty + spot->h) * TILE_SIZE;
        float cx = (x0 + x1) * 0.5f, cy = (y0 + y1) * 0.5f;
        float dx = cx - hero->x, dy = cy - hero->y;
        if (dx * dx + dy * dy > 86.0f * 86.0f) continue;
        if (wx >= x0 - 4.0f && wx <= x1 + 4.0f && wy >= y0 - 12.0f && wy <= y1 + 8.0f) {
            dialogue_spot(g, spot->id);
            return 1;
        }
    }

    /* Clicar na montaria já conquistada monta ou desmonta. */
    WildHorse *owned = horse_owned(g);
    if (owned && fabsf(wx - owned->x) <= 34.0f && fabsf(wy - (owned->y - 19.0f)) <= 28.0f) {
        if (g->mounted) {
            g->mounted = 0;
            owned->x = hero->x;
            owned->y = hero->y + 3.0f;
            owned->state = HORSE_FOLLOWING;
            game_toast(g, "Você desmontou");
        } else if (owned->saddled &&
                   (owned->x - hero->x) * (owned->x - hero->x) +
                   (owned->y - hero->y) * (owned->y - hero->y) <= 72.0f * 72.0f) {
            g->mounted = 1;
            owned->state = HORSE_OWNED;
            game_toast(g, "Montado! Vínculo %d/100", owned->bond);
        } else {
            game_toast(g, "Aproxime-se do cavalo para montar");
        }
        return 1;
    }

    /* Clicar num cavalo selvagem lança o laço quando o jogador já o possui. */
    if (g->has_lasso && g->map == MAP_FIELDS) {
        for (int i = 0; i < g->horse_count; ++i) {
            WildHorse *h = &g->horses[i];
            float dx = h->x - hero->x, dy = h->y - hero->y;
            if (h->owned || h->state == HORSE_FLEEING || h->state == HORSE_LASSOED ||
                h->state == HORSE_TAMED || dx * dx + dy * dy > 98.0f * 98.0f)
                continue;
            if (fabsf(wx - h->x) <= 30.0f && fabsf(wy - (h->y - 18.0f)) <= 24.0f) {
                if (fabsf(dx) > fabsf(dy)) hero->dir = dx < 0 ? DIR_LEFT : DIR_RIGHT;
                else hero->dir = dy < 0 ? DIR_UP : DIR_DOWN;
                horse_begin_lasso(g, i);
                return 1;
            }
        }
    }

    /* Inimigos também aceitam clique para orientar e executar o ataque. */
    for (int i = 0; i < MAX_FOES; ++i) {
        const Foe *foe = &g->foes[i];
        if (!foe->alive) continue;
        float dx = foe->x - hero->x, dy = foe->y - hero->y;
        if (dx * dx + dy * dy > 76.0f * 76.0f) continue;
        if (fabsf(wx - foe->x) <= 20.0f && fabsf(wy - (foe->y - 13.0f)) <= 24.0f) {
            if (fabsf(dx) > fabsf(dy)) hero->dir = dx < 0 ? DIR_LEFT : DIR_RIGHT;
            else hero->dir = dy < 0 ? DIR_UP : DIR_DOWN;
            combat_attack(g);
            return 1;
        }
    }
    return 0;
}
'''
def game_mouse(s):
    anchor = "static void mouse_menu_input(Game *g, const PadState *p, unsigned *pressed,"
    if "static int mouse_world_click(Game *g" not in s:
        i=s.find(anchor)
        if i<0: raise SystemExit("Não encontrei mouse_menu_input")
        s=s[:i]+mouse_world_code()+"\n"+s[i:]
    old = '''    switch (g->mode) {
    case GAME_TITLE: {'''
    new = '''    switch (g->mode) {
    case GAME_WORLD:
        if (p->mouse_clicked) {
            if (g->taming == 1 || g->taming == 3) {
                /* Clique esquerdo é a ação de tempo certo nos dois minigames. */
                *pressed |= BTN_CROSS;
            } else {
                mouse_world_click(g, p);
                *pressed &= (unsigned)~BTN_CROSS;
            }
            selected = 1;
        }
        break;
    case GAME_TITLE: {'''
    s = once(s, old, new, "world mouse click actions")
    return s
edit("src/engine/game.c", game_mouse)

# 6) The HUD explains both minigames and how to summon/mount the owned horse.
def hud_source(s):
    replacement = r'''
static void hud_taming(const Game *g)
{
    int w = 348, x = (gfx_screen_w() - w) / 2;
    int y = gfx_screen_h() - (g->taming == 3 ? 142 : 126);
    const WildHorse *h = horse_owned_const(g);
    ui_panel(x, y, w, g->taming == 3 ? 112 : 96);

    if (g->taming == 1) {
        text_plain(x + 16, y + 9, 1, 0x9a3a18,
                   h ? "Doma: segure a corda e acalme" : "Doma do cavalo");
        text_plain(x + 16, y + 28, 1, UI_INK,
                   g->tame_pull > 0 ? "Segure U + A para equilibrar" : "Segure U + D para equilibrar");
        text_plain(x + 16, y + 45, 1, UI_MUTED, "E / clique no pulso claro para acalmar");
        text_plain(x + 16, y + 63, 1, UI_INK, "Confiança");
        bar(x + 108, y + 66, 220, (int)g->tame_progress, 100, 0x4c9b46);
        text_plain(x + 16, y + 78, 1, UI_INK, "Resistência");
        bar(x + 108, y + 81, 220, (int)g->tame_struggle, 100, 0xc94c45);
        return;
    }

    text_plain(x + 16, y + 9, 1, 0x9a3a18, "Primeira montaria: mantenha o equilíbrio");
    text_plain(x + 16, y + 29, 1, UI_INK,
               g->ride_pull > 0 ? "Segure A para contrabalançar" : "Segure D para contrabalançar");
    text_plain(x + 16, y + 46, 1, UI_MUTED, "E / clique no pulso claro para ganhar confiança");
    text_plain(x + 16, y + 64, 1, UI_INK, "Equilíbrio");
    bar(x + 108, y + 67, 220, (int)g->ride_progress, 100, 0x4c9b46);
    text_plain(x + 16, y + 79, 1, UI_INK, "Instabilidade");
    bar(x + 108, y + 82, 220, (int)g->ride_struggle, 100, 0xc94c45);
}
'''
    s=replace_function(s,"static void hud_taming(const Game *g)","static void hud_prompt(const Game *g)",replacement,"taming and riding HUD")
    s=s.replace('"O  Laçar Mangalarga"', '"O / Clique: laçar cavalo"')
    s=s.replace('"Observe o cavalo e aproxime-se com calma"', '"Aproxime-se com calma e clique no cavalo"')
    # Add mount/summon help when no NPC or quest item is being targeted.
    old='''    else if (g->map == MAP_FIELDS && g->has_lasso)
        snprintf(line, sizeof line, "Aproxime-se com calma e clique no cavalo");
    else
        return;'''
    new='''    else if (g->map == MAP_FIELDS && g->has_lasso)
        snprintf(line, sizeof line, "Aproxime-se com calma e clique no cavalo");
    else if (g->slot[0].ch.horse)
        snprintf(line, sizeof line, "C / Clique no cavalo: montar   F: chamar montaria");
    else
        return;'''
    s=once(s,old,new,"horse call HUD prompt")
    return s
edit("src/interface/hud.c", hud_source)

# 7) Original pixel art: side-on horse with real equine proportions, readable
# head/muzzle/ears, four articulated legs, tail, mane and optional saddle.
def horse_art_source(s):
    old_dict = '''HORSE_COATS = {
    "alazao": ("a75a32", "704027", "d48a59", "4a2a1d", "c47a49"),
    "castanho": ("70452f", "3f2b22", "a97850", "211b19", "9b613f"),
    "tordilho": ("aeb3b5", "747c83", "e0e3df", "42474d", "c8ccca"),
    "preto": ("454447", "24262a", "77757a", "171719", "5f5d62"),
}'''
    new_dict = '''HORSE_COATS = {
    "alazao": ("a9562b", "71351f", "e09052", "3f231d", "c77a40"),
    "castanho": ("6f3e26", "40231a", "a96842", "1a1716", "8c4b2d"),
    "tordilho": ("b9c0c2", "777f86", "ebefed", "454b52", "a9b2b6"),
    "preto": ("353338", "1d1d23", "68656c", "141418", "49474e"),
    "palomino": ("ddb45d", "9b743b", "f4d78c", "f0dfb1", "c99b4a"),
    "baio": ("b8894b", "59402a", "dcb579", "2a2019", "9f703c"),
    "rosilho": ("a65d42", "684332", "d6ac94", "433027", "c38a6b"),
    "appaloosa": ("b8a184", "655446", "e0d1b5", "33271f", "8c765e"),
    "pampa": ("a46b43", "513424", "f0e5d1", "291d18", "c38a60"),
    "lobuno": ("777d7d", "444a4d", "aab0a8", "25292b", "5f6666"),
}'''
    s=once(s,old_dict,new_dict,"expanded natural horse coat palette")
    horse_fn = r'''def horse_breed_coat(f, coat, breed):
    im, d = new(64, 48)
    body, shade, light, mane, mid = [c(v) for v in HORSE_COATS[coat]]

    # Silhouette: hindquarters, long barrel, sloping shoulder and arched neck.
    if breed == "quarto":
        d.ellipse((5, 13, 29, 35), fill=shade)
        d.ellipse((7, 12, 29, 33), fill=body)
        d.ellipse((20, 15, 46, 33), fill=body)
    elif breed == "crioulo":
        d.ellipse((6, 13, 30, 35), fill=shade)
        d.ellipse((8, 12, 30, 33), fill=body)
        d.ellipse((20, 15, 46, 34), fill=body)
    elif breed == "arabe":
        d.ellipse((8, 14, 27, 33), fill=shade)
        d.ellipse((10, 13, 27, 31), fill=body)
        d.ellipse((21, 16, 45, 31), fill=body)
    else:
        d.ellipse((6, 13, 29, 35), fill=shade)
        d.ellipse((8, 12, 29, 33), fill=body)
        d.ellipse((20, 15, 46, 33), fill=body)

    # Tail with a visible dock and flowing end.
    d.line((10, 22, 7, 29, 4, 36, 2, 40), fill=mane, width=4)
    d.line((8, 27, 5, 34, 3, 39), fill=mid, width=2)
    d.polygon([(2, 38), (0, 43), (4, 41), (6, 37)], fill=mane)

    # Four legs are separated and articulated; the two animation frames alternate stride.
    stride = 2 if f else -1
    legs = (
        (13, 29, 12 + stride, 39, 11 + stride, 44),
        (21, 30, 23 - stride, 39, 24 - stride, 44),
        (37, 29, 38 - stride, 39, 38 - stride, 44),
        (44, 27, 46 + stride, 38, 47 + stride, 43),
    )
    for x0, y0, x1, y1, x2, y2 in legs:
        d.line((x0, y0, x1, y1), fill=shade, width=4)
        d.line((x1, y1 - 1, x2, y2), fill=body, width=3)
        d.rectangle((x2 - 2, y2 - 1, x2 + 2, y2 + 2), fill=mane)
        d.line((x2 - 1, y2, x2 + 2, y2), fill=light, width=1)

    # Chest and long rising neck, with the head clearly distinct from the barrel.
    if breed == "arabe":
        neck = [(35, 25), (37, 15), (42, 7), (48, 5), (52, 10), (49, 20), (44, 29)]
        head = [(46, 7), (53, 7), (57, 12), (62, 16), (59, 20), (53, 18), (48, 15)]
    elif breed == "quarto":
        neck = [(35, 24), (38, 15), (43, 8), (49, 7), (53, 12), (51, 23), (45, 31)]
        head = [(47, 9), (54, 9), (58, 14), (62, 18), (58, 22), (52, 19), (48, 16)]
    elif breed == "crioulo":
        neck = [(34, 25), (37, 16), (42, 10), (48, 9), (52, 14), (50, 24), (44, 31)]
        head = [(46, 10), (53, 9), (58, 14), (62, 18), (58, 22), (52, 20), (48, 17)]
    else:
        neck = [(35, 25), (38, 15), (43, 7), (49, 6), (53, 11), (51, 23), (45, 31)]
        head = [(47, 8), (54, 8), (58, 13), (63, 17), (60, 21), (53, 19), (49, 16)]
    d.polygon(neck, fill=shade)
    d.polygon([(x + 1, y + 1) for x, y in neck], fill=body)
    d.polygon(head, fill=shade)
    d.polygon([(x, y + 1) for x, y in head], fill=body)

    # Muzzle, jaw, nostril, eye and two upright ears.
    d.polygon([(56, 16), (63, 16), (63, 20), (59, 22), (55, 20)], fill=mid)
    d.line((55, 19, 61, 20), fill=shade, width=1)
    d.point((60, 17), fill=c("24171a"))
    d.point((53, 12), fill=c("16151a"))
    d.point((54, 11), fill=light)
    d.polygon([(48, 8), (47, 1), (51, 6)], fill=shade)
    d.polygon([(52, 9), (55, 3), (56, 11)], fill=mane if breed == "arabe" else body)
    d.line((48, 4, 49, 8), fill=light, width=1)

    # Mane follows the crest from the poll to the withers; forelock is separate.
    d.line((43, 7, 40, 9, 38, 14, 36, 18, 33, 20), fill=mane, width=4)
    d.line((44, 7, 47, 4, 49, 7), fill=mane, width=2)
    d.line((40, 10, 38, 15), fill=mid, width=1)
    d.line((14, 15, 23, 15, 31, 18), fill=light, width=2)
    d.line((13, 30, 29, 32, 39, 29), fill=shade, width=1)

    # Breed-specific body silhouettes and coat markings.
    if breed == "arabe":
        d.line((9, 18, 6, 14, 6, 11), fill=mane, width=2)
        d.line((28, 15, 35, 13), fill=light, width=1)
    elif breed == "quarto":
        d.ellipse((9, 15, 24, 31), outline=light, width=1)
        d.line((18, 18, 29, 18), fill=light, width=2)
    elif breed == "crioulo":
        d.line((13, 14, 23, 13, 30, 17), fill=light, width=2)
        d.line((31, 20, 38, 19), fill=shade, width=2)
    elif breed == "appaloosa" or coat == "appaloosa":
        for px, py in ((13,18),(18,22),(22,17),(25,25),(16,28),(29,22),(34,25)):
            d.ellipse((px, py, px+2, py+2), fill=light)
        d.ellipse((9, 13, 14, 17), fill=light)
    elif coat == "tordilho":
        for px, py in ((13,17),(17,21),(22,17),(26,25),(31,20),(19,28),(35,25),(39,22)):
            d.ellipse((px, py, px+2, py+2), fill=c("eef0ea"))
    elif coat == "rosilho":
        for px, py in ((12,18),(16,22),(20,17),(24,26),(28,20),(33,24),(37,20),(18,29)):
            d.point((px, py), fill=light)
    elif coat == "pampa":
        d.polygon([(13,15),(19,14),(22,19),(18,24),(12,22)], fill=light)
        d.polygon([(26,23),(33,20),(37,24),(33,29),(27,29)], fill=light)
        d.line((51, 9, 54, 12), fill=light, width=2)
    elif coat == "lobuno":
        d.line((10, 16, 27, 18, 38, 16), fill=mane, width=2)
        for px in (13, 21, 39, 45):
            d.line((px, 39, px+1, 42), fill=shade, width=1)
    elif coat == "palomino":
        d.line((39, 8, 43, 6, 47, 8), fill=c("fff0bd"), width=3)
    elif coat == "baio":
        d.line((13, 18, 26, 18, 35, 20), fill=shade, width=1)

    return outline(im, c("251b18"))
'''
    # replace the existing breed sprite function from v0.8; keep helper APIs intact.
    pattern = r"def horse_breed_coat\(f, coat, breed\):.*?return outline\(im, c\(\"251b18\"\)\)\n"
    s, n = re.subn(pattern, horse_fn, s, count=1, flags=re.S)
    if n != 1:
        raise SystemExit("Patch horse pixel art: não encontrei horse_breed_coat da v0.8")
    s = re.sub(r"def atlas\(w=\d+,\s*h=\d+\):", "def atlas(w=1024, h=1024):", s, count=1)
    if "def horse_breed_coat(f, coat, breed):" not in s:
        raise SystemExit("Patch horse pixel art: função final ausente")
    return s
edit("tools/arte_criaturas.py", horse_art_source)

# New animal sprites keep the same palette/outline style but use clearer
# silhouettes and recognizable proportions/animations.
def animal_art_source(s):
    new_wolf = r'''def wolf(f):
    im, d = new(36, 24)
    fur, dark, light = c("777c8b"), c("3f4654"), c("bbc0ca")
    d.ellipse((5, 8, 26, 18), fill=dark)
    d.ellipse((7, 7, 25, 16), fill=fur)
    d.line((10, 8, 22, 8), fill=light, width=2)
    d.polygon([(23, 8), (30, 6), (35, 10), (32, 15), (25, 16)], fill=fur)
    d.polygon([(25, 8), (25, 1, ), (29, 7)], fill=dark)
    d.polygon([(29, 7), (33, 3), (34, 10)], fill=dark)
    d.polygon([(31, 13), (36, 13), (33, 16), (29, 16)], fill=light)
    d.point((30, 10), fill=c("17131a"))
    d.point((35, 13), fill=c("24191c"))
    d.line((7, 10, 2, 6 + f * 2, 0, 9), fill=dark, width=3)
    for x, lift in ((9, f), (15, 1-f), (23, f), (28, 1-f)):
        d.line((x, 15, x + (1 if lift else -1), 20), fill=dark, width=3)
        d.line((x + (1 if lift else -1), 20, x + 1, 22), fill=light, width=1)
    d.line((11, 17, 21, 18), fill=light, width=1)
    return outline(im, c("25232a"))'''
    s=replace_function(s,"def wolf(f):","def humanoid(",new_wolf,"wolf animal sprite")

    new_rabbit = r'''def rabbit(f):
    im, d = new(24, 18)
    fur, shade, cream = c("c9b99f"), c("81735f"), c("eee5d5")
    d.ellipse((3, 7, 18, 15), fill=shade)
    d.ellipse((4, 6, 17, 13), fill=fur)
    d.ellipse((15, 5, 21, 12), fill=fur)
    d.ellipse((1, 10, 6, 15), fill=cream)
    d.line((16, 7, 15 + f, 0), fill=c("8f7e6a"), width=3)
    d.line((19, 7, 21 - f, 1), fill=c("d8cbb6"), width=3)
    d.line((17, 4, 16 + f, 1), fill=c("e9c6c2"), width=1)
    d.line((20, 5, 21 - f, 2), fill=c("e9c6c2"), width=1)
    d.point((20, 8), fill=c("19171a"))
    d.point((22, 10), fill=c("d18a85"))
    d.line((8, 13, 7 + f, 17), fill=shade, width=2)
    d.line((14, 13, 15 - f, 17), fill=shade, width=2)
    d.line((10, 9, 13, 9), fill=cream, width=1)
    return outline(im, c("564a3e"))'''
    s=replace_function(s,"def rabbit(f):","def fox(f):",new_rabbit,"rabbit animal sprite")

    new_fox = r'''def fox(f):
    im, d = new(30, 20)
    orange, dark, cream = c("c66a30"), c("713b25"), c("f0dfc7")
    # Long bushy tail, compact body, pointed muzzle and tall ears.
    d.ellipse((1, 8, 13, 18), fill=dark)
    d.polygon([(1, 12), (0, 5 + f), (6, 8), (9, 14), (5, 18)], fill=orange)
    d.polygon([(0, 5 + f), (1, 3 + f), (7, 8), (5, 12)], fill=cream)
    d.ellipse((7, 7, 23, 16), fill=dark)
    d.ellipse((8, 6, 22, 15), fill=orange)
    d.line((11, 7, 19, 7), fill=c("e99554"), width=2)
    d.polygon([(18, 7), (23, 4), (28, 7), (29, 11), (24, 14), (19, 13)], fill=orange)
    d.polygon([(22, 6), (21, 0), (25, 5)], fill=dark)
    d.polygon([(25, 6), (29, 1), (28, 8)], fill=dark)
    d.polygon([(25, 11), (30, 10), (28, 14), (23, 14)], fill=cream)
    d.point((26, 8), fill=c("19151a"))
    d.point((29, 11), fill=dark)
    for x, lift in ((10, f), (15, 1-f), (20, f)):
        d.line((x, 14, x + lift, 18), fill=dark, width=2)
    d.line((4, 13, 8, 16), fill=cream, width=2)
    return outline(im, c("4b2b20"))'''
    s=replace_function(s,"def fox(f):","def deer(f):",new_fox,"fox animal sprite")

    new_deer = r'''def deer(f):
    im, d = new(36, 30)
    body, dark, light = c("a66f43"), c("60412e"), c("d6a476")
    # Lean body and long legs.
    d.ellipse((4, 10, 24, 20), fill=dark)
    d.ellipse((5, 9, 23, 18), fill=body)
    d.line((8, 11, 19, 11), fill=light, width=2)
    d.polygon([(19, 12), (25, 4), (30, 5), (29, 14), (23, 18)], fill=body)
    d.ellipse((25, 3, 33, 9), fill=body)
    d.polygon([(28, 4), (31, 1), (34, 4), (31, 6)], fill=light)
    d.point((31, 5), fill=c("17151a"))
    # Branching antlers are clearly separated from ears/head.
    d.line((28, 4, 27, 0, 24, 0), fill=c("d9c28f"), width=2)
    d.line((27, 2, 24, 2, 22, 0), fill=c("d9c28f"), width=2)
    d.line((29, 3, 32, 0, 35, 0), fill=c("d9c28f"), width=2)
    d.line((32, 1, 33, 4), fill=c("d9c28f"), width=1)
    d.line((27, 7, 23, 6), fill=dark, width=2)
    for x, step in ((8, f), (13, 1-f), (19, f), (23, 1-f)):
        d.line((x, 17, x + step, 25), fill=dark, width=2)
        d.line((x + step, 25, x + step, 29), fill=light, width=1)
    d.line((5, 11, 1, 8 + f), fill=dark, width=2)
    for px, py in ((10, 13),(14, 15),(18, 12)):
        d.point((px, py), fill=light)
    return outline(im, c("4b3426"))'''
    s=replace_function(s,"def deer(f):","def bird(f):",new_deer,"deer animal sprite")

    new_bird = r'''def bird(f):
    im, d = new(20, 14)
    body, dark, wing = c("7395a2"), c("354b57"), c("a7c1c5")
    d.ellipse((3, 4, 14, 11), fill=dark)
    d.ellipse((4, 3, 13, 10), fill=body)
    if f == 0:
        d.polygon([(7, 5), (5, 0), (12, 3), (14, 7)], fill=wing)
    else:
        d.polygon([(7, 6), (9, 1), (14, 3), (13, 8)], fill=wing)
    d.polygon([(12, 6), (19, 4), (16, 8), (12, 9)], fill=c("ddb76e"))
    d.point((13, 5), fill=c("17151a"))
    d.line((7, 10, 6, 13), fill=dark, width=1)
    d.line((10, 10, 11, 13), fill=dark, width=1)
    d.line((4, 7, 0, 5 + f), fill=dark, width=2)
    return outline(im, c("34474b"))'''
    s=replace_function(s,"def bird(f):","def slash(f):",new_bird,"bird animal sprite")
    return s
edit("tools/arte_criaturas.py", animal_art_source)

# 8) Update the renderer for 10 coats, larger sprite geometry, a visible saddle,
# and a bucking animation in the first-ride trial.
def render_source(s):
    breeds = ["MANGALARGA", "ARABE", "QUARTO", "CRIOULO", "APPALOOSA"]
    coats = ["ALAZAO", "CASTANHO", "TORDILHO", "PRETO", "PALOMINO",
             "BAIO", "ROSILHO", "APPALOOSA", "PAMPA", "LOBUNO"]
    rows = ["        {" + ", ".join("SPR_HORSE_"+b+"_"+c+"_R0" for c in coats) + "}" for b in breeds]
    fn = '''static int horse_sprite_id(const WildHorse *h, int left, int frame)
{
    static const int base[HORSE_BREED_COUNT][HORSE_COAT_COUNT] = {
''' + ",\n".join(rows) + '''
    };
    int breed = h && h->breed < HORSE_BREED_COUNT ? h->breed : 0;
    int coat = h && h->coat < HORSE_COAT_COUNT ? h->coat : 0;
    return base[breed][coat] + (left ? 2 : 0) + (frame & 1);
}'''
    start=s.find("static int horse_sprite_id(const WildHorse *h, int left, int frame)")
    if start<0:
        raise SystemExit("Não encontrei horse_sprite_id da v0.8")
    end=s.find("\n\nstatic void horse_draw",start)
    if end<0: raise SystemExit("Não encontrei horse_draw")
    s=s[:start]+fn+s[end:]

    saddle_helper = '''static void horse_saddle_draw(const Scene *s, float x, float y)
{
    int sx = sx_of(s, x - 7.0f), sy = sy_of(s, y - 27.0f);
    gfx_fill(sx, sy, 14 * S, 3 * S, 0x3c2419, 128);
    gfx_fill(sx + 3 * S, sy - 2 * S, 8 * S, 4 * S, 0x8b5934, 128);
    gfx_fill(sx + 5 * S, sy - 3 * S, 4 * S, 2 * S, 0xc18a50, 128);
    gfx_fill(sx + 1 * S, sy + 2 * S, 2 * S, 4 * S, 0x4b2d1d, 128);
    gfx_fill(sx + 11 * S, sy + 2 * S, 2 * S, 4 * S, 0x4b2d1d, 128);
}

'''
    if "static void horse_saddle_draw(" not in s:
        s=once(s,"static void horse_draw(const Scene *s, const WildHorse *h)\n{",
               saddle_helper+"static void horse_draw(const Scene *s, const WildHorse *h)\n{",
               "horse saddle drawing helper")
    s=once(s,
        "    if (h->state == HORSE_LASSOED) {",
        "    if (h->saddled) horse_saddle_draw(s, h->x, h->y);\n"
        "    if (h->state == HORSE_LASSOED) {",
        "saddle visible on owned horse")
    old_mount = '''    if (g->mounted) {
        int step = p->moving ? (int)(p->walk / 10) & 1 : 0;
        shadow(s, OBJ_SHADOW_L, p->x, p->y);
        foe_sprite(horse_sprite_id(horse_owned_const(g), g->face_left, step), sx_of(s, p->x - 19),
                   sy_of(s, p->y - 28), 0xffffff, 128);
        gfx_sprite(TEX_HERO, 0, (g->face_left ? DIR_LEFT : DIR_RIGHT) * CHAR_H, CHAR_W, 24,
                   sx_of(s, p->x - 12 + (g->face_left ? 3 : -3)), sy_of(s, p->y - 40 - step), S, 0xffffff, 128);
    } else {'''
    new_mount = '''    if (g->taming == 1) return;
    if (g->mounted) {
        int step = p->moving ? (int)(p->walk / 10) & 1 : 0;
        int buck = g->taming == 3 ? (int)(sinf(g->ride_clock * 10.0f) * 2.0f) : 0;
        const WildHorse *horse = horse_owned_const(g);
        int spr = horse_sprite_id(horse, g->face_left, step);
        const ObjRect *r = &FOE_RECTS[spr];
        shadow(s, OBJ_SHADOW_L, p->x, p->y);
        foe_sprite(spr, sx_of(s, p->x - r->w / 2), sy_of(s, p->y - r->h + 1 + buck), 0xffffff, 128);
        if (horse && horse->saddled) horse_saddle_draw(s, p->x, p->y + buck);
        gfx_sprite(TEX_HERO, 0, (g->face_left ? DIR_LEFT : DIR_RIGHT) * CHAR_H, CHAR_W, 24,
                   sx_of(s, p->x - 12 + (g->face_left ? 3 : -3)),
                   sy_of(s, p->y - 40 - step + buck), S, 0xffffff, 128);
    } else {'''
    s=once(s,old_mount,new_mount,"mounted horse uses larger atlas sprite")
    return s
edit("src/graphics/render.c", render_source)

# 9) Regression tests now expect automatic saddle + first-ride minigame, and
# explicitly exercise its completion and the summon function.
def tests_source(s):
    s=s.replace("CHECK(g.taming == 2 && target_horse->domesticated);",
                "CHECK(g.taming == 3 && target_horse->domesticated && target_horse->owned && target_horse->saddled && g.mounted);")
    old='''    g.slot[0].body.x = target_horse->x - 24.0f;
    g.slot[0].body.y = target_horse->y;
    press(BTN_CROSS);
    CHECK(h->horse && target_horse->owned && target_horse->saddled);'''
    new='''    int last_ride_pulse = -1;
    for (int frame = 0; frame < 1800 && g.taming == 3; ++frame) {
        unsigned held = g.ride_pull > 0 ? BTN_LEFT : BTN_RIGHT;
        float phase_time = g.ride_clock + DT + target_horse->id * 0.031f;
        float phase = fmodf(phase_time, 1.95f);
        int pulse = (int)(phase_time / 1.95f);
        if (phase < 0.46f && pulse != last_ride_pulse) {
            held |= BTN_CROSS;
            last_ride_pulse = pulse;
        }
        step(0, 0, held);
    }
    CHECK(g.taming == 0 && g.mounted);
    CHECK(h->horse && target_horse->owned && target_horse->saddled);'''
    s=once(s,old,new,"automatic saddle and first ride regression")
    old_mount='''    press(BTN_CIRCLE);
    CHECK(g.mounted);
    press(BTN_CIRCLE);
    CHECK(!g.mounted);'''
    new_mount='''    CHECK(g.mounted);
    press(BTN_CIRCLE);
    CHECK(!g.mounted);
    target_horse->x = g.slot[0].body.x + 240.0f;
    target_horse->y = g.slot[0].body.y + 160.0f;
    horse_call(&g);
    CHECK(fabsf(target_horse->x - g.slot[0].body.x) < 100.0f);
    press(BTN_CIRCLE);
    CHECK(g.mounted);
    press(BTN_CIRCLE);
    CHECK(!g.mounted);'''
    s=once(s,old_mount,new_mount,"horse call regression")
    return s
edit("tests/test_logic.c", tests_source)

readme = root / "README-WINDOWS.txt"
if readme.is_file():
    text = readme.read_text(encoding="utf-8")
    text = text.replace("v0.8", "v0.9")
    readme.write_text(text, encoding="utf-8", newline="\n")

print("AETHEL v0.9 applied: visible mouse in F11, correct 768x432 input mapping, click-to-interact, F horse summon, automatic saddle, first-ride minigame, 10 horse coats and redrawn animal sprites.")
