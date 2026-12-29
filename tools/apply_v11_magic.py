#!/usr/bin/env python3
"""AETHEL v1.1: seven hand-cast keyboard-combo spells and a test mage."""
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

# ---------------------------------------------------------------------
# 1) Estado comum do jogo. A magia é independente da arma equipada.
# ---------------------------------------------------------------------
p = "include/aethel/game.h"
s = read(p)
s = once(s,
"""typedef struct { int life, magic, damage; float x, y, vx, vy; } Shot;
typedef struct { int timer, value, hurt_hero; float x, y; } Pop;""",
"""typedef struct { int life, magic, damage; float x, y, vx, vy; } Shot;
typedef struct {
    int active, spell, timer, duration, damage_done;
    float x, y, origin_x, origin_y;
} MagicFx;
typedef struct { int timer, value, hurt_hero; float x, y; } Pop;""",
"estrutura de efeitos mágicos")
s = once(s, "#define MAX_SHOTS 8", "#define MAX_SHOTS 8\n#define MAX_MAGIC_FX 12\n#define MAGIC_SEQUENCE_MAX 6", "limites do sistema mágico")
s = once(s, "    int attack_timer, attack_cd, invul, regen, cast_timer;",
"""    int attack_timer, attack_cd, invul, regen, cast_timer;
    int magic_seq[MAGIC_SEQUENCE_MAX], magic_seq_len, magic_seq_timer;
    int test_profile;
    MagicFx magic_fx[MAX_MAGIC_FX];""", "estado dos combos e perfil de teste")
s = once(s, "void combat_magic(Game *g);",
"""void game_enable_test_profile(Game *g);
void combat_magic(Game *g); /* compatibilidade com o disparo simples */
void combat_spell_input(Game *g, unsigned pressed);
void combat_cast_spell(Game *g, int spell);""", "API de magias")
write(p, s)

# ---------------------------------------------------------------------
# 2) Reconhecimento dos combos, mana, dano, controle e efeitos atrasados.
#    Direções: 0=cima, 1=baixo, 2=esquerda, 3=direita.
# ---------------------------------------------------------------------
p = "src/combat/combat.c"
s = read(p)
old_magic = """void combat_magic(Game *g)
{
    Slot *s = &g->slot[0];
    Character *c = &s->ch;
    if (g->magic_cd > 0) return;
    if (c->mp < 4) { game_toast(g, "Sem mana"); return; }
    c->mp -= 4;
    g->magic_cd = 22;
    g->cast_timer = 24;
    float dx = DIRS[s->body.dir][0], dy = DIRS[s->body.dir][1];
    for (int i = 0; i < MAX_SHOTS; ++i)
        if (g->shots[i].life <= 0) {
            g->shots[i] = (Shot){42, 1, hero_magic_attack(c), s->body.x, s->body.y - 10, dx * 3.6f, dy * 3.6f};
            break;
        }
}

"""
new_magic = r'''
static const unsigned MAGIC_KEYS[4] = {BTN_UP, BTN_DOWN, BTN_LEFT, BTN_RIGHT};
static const unsigned char MAGIC_COMBOS[7][MAGIC_SEQUENCE_MAX] = {
    {0, 1, 0, 0, 0, 0},       /* ↑ ↓ */
    {2, 3, 2, 0, 0, 0},       /* ← → ← */
    {1, 1, 2, 3, 0, 0},       /* ↓ ↓ ← → */
    {3, 0, 3, 1, 0, 0},       /* → ↑ → ↓ */
    {2, 0, 1, 3, 0, 0},       /* ← ↑ ↓ → */
    {1, 2, 1, 0, 0, 0},       /* ↓ ← ↓ ↑ */
    {0, 0, 1, 1, 2, 3}        /* ↑ ↑ ↓ ↓ ← → */
};
static const int MAGIC_LENGTHS[7] = {2, 3, 4, 4, 4, 4, 6};
static const int MAGIC_COSTS[7] = {5, 15, 30, 45, 60, 80, 100};
static const char *const MAGIC_NAMES[7] = {
    "Disparo Arcano", "Dança das Lâminas", "Tentáculos do Abismo",
    "Tempestade Celestial", "Chuva de Meteoros", "Mão do Deus Antigo",
    "Esfera do Infinito"
};

static void magic_fx_spawn(Game *g, int spell, float x, float y, int duration)
{
    int slot = -1;
    for (int i = 0; i < MAX_MAGIC_FX; ++i)
        if (!g->magic_fx[i].active) { slot = i; break; }
    if (slot < 0) {
        slot = 0;
        for (int i = 1; i < MAX_MAGIC_FX; ++i)
            if (g->magic_fx[i].timer < g->magic_fx[slot].timer) slot = i;
    }
    g->magic_fx[slot] = (MagicFx){1, spell, duration, duration, 0, x, y,
        g->slot[0].body.x, g->slot[0].body.y};
}

static void magic_damage_area(Game *g, float x, float y, float radius,
                              float multiplier, int stun_frames)
{
    Character *c = &g->slot[0].ch;
    float dx = DIRS[g->slot[0].body.dir][0];
    float dy = DIRS[g->slot[0].body.dir][1];
    for (int i = 0; i < MAX_FOES; ++i) {
        Foe *f = &g->foes[i];
        if (!f->alive || hypotf(f->x - x, f->y - y) > radius) continue;
        int damage = (int)(hero_magic_attack(c) * multiplier);
        if (damage < 1) damage = 1;
        hit(g, f, damage, dx * (stun_frames ? 10.0f : 5.0f),
            dy * (stun_frames ? 10.0f : 5.0f));
        if (f->alive && stun_frames > 0) {
            f->state = FS_RECOVER;
            f->timer = stun_frames;
        }
    }
}

void combat_cast_spell(Game *g, int spell)
{
    if (spell < 0 || spell >= 7) return;
    Slot *slot = &g->slot[0];
    Character *c = &slot->ch;
    if (g->magic_cd > 0) return;
    int maximum = hero_max_mp(c);
    int cost = (maximum * MAGIC_COSTS[spell] + 99) / 100;
    if (cost < 1) cost = 1;
    if (c->mp < cost) {
        game_toast(g, "Mana insuficiente para %s", MAGIC_NAMES[spell]);
        return;
    }

    c->mp -= cost;
    g->magic_cd = spell == 0 ? 10 : 28;
    g->cast_timer = spell == 6 ? 100 : spell >= 4 ? 58 : 32;

    float dx = DIRS[slot->body.dir][0];
    float dy = DIRS[slot->body.dir][1];
    float hand_x = slot->body.x + dx * 13.0f;
    float hand_y = slot->body.y - 17.0f + dy * 8.0f;
    float cx = slot->body.x + dx * 70.0f;
    float cy = slot->body.y + dy * 70.0f;

    if (spell == 0) {
        /* A esfera sai da mão; o cajado/arma equipado nunca é consultado. */
        int fired = 0;
        for (int i = 0; i < MAX_SHOTS; ++i) {
            if (g->shots[i].life <= 0) {
                g->shots[i] = (Shot){48, 1, hero_magic_attack(c),
                    hand_x, hand_y, dx * 4.2f, dy * 4.2f};
                fired = 1;
                break;
            }
        }
        magic_fx_spawn(g, 0, hand_x, hand_y, 16);
        if (!fired) game_toast(g, "Disparo Arcano preparado");
    } else if (spell == 1) {
        magic_fx_spawn(g, 1, cx, cy, 32);
        magic_damage_area(g, cx, cy, 76.0f, 0.95f, 12);
    } else if (spell == 2) {
        cx = slot->body.x + dx * 64.0f;
        cy = slot->body.y + dy * 64.0f;
        magic_fx_spawn(g, 2, cx, cy, 54);
        magic_damage_area(g, cx, cy, 70.0f, 1.65f, 88);
    } else if (spell == 3) {
        cx = slot->body.x + dx * 92.0f;
        cy = slot->body.y + dy * 92.0f;
        magic_fx_spawn(g, 3, cx, cy, 62);
        magic_damage_area(g, cx, cy, 126.0f, 2.25f, 36);
    } else if (spell == 4) {
        cx = slot->body.x + dx * 122.0f;
        cy = slot->body.y + dy * 122.0f;
        magic_fx_spawn(g, 4, cx, cy, 76);
        magic_damage_area(g, cx, cy, 142.0f, 3.25f, 48);
    } else if (spell == 5) {
        cx = slot->body.x + dx * 82.0f;
        cy = slot->body.y + dy * 82.0f;
        magic_fx_spawn(g, 5, cx, cy, 84);
        magic_damage_area(g, cx, cy, 104.0f, 5.25f, 150);
    } else {
        /* A esfera carrega antes do impacto para dar escala e expectativa. */
        cx = slot->body.x + dx * 160.0f;
        cy = slot->body.y + dy * 160.0f;
        magic_fx_spawn(g, 6, cx, cy, 150);
    }
    g->hero_dirty = 1;
    game_toast(g, "%s! Mana -%d%%", MAGIC_NAMES[spell], MAGIC_COSTS[spell]);
}

void combat_magic(Game *g)
{
    /* Mantido para compatibilidade com atalhos antigos: dispara a magia leve. */
    combat_cast_spell(g, 0);
}

void combat_spell_input(Game *g, unsigned pressed)
{
    unsigned directions = pressed & (BTN_UP | BTN_DOWN | BTN_LEFT | BTN_RIGHT);
    if (!directions || (directions & (directions - 1u))) return;
    if (g->magic_seq_timer <= 0) g->magic_seq_len = 0;

    int token = -1;
    for (int i = 0; i < 4; ++i)
        if (directions == MAGIC_KEYS[i]) { token = i; break; }
    if (token < 0) return;

    int candidate[MAGIC_SEQUENCE_MAX];
    int n = g->magic_seq_len;
    for (int i = 0; i < n; ++i) candidate[i] = g->magic_seq[i];
    if (n < MAGIC_SEQUENCE_MAX) candidate[n++] = token;

    int found = -1, prefix = 0;
    for (int spell = 0; spell < 7; ++spell) {
        if (n > MAGIC_LENGTHS[spell]) continue;
        int matches = 1;
        for (int k = 0; k < n; ++k)
            if (candidate[k] != MAGIC_COMBOS[spell][k]) { matches = 0; break; }
        if (matches) {
            prefix = 1;
            if (n == MAGIC_LENGTHS[spell]) found = spell;
        }
    }

    if (!prefix) {
        n = 1;
        candidate[0] = token;
        prefix = 0;
        for (int spell = 0; spell < 7; ++spell)
            if (MAGIC_COMBOS[spell][0] == token) prefix = 1;
    }

    if (!prefix) {
        g->magic_seq_len = 0;
        g->magic_seq_timer = 0;
        return;
    }
    if (found >= 0) {
        g->magic_seq_len = 0;
        g->magic_seq_timer = 0;
        combat_cast_spell(g, found);
        return;
    }
    g->magic_seq_len = n;
    for (int i = 0; i < n; ++i) g->magic_seq[i] = candidate[i];
    g->magic_seq_timer = 84; /* janela confortável para completar o combo */
}
'''
if old_magic not in s:
    raise SystemExit("combat.c: função de magia v1.0 não encontrada; build interrompido para evitar patch incorreto")
s = once(s, old_magic, new_magic, "substituição do disparo mágico simples")
# Cooldown and combo timeout.
s = once(s, "    if (g->attack_cd > 0) g->attack_cd--;",
"""    if (g->attack_cd > 0) g->attack_cd--;
    if (g->magic_seq_timer > 0 && --g->magic_seq_timer == 0)
        g->magic_seq_len = 0;
    for (int i = 0; i < MAX_MAGIC_FX; ++i) {
        MagicFx *fx = &g->magic_fx[i];
        if (!fx->active) continue;
        if (fx->spell == 6 && !fx->damage_done && fx->timer <= 18) {
            fx->damage_done = 1;
            magic_damage_area(g, fx->x, fx->y, 188.0f, 14.0f, 180);
            game_toast(g, "A ESFERA DO INFINITO DETONOU!");
        }
        if (fx->timer > 0) fx->timer--;
        else fx->active = 0;
    }""", "temporizadores de magia")
write(p, s)

# ---------------------------------------------------------------------
# 3) Ativar combos no mundo e carregar um mago de teste no título.
# ---------------------------------------------------------------------
p = "src/engine/game.c"
s = read(p)
s = once(s,
"""    hero_create_base(&g->slot[0].ch);
    g->hero_dirty = 1;
}

void game_toast""",
"""    hero_create_base(&g->slot[0].ch);
    g->hero_dirty = 1;
}

void game_enable_test_profile(Game *g)
{
    Character *c = &g->slot[0].ch;
    c->race = RACE_ELF;
    hero_create_base(c);
    c->cls = CLASS_MAGE;
    snprintf(c->name, sizeof c->name, "Mago Supremo");
    c->skin = 3;
    c->hair_style = 1;
    c->hair_color = 4;
    c->level = 99;
    c->xp = 0;
    c->skill_points = 999;
    for (int i = 0; i < ST_COUNT; ++i) c->stat[i] = 99;
    c->weapon = 0;
    c->owned = 1u;
    c->coins = 999999999;
    c->potions = 999;
    c->horse = 0;
    c->hp = hero_max_hp(c);
    c->mp = hero_max_mp(c);
    g->test_profile = 1;
    g->has_hero = 1;
    g->menu = 1;
    g->mode = GAME_TITLE;
    g->map = MAP_VILLAGE;
    for (int q = 0; q < QUEST_COUNT; ++q) {
        g->quests.state[q] = QS_DONE;
        for (int j = 0; j < QUESTS[q].n; ++j)
            g->quests.progress[q][j] = (unsigned char)QUESTS[q].obj[j].count;
    }
    combat_spawn(g);
    g->slot[0].body.speed = hero_move_speed(c);
    g->hero_dirty = 1;
}

void game_toast""", "manter game_init normal para os testes de regressão")
s = once(s, "    Slot *s = &g->slot[0];\n    if (p->pressed & BTN_START) {",
"""    Slot *s = &g->slot[0];
    combat_spell_input(g, p->pressed);
    if (p->pressed & BTN_START) {""", "entrada das combinações no mundo")
write(p, s)

p = "src/main_windows.c"
s = read(p)
s = once(s, "    game_init(&game);",
           "    game_init(&game);\n    game_enable_test_profile(&game);",
           "ativar o mago de teste somente no executável Windows")
write(p, s)

# ---------------------------------------------------------------------
# 4) Dinheiro infinito no perfil de teste, sem afetar perfis normais.
# ---------------------------------------------------------------------
p = "src/inventory/shop.c"
s = read(p)
s = once(s, "static int pay(Game *g, int price)\n{\n    Character *c = &g->slot[0].ch;",
"""static int pay(Game *g, int price)
{
    if (g->test_profile) return 1;
    Character *c = &g->slot[0].ch;""", "compras infinitas do perfil de teste")
write(p, s)

# ---------------------------------------------------------------------
# 5) Setas ficam para magias; WASD move. Menus continuam navegáveis.
# ---------------------------------------------------------------------
p = "src/input/input_sdl.c"
s = read(p)
s = once(s,
"""    } else {
        p->mx = ((p->held & BTN_RIGHT) != 0) - ((p->held & BTN_LEFT) != 0);
        p->my = ((p->held & BTN_DOWN) != 0) - ((p->held & BTN_UP) != 0);
    }""",
"""    } else {
        /* Setas são reservadas aos combos mágicos; WASD movimenta o mago. */
        p->mx = (key_down(keys, SDL_SCANCODE_D) != 0) - (key_down(keys, SDL_SCANCODE_A) != 0);
        p->my = (key_down(keys, SDL_SCANCODE_S) != 0) - (key_down(keys, SDL_SCANCODE_W) != 0);
    }""", "movimento WASD separado das setas")
# Only arrow keys feed magic combos; WASD is movement without accidental spell input.
s = once(s, "if (key_down(keys, SDL_SCANCODE_UP) || key_down(keys, SDL_SCANCODE_W)) p->held |= BTN_UP;",
           "if (key_down(keys, SDL_SCANCODE_UP)) p->held |= BTN_UP;", "separar seta cima e W")
s = once(s, "if (key_down(keys, SDL_SCANCODE_DOWN) || key_down(keys, SDL_SCANCODE_S)) p->held |= BTN_DOWN;",
           "if (key_down(keys, SDL_SCANCODE_DOWN)) p->held |= BTN_DOWN;", "separar seta baixo e S")
s = once(s, "if (key_down(keys, SDL_SCANCODE_LEFT) || key_down(keys, SDL_SCANCODE_A)) p->held |= BTN_LEFT;",
           "if (key_down(keys, SDL_SCANCODE_LEFT)) p->held |= BTN_LEFT;", "separar seta esquerda e A")
s = once(s, "if (key_down(keys, SDL_SCANCODE_RIGHT) || key_down(keys, SDL_SCANCODE_D)) p->held |= BTN_RIGHT;",
           "if (key_down(keys, SDL_SCANCODE_RIGHT)) p->held |= BTN_RIGHT;", "separar seta direita e D")
# If a controller is attached, keep its analog stick for movement; its D-pad still generates combos.
s = s.replace("""        if (p->mx > -0.18f && p->mx < 0.18f)
            p->mx = ((p->held & BTN_RIGHT) != 0) - ((p->held & BTN_LEFT) != 0);
        if (p->my > -0.18f && p->my < 0.18f)
            p->my = ((p->held & BTN_DOWN) != 0) - ((p->held & BTN_UP) != 0);""",
"""        if (key_down(keys, SDL_SCANCODE_D) || key_down(keys, SDL_SCANCODE_A))
            p->mx = (key_down(keys, SDL_SCANCODE_D) != 0) - (key_down(keys, SDL_SCANCODE_A) != 0);
        if (key_down(keys, SDL_SCANCODE_S) || key_down(keys, SDL_SCANCODE_W))
            p->my = (key_down(keys, SDL_SCANCODE_S) != 0) - (key_down(keys, SDL_SCANCODE_W) != 0);""", 1)
write(p, s)

# ---------------------------------------------------------------------
# 6) Guia visível dos sete combos e mana na HUD.
# ---------------------------------------------------------------------
p = "src/interface/hud.c"
s = read(p)
anchor = "void render_hud(const Game *g, const PadState pads[PAD_COUNT], int fps)"
guide = r'''
static void hud_magic_guide(const Game *g)
{
    static const char *const lines[7] = {
        "↑ ↓   Disparo Arcano          5%",
        "← → ←   Dança das Lâminas    15%",
        "↓ ↓ ← →   Tentáculos         30%",
        "→ ↑ → ↓   Tempestade         45%",
        "← ↑ ↓ →   Chuva de Meteoros  60%",
        "↓ ← ↓ ↑   Mão do Deus        80%",
        "↑ ↑ ↓ ↓ ← →   Esfera         100%"
    };
    int w = 288, h = 150;
    int x = gfx_screen_w() - w - 18;
    int y = gfx_screen_h() - h - 18;
    ui_panel(x, y, w, h);
    text_plain(x + 13, y + 9, 1, 0x8d3d9d, "GRIMÓRIO — COMBOS DE MÃO");
    for (int i = 0; i < 7; ++i)
        text_plain(x + 13, y + 29 + i * 16, 1, i >= 4 ? 0x8b3a30 : UI_INK, lines[i]);
    if (g->magic_seq_len > 0) {
        char sequence[72] = "Combo: ";
        static const char *const arrows[4] = {"↑ ", "↓ ", "← ", "→ "};
        for (int i = 0; i < g->magic_seq_len; ++i)
            strncat(sequence, arrows[g->magic_seq[i]], sizeof sequence - strlen(sequence) - 1);
        text_plain(x + 13, y + h - 17, 1, 0x3c78c8, sequence);
    }
}

'''
if s.count(anchor) != 1:
    raise SystemExit("hud.c: render_hud marcador inesperado")
s = s.replace(anchor, guide + anchor, 1)
s = once(s, "    hud_toast(g);\n    if (g->debug)",
"""    hud_toast(g);
    if (g->mode == GAME_WORLD) hud_magic_guide(g);
    if (g->debug)""", "chamada do grimório na HUD")
write(p, s)

# ---------------------------------------------------------------------
# 7) VFX pixel-art distintos desenhados no renderizador SDL/PS2 comum.
# ---------------------------------------------------------------------
p = "src/graphics/render.c"
s = read(p)
anchor = "static void render_view(const Game *g, const Slot *slot, Rect view)"
fx_draw = r'''
static void magic_ray(const Scene *s, float ax, float ay, float bx, float by,
                      int thickness, uint32_t color, int alpha)
{
    for (int i = 0; i <= 10; ++i) {
        float t = i / 10.0f;
        int x = sx_of(s, ax + (bx - ax) * t);
        int y = sy_of(s, ay + (by - ay) * t);
        int w = thickness * S;
        gfx_fill(x - w / 2, y - w / 2, w, w, color, alpha);
    }
}

static void magic_ring(const Scene *s, float x, float y, int radius,
                       uint32_t color, int alpha)
{
    int cx = sx_of(s, x), cy = sy_of(s, y), r = radius * S;
    int t = 2 * S;
    gfx_fill(cx - r, cy - r, r * 2, t, color, alpha);
    gfx_fill(cx - r, cy + r - t, r * 2, t, color, alpha);
    gfx_fill(cx - r, cy - r, t, r * 2, color, alpha);
    gfx_fill(cx + r - t, cy - r, t, r * 2, color, alpha);
    gfx_fill(cx - r / 2, cy - r, r, t, color, alpha / 2);
}

static void magic_fx_draw(const Scene *s, const MagicFx *fx, unsigned frame)
{
    if (!fx->active) return;
    float x = fx->x, y = fx->y;
    int pulse = (int)((frame / 3 + (unsigned)fx->spell * 11) % 20);
    int fade = fx->timer < 18 ? fx->timer * 7 : 118;
    if (fade > 128) fade = 128;
    if (fade < 18) fade = 18;

    static const uint32_t beam_colors[7] = {
        0x86eaff, 0x66ddff, 0xa85cff, 0x4c9cff, 0xff873e, 0x9e64e8, 0x64cfff
    };
    if (fx->spell > 0) {
        magic_ray(s, fx->origin_x, fx->origin_y - 17.0f, x, y,
                  fx->spell >= 4 ? 7 : 4, beam_colors[fx->spell], fade);
        magic_ring(s, fx->origin_x, fx->origin_y - 17.0f,
                   10 + pulse / 4, beam_colors[fx->spell], fade / 2);
    }

    switch (fx->spell) {
    case 0: /* brilho concentrado nas mãos */
        for (int i = 0; i < 8; ++i) {
            float a = (float)i * 0.785398f;
            magic_ray(s, x, y, x + cosf(a) * (8 + pulse / 2),
                      y + sinf(a) * (8 + pulse / 2), 2, 0x8ceaff, fade);
        }
        gfx_fill(sx_of(s, x) - 3 * S, sy_of(s, y) - 3 * S, 6 * S, 6 * S, 0xffffff, 128);
        break;
    case 1: /* três cortes cruzados */
        for (int i = 0; i < 3; ++i) {
            float ox = (float)(i - 1) * 19.0f;
            magic_ray(s, x - 43 + ox, y + 28, x + 36 + ox, y - 30,
                      5, 0x75e9ff, fade);
            magic_ray(s, x - 40 + ox, y + 31, x + 39 + ox, y - 27,
                      1, 0xffffff, 128);
        }
        magic_ring(s, x, y, 48 + pulse, 0x4bbdff, fade / 2);
        break;
    case 2: /* tentáculos que nascem de runas no chão */
        magic_ring(s, x, y + 19, 45 + pulse / 3, 0xb95aff, fade);
        for (int i = 0; i < 6; ++i) {
            float base = x + (float)(i - 3) * 18.0f;
            float sign = (i & 1) ? 1.0f : -1.0f;
            float lastx = base, lasty = y + 24;
            for (int k = 1; k <= 6; ++k) {
                float t = k / 6.0f;
                float nx = base + sign * sinf(t * 2.7f + i) * (12 + t * 17);
                float ny = y + 24 - t * (54 + pulse);
                magic_ray(s, lastx, lasty, nx, ny, 5 - k / 2, 0x8b45d6, fade);
                magic_ray(s, lastx, lasty - 1, nx, ny - 1, 1, 0xe7b7ff, 128);
                lastx = nx; lasty = ny;
            }
        }
        break;
    case 3: /* relâmpagos ramificados */
        magic_ring(s, x, y + 15, 65 + pulse, 0x4e94ff, fade / 2);
        for (int i = 0; i < 7; ++i) {
            float sx = x + (float)(i - 3) * 34.0f;
            float ex = sx + (float)((i % 3) - 1) * 22.0f;
            float lastx = sx, lasty = y - 90 - (i % 2) * 23;
            for (int k = 1; k <= 5; ++k) {
                float t = k / 5.0f;
                float nx = sx + (ex - sx) * t + sinf(t * 21 + i) * 13;
                float ny = lasty + 22;
                magic_ray(s, lastx, lasty, nx, ny, 3, 0x8edfff, fade);
                magic_ray(s, lastx, lasty, nx, ny, 1, 0xffffff, 128);
                lastx = nx; lasty = ny;
            }
        }
        break;
    case 4: /* chuva de meteoros com rastros quentes */
        magic_ring(s, x, y + 22, 66 + pulse * 2, 0xff8b3d, fade);
        for (int i = 0; i < 8; ++i) {
            float ox = (float)((i * 37) % 130 - 65);
            float oy = (float)((i * 23) % 74 - 37);
            float sx = x + ox - 28, sy = y + oy - 95;
            float ex = x + ox, ey = y + oy + 8;
            magic_ray(s, sx, sy, ex, ey, 7, 0xf15a24, fade);
            magic_ray(s, sx + 2, sy, ex + 2, ey, 2, 0xffe49b, 128);
            gfx_fill(sx_of(s, ex) - 4 * S, sy_of(s, ey) - 4 * S,
                     8 * S, 8 * S, 0xffd06a, fade);
        }
        break;
    case 5: /* mão espectral: pulso, palma e cinco dedos */
        magic_ring(s, x, y + 20, 84 + pulse, 0x9f63ff, fade);
        gfx_fill(sx_of(s, x) - 35 * S, sy_of(s, y) - 17 * S,
                 70 * S, 64 * S, 0x6133ae, fade);
        gfx_fill(sx_of(s, x) - 30 * S, sy_of(s, y) - 13 * S,
                 60 * S, 54 * S, 0xb88cff, fade);
        for (int i = 0; i < 5; ++i) {
            int finger_x = sx_of(s, x) + (i - 2) * 13 * S;
            int finger_h = (i == 1 || i == 2) ? 65 : 50;
            gfx_fill(finger_x - 5 * S, sy_of(s, y) - (finger_h + 15) * S,
                     10 * S, finger_h * S, 0x7040c8, fade);
            gfx_fill(finger_x - 2 * S, sy_of(s, y) - (finger_h + 13) * S,
                     4 * S, (finger_h - 5) * S, 0xd8c0ff, 128);
        }
        gfx_fill(sx_of(s, x) - 42 * S, sy_of(s, y) + 12 * S,
                 84 * S, 12 * S, 0xe8dfff, fade);
        break;
    case 6: { /* esfera suprema: núcleo, anéis e raios de energia */
        int radius = 20 + (150 - fx->timer) / 3;
        if (radius > 88) radius = 88;
        magic_ring(s, x, y, radius + 16, 0x6adfff, fade);
        magic_ring(s, x, y, radius, 0x9cddff, 128);
        magic_ring(s, x, y, radius - 8, 0xffffff, fade);
        for (int i = 0; i < 12; ++i) {
            float a = (float)i * 0.523599f + frame * 0.035f;
            magic_ray(s, x + cosf(a) * (radius + 8), y + sinf(a) * (radius + 8),
                      x + cosf(a) * (radius + 35), y + sinf(a) * (radius + 35),
                      3, 0x5ecfff, fade);
        }
        int cx = sx_of(s, x), cy = sy_of(s, y);
        gfx_fill(cx - radius * S / 2, cy - radius * S / 2,
                 radius * S, radius * S, 0x4c9dff, fade);
        gfx_fill(cx - radius * S / 3, cy - radius * S / 3,
                 radius * S * 2 / 3, radius * S * 2 / 3, 0xdaf8ff, 128);
        if (fx->timer <= 20 && (frame / 2) % 2 == 0)
            gfx_fill(cx - radius * S, cy - radius * S,
                     radius * S * 2, radius * S * 2, 0xffffff, 45);
        break;
    }
    default:
        break;
    }
}

'''
if s.count(anchor) != 1:
    raise SystemExit("render.c: marcador de render_view não encontrado")
s = s.replace(anchor, fx_draw + anchor, 1);
s = once(s,
"""    for (int n = 0; n < NPC_COUNT; n++) {
        int mark = has_marker(g, n);""",
"""    for (int i = 0; i < MAX_MAGIC_FX; ++i)
        magic_fx_draw(&s, &g->magic_fx[i], g->frame);

    for (int n = 0; n < NPC_COUNT; n++) {
        int mark = has_marker(g, n);""", "desenho dos efeitos mágicos")
write(p, s)

# ---------------------------------------------------------------------
# 8) Teste de compilação e regressão já existente é executado pelo workflow.
# ---------------------------------------------------------------------
print("AETHEL v1.1 Magic patch applied: 7 arrow combos, hand-cast spells, pixel VFX and Mago Supremo test profile.")
