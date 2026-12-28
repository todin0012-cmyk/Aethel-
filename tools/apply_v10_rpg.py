#!/usr/bin/env python3
from pathlib import Path
import re, sys

root = Path(sys.argv[1]).resolve()

def read(rel):
    p = root / rel
    if not p.is_file():
        raise SystemExit("Arquivo ausente: " + rel)
    raw = p.read_bytes()
    for encoding in ("utf-8", "cp1252", "latin-1"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            pass
    raise SystemExit("Não foi possível decodificar: " + rel)

def write(rel, value):
    (root / rel).write_text(value, encoding="utf-8", newline="\n")

def once(s, old, new, label):
    n = s.count(old)
    if n != 1:
        raise SystemExit(f"{label}: esperava 1 ocorrência, encontrei {n}")
    return s.replace(old, new, 1)

def edit(rel, fn):
    write(rel, fn(read(rel)))

def replace_function(s, start, end, body, label):
    a = s.find(start)
    if a < 0:
        raise SystemExit(label + ": início não encontrado")
    b = s.find(end, a + len(start))
    if b < 0:
        raise SystemExit(label + ": próximo marcador não encontrado")
    return s[:a] + body.rstrip() + "\n\n" + s[b:]

# ---------------------------------------------------------------------
# 1) Dados: inventário grande, 7 espaços de equipamento e drops no mundo.
# ---------------------------------------------------------------------
def hero_header(s):
    s = once(s, "enum { SKIN_COUNT = 4, HAIR_STYLES = 4, HAIR_COLORS = 6, NAME_CHARS = 10, NAME_BYTES = 32 };",
             "enum { SKIN_COUNT = 4, HAIR_STYLES = 4, HAIR_COLORS = 6, NAME_CHARS = 10, NAME_BYTES = 32 };\n"
             "enum { GEAR_HEAD, GEAR_CHEST, GEAR_LEGS, GEAR_HANDS, GEAR_FEET, GEAR_RING, GEAR_AMULET, GEAR_COUNT };\n"
             "#define HERO_ITEM_CAPACITY 128",
             "espaços de equipamento")
    s = once(s, "    int mats[MAT_COUNT];\n    int horse;",
             "    int mats[MAT_COUNT];\n"
             "    unsigned short items[HERO_ITEM_CAPACITY]; /* quantidades de consumíveis e equipamentos */\n"
             "    int gear[GEAR_COUNT]; /* IDs equipados; zero = vazio */\n"
             "    int horse;",
             "inventário e equipamentos no personagem")
    s = once(s, "void hero_set_class(Character *c, int cls); /* volta atributos, nível e XP ao inicial */",
             "void hero_set_class(Character *c, int cls); /* compatibilidade com personagens antigos */\n"
             "void hero_create_base(Character *c); /* personagem inicial sem classe, arma ou armadura */\n"
             "float hero_move_speed(const Character *c);\n"
             "int hero_magic_attack(const Character *c);\n"
             "const char *hero_build_name(const Character *c);",
             "API de personagem sem classe")
    return s
edit("include/aethel/hero.h", hero_header)

def game_header(s):
    s = once(s, "enum { CF_NAME, CF_RACE, CF_SKIN, CF_STYLE, CF_COLOR, CF_CLASS, CF_START, CF_COUNT };",
             "enum { CF_NAME, CF_RACE, CF_SKIN, CF_STYLE, CF_COLOR, CF_CLASS, CF_START, CF_COUNT };",
             "preservar campo de estilo livre na criação")
    s = once(s, "#define SHOP_MAX 16", "#define SHOP_MAX 128\n#define MAX_DROPS 64", "capacidade de loja e drops")
    s, foe_limit_hits = re.subn(r"(?m)^#define MAX_FOES \d+$", "#define MAX_FOES 96", s)
    if foe_limit_hits != 1: raise SystemExit("MAX_FOES: não foi possível atualizar limite de inimigos")
    s = once(s, "#define MAX_POPS 6",
             "#define MAX_POPS 6\n"
             "typedef struct { int active, item, count, timer; float x, y; } GroundDrop;",
             "estrutura de drop")
    item_start = s.find("typedef enum { CAT_WEAPON")
    item_end = s.find("extern const ItemDef ITEMS[ITEM_DEFS];", item_start)
    if item_start < 0 or item_end < 0:
        raise SystemExit("catálogo de itens: limites da declaração não encontrados")
    item_end += len("extern const ItemDef ITEMS[ITEM_DEFS];")
    item_defs = """typedef enum { CAT_WEAPON, CAT_USE, CAT_MATERIAL, CAT_KEY, CAT_EQUIPMENT } ItemCategory;
enum { INV_TABS = 6, INV_COLS = 8, INV_ROWS = 4, INV_PAGE_SIZE = INV_COLS * INV_ROWS, SHOP_ROWS = 10 };
typedef struct {
    const char *name, *desc; ItemCategory cat; int icon, ref;
    int gear_slot, atk, defense, magic, rarity, price;
} ItemDef;
enum {
    IT_POTION = WEAPON_COUNT, IT_IRON, IT_LEATHER, IT_GEL, IT_HERB, IT_CRATE, IT_FRAGMENT, IT_HORSE,
    IT_GEAR_FIRST, IT_GEAR_COUNT = 105, ITEM_DEFS = IT_GEAR_FIRST + IT_GEAR_COUNT
};
extern const ItemDef ITEMS[ITEM_DEFS];"""
    s = s[:item_start] + item_defs + s[item_end:]
    s = once(s, "    int chief_dead;\n    int shop;\n    int peaceful; /* testes: sem inimigos */\n    int inv_tab, inv_cursor;",
             "    int chief_dead, dungeon_boss_dead;\n"
             "    int shop;\n"
             "    int peaceful; /* testes: sem inimigos */\n"
             "    int inv_tab, inv_cursor, inv_page;\n"
             "    int magic_cd;\n"
             "    GroundDrop drops[MAX_DROPS];",
             "estado de drops, dungeon e magia")
    s = once(s, "int item_count(const Game *g, int item);",
             "int item_count(const Game *g, int item);\n"
             "void inventory_equip(Game *g, int item);\n"
             "void world_drop_item(Game *g, int item, int count, float x, float y);\n"
             "void combat_magic(Game *g);",
             "API de loot/equipamento/magia")
    return s
edit("include/aethel/game.h", game_header)

def map_header(s):
    def append_before_count(source, enum_name, members):
        pattern = rf"(typedef enum\s*\{{)([^}}]*)(\}}\s*{enum_name};)"
        m = re.search(pattern, source, re.S)
        if not m:
            raise SystemExit(enum_name + ": enum não encontrado")
        body = m.group(2)
        missing = [member for member in members if not re.search(rf"\b{member}\b", body)]
        if missing:
            pos = re.search(rf"\b{enum_name.replace('Id','')}_COUNT\b|\b[A-Z_]+_TYPES\b|\b[A-Z_]+_COUNT\b", body)
            if not pos:
                raise SystemExit(enum_name + ": marcador COUNT/TYPES não encontrado")
            prefix = body[:pos.start()].rstrip()
            suffix = body[pos.start():].lstrip()
            separator = " " if prefix.endswith(",") else ", "
            body = prefix + separator + ", ".join(missing) + ", " + suffix
        return source[:m.start(2)] + body + source[m.end(2):]
    s = append_before_count(s, "MapId", ["MAP_GOBLIN_CAMP", "MAP_BANDIT_CAMP", "MAP_DUNGEON"])
    s = append_before_count(s, "FoeType", ["FOE_RAIDER", "FOE_SHAMAN", "FOE_GOLEM", "FOE_WRAITH", "FOE_DUNGEON_BOSS"])
    return s

edit("include/aethel/map.h", map_header)

# ---------------------------------------------------------------------
# 2) Personagem sem classe: atributos neutros, build derivada do gear.
# ---------------------------------------------------------------------
def hero_source(s):
    s = s.replace('#include "aethel/hero.h"', '#include <string.h>\n#include "aethel/game.h"', 1)
    s = once(s, '{"Espada gasta", 3, 24, 24, 0, 15, {0}},',
             '{"Punhos", 2, 18, 22, 0, 0, {0}},',
             "arma inicial desarmada")
    marker = "int hero_xp_needed(int level) { return 100 + (level - 1) * 80; }"
    base = r'''
void hero_create_base(Character *c)
{
    static const int base[ST_COUNT] = {5, 5, 5, 5, 5, 5};
    c->cls = CLASS_WARRIOR; /* só paleta visual antiga; não determina classe nem atributos */
    c->level = 1;
    c->xp = 0;
    c->skill_points = 0;
    for (int i = 0; i < ST_COUNT; ++i)
        c->stat[i] = base[i] + RACE_BONUS[c->race][i];
    c->weapon = 0; /* punhos */
    c->owned = 1u;
    c->horse = 0;
    c->coins = 30;
    c->potions = 1;
    for (int i = 0; i < MAT_COUNT; ++i) c->mats[i] = 0;
    memset(c->items, 0, sizeof c->items);
    memset(c->gear, 0, sizeof c->gear);
    c->hp = hero_max_hp(c);
    c->mp = hero_max_mp(c);
}

static int gear_bonus(const Character *c, int field)
{
    int total = 0;
    for (int i = 0; i < GEAR_COUNT; ++i) {
        int item = c->gear[i];
        if (item >= IT_GEAR_FIRST && item < ITEM_DEFS) {
            if (field == 0) total += ITEMS[item].atk;
            else if (field == 1) total += ITEMS[item].defense;
            else total += ITEMS[item].magic;
        }
    }
    return total;
}

const char *hero_build_name(const Character *c)
{
    int magic = gear_bonus(c, 2);
    int defense = gear_bonus(c, 1);
    if (c->weapon == 4 || c->weapon == 8) return "Atirador";
    if (c->weapon == 5 || magic >= 5) return "Místico";
    if (defense >= 12) return "Guardião";
    if (c->stat[ST_AGI] > c->stat[ST_STR] + 2) return "Ágil";
    if (c->weapon == 0) return "Aventureiro";
    return "Combatente";
}

float hero_move_speed(const Character *c)
{
    float speed = 72.0f + c->stat[ST_AGI] * 1.8f;
    int armor = gear_bonus(c, 1);
    if (armor > 24) speed -= 5.0f;
    if (speed < 64.0f) speed = 64.0f;
    if (speed > 104.0f) speed = 104.0f;
    return speed;
}

int hero_magic_attack(const Character *c)
{
    return c->stat[ST_INT] + c->level * 2 + gear_bonus(c, 2) * 2 + 4;
}
'''
    s = once(s, marker, base + "\n" + marker, "base neutra e classe dinâmica")
    s = once(s,
             "        c->skill_points++;\n"
             "        for (int i = 0; i < ST_COUNT; i++)\n"
             "            c->stat[i] += CLASSES[c->cls].growth[i];",
             "        c->skill_points += 2; /* evolução livre: distribua pontos conforme seu estilo */",
             "progressão sem classe")
    s = once(s, "int hero_max_mp(const Character *c) { return 10 + c->stat[ST_INT] * 6 + c->level * 2; }",
             "int hero_max_mp(const Character *c) { return 12 + c->stat[ST_INT] * 6 + c->level * 2 + gear_bonus(c, 2) * 3; }",
             "mana com equipamentos")
    s = once(s, "    return c->stat[s] + w->atk + c->level * 2;",
             "    return c->stat[s] + w->atk + c->level * 2 + gear_bonus(c, 0);",
             "ataque com bônus de equipamentos")
    s = once(s, "int hero_defense(const Character *c) { return c->stat[ST_RES] + c->stat[ST_VIT] / 2; }",
             "int hero_defense(const Character *c) { return c->stat[ST_RES] + c->stat[ST_VIT] / 2 + gear_bonus(c, 1); }",
             "defesa com armadura")
    s = once(s,
             "    return 3 + c->stat[ST_LUK] / 2 + (c->cls == CLASS_ROGUE ? c->stat[ST_AGI] / 2 : 0);",
             "    return 3 + c->stat[ST_LUK] / 2 + c->stat[ST_AGI] / 3;",
             "crítico sem classe")
    return s
edit("src/characters/hero.c", hero_source)

def creation_source(s):
    s = s.replace("hero_set_class(c, CLASS_WARRIOR);", "hero_create_base(c);")
    s = s.replace("hero_set_class(c, c->cls);", "hero_create_base(c);")
    s = s.replace("        case CF_CLASS: hero_set_class(c, cycle(c->cls, delta, CLASS_COUNT)); break;\n", "")
    # O campo visual fica como orientação, não como escolha de classe.
    return s
edit("src/engine/creation.c", creation_source)

# Game initialization and movement no longer read class speed or class gates.
def game_source(s):
    s = s.replace("hero_set_class(&g->slot[0].ch, CLASS_WARRIOR);", "hero_create_base(&g->slot[0].ch);")
    s = s.replace("g->slot[0].body.speed = CLASSES[g->slot[0].ch.cls].speed;",
                  "g->slot[0].body.speed = hero_move_speed(&g->slot[0].ch);")
    s = s.replace("s->body.speed = CLASSES[s->ch.cls].speed;", "s->body.speed = hero_move_speed(&s->ch);")
    s = s.replace("s->body.speed = CLASSES[s->ch.cls].speed * (g->mounted ? horse_mount_multiplier(mount) : 1.0f);",
                  "s->body.speed = hero_move_speed(&s->ch) * (g->mounted ? horse_mount_multiplier(mount) : 1.0f);")
    s = s.replace("s->body.speed = CLASSES[s->ch.cls].speed * (g->mounted ? 1.7f : 1.0f);",
                  "s->body.speed = hero_move_speed(&s->ch) * (g->mounted ? 1.7f : 1.0f);")
    s = s.replace("if (pressed & BTN_L1) combat_heal(g);",
                  "if (pressed & BTN_L1) combat_magic(g);\n    if (pressed & BTN_L2) combat_heal(g);")
    # Loot is collected with the normal interact/cross action, including mouse clicks
    # routed through the v0.9 input path.
    if "static int pickup_drop(Game *g)" not in s:
        insert = r'''
static int pickup_drop(Game *g)
{
    Character *c = &g->slot[0].ch;
    Player *p = &g->slot[0].body;
    for (int i = 0; i < MAX_DROPS; ++i) {
        GroundDrop *d = &g->drops[i];
        if (!d->active || hypotf(d->x - p->x, d->y - p->y) > 28.0f) continue;
        if (d->item < WEAPON_COUNT) {
            c->owned |= 1u << d->item;
        } else if (d->item == IT_POTION) {
            c->potions += d->count;
        } else if (d->item >= IT_IRON && d->item <= IT_GEL) {
            c->mats[ITEMS[d->item].ref] += d->count;
        } else if (d->item >= IT_GEAR_FIRST && d->item < ITEM_DEFS) {
            c->items[d->item] += (unsigned short)d->count;
        }
        game_toast(g, "Coletado: %s x%d", ITEMS[d->item].name, d->count);
        d->active = 0;
        g->hero_dirty = 1;
        return 1;
    }
    return 0;
}

static void loot_tick(Game *g)
{
    for (int i = 0; i < MAX_DROPS; ++i) {
        GroundDrop *d = &g->drops[i];
        if (d->active && --d->timer <= 0) d->active = 0;
    }
}

void world_drop_item(Game *g, int item, int count, float x, float y)
{
    if (item < 0 || item >= ITEM_DEFS || count <= 0) return;
    int slot = -1;
    for (int i = 0; i < MAX_DROPS; ++i)
        if (!g->drops[i].active) { slot = i; break; }
    if (slot < 0) {
        slot = 0;
        for (int i = 1; i < MAX_DROPS; ++i)
            if (g->drops[i].timer < g->drops[slot].timer) slot = i;
    }
    g->drops[slot] = (GroundDrop){1, item, count, 3600, x, y};
}
'''
        anchor = "static void world_update(Game *g"
        idx = s.find(anchor)
        if idx < 0: raise SystemExit("game.c: world_update não encontrado")
        s = s[:idx] + insert + "\n" + s[idx:]
    # Automatically collect nearby ground loot; this works with both mouse and controller.
    anchor = "static void world_update(Game *g"
    idx = s.find(anchor)
    if idx < 0: raise SystemExit("game.c: world_update não encontrado")
    body_start = s.find("{", idx + len(anchor))
    if body_start < 0: raise SystemExit("game.c: abertura de world_update não encontrada")
    body = s[body_start + 1:]
    if "pickup_drop(g);" not in body[:700]:
        s = s[:body_start + 1] + "\n    (void)pickup_drop(g);\n" + s[body_start + 1:]
    # Tick timers after combat so newly created drops persist for at least a full frame.
    if "loot_tick(g);" not in s:
        s = once(s, "combat_update(g, dt);", "combat_update(g, dt);\n    loot_tick(g);", "timer dos drops")
    # Reset loot on a genuinely new game.
    s = s.replace("memset(g->shots, 0, sizeof g->shots);", "memset(g->shots, 0, sizeof g->shots);\n    memset(g->drops, 0, sizeof g->drops);")
    return s
edit("src/engine/game.c", game_source)

# ---------------------------------------------------------------------
# 3) 105 peças novas e sistema de equipar/trocar.
# ---------------------------------------------------------------------
GEAR_NAMES = [
 ["Capuz de Linho","Touca de Couro","Elmo de Cobre","Capacete de Ferro","Máscara do Caçador","Capuz da Névoa","Elmo de Aço","Máscara de Osso","Coroa de Espinhos","Elmo dos Guardiões","Capuz Arcano","Máscara da Cripta","Elmo Dracônico","Coroa Solar","Diadema de Aethel"],
 ["Peitoral de Couro","Túnica de Viajante","Cota de Malha","Peitoral de Ferro","Manto do Bosque","Armadura de Aço","Manto Arcano","Cota de Escamas","Peitoral do Guardião","Túnica da Névoa","Armadura Rúnica","Cota da Cripta","Couraça Dracônica","Armadura Celestial","Peitoral de Aethel"],
 ["Calças Remendadas","Perneiras de Couro","Grevas de Cobre","Grevas de Ferro","Calças do Caçador","Perneiras de Aço","Grevas Rúnicas","Calças da Névoa","Grevas do Guardião","Perneiras de Escamas","Grevas da Cripta","Calças do Vento","Grevas Dracônicas","Perneiras Celestiais","Grevas de Aethel"],
 ["Luvas Simples","Munhequeiras de Couro","Manoplas de Cobre","Manoplas de Ferro","Luvas do Batedor","Manoplas de Aço","Luvas Arcanas","Manoplas de Ossos","Luvas do Guardião","Manoplas da Névoa","Garras da Cripta","Luvas Rúnicas","Manoplas Dracônicas","Punhos Celestiais","Manoplas de Aethel"],
 ["Botas de Pano","Botas de Couro","Sapatos do Viajante","Botas de Ferro","Botas do Bosque","Grevas de Passo","Botas da Névoa","Botas de Aço","Botas do Guardião","Botas Rúnicas","Botas da Cripta","Botas do Vento","Botas Dracônicas","Botas Celestiais","Botas de Aethel"],
 ["Anel de Cobre","Anel de Ferro","Anel do Viajante","Anel de Proteção","Anel da Névoa","Anel do Caçador","Anel Arcano","Anel de Osso","Anel do Guardião","Anel Rúnico","Anel da Cripta","Anel do Vento","Anel Dracônico","Anel Celestial","Anel de Aethel"],
 ["Amuleto de Madeira","Amuleto de Osso","Pingente de Cobre","Amuleto de Couro","Pingente da Névoa","Amuleto do Bosque","Talismã Arcano","Pingente de Pedra","Amuleto do Guardião","Talismã Rúnico","Amuleto da Cripta","Pingente do Vento","Amuleto Dracônico","Talismã Celestial","Amuleto de Aethel"]
]
GEAR_ICONS = ["SPR_ICON_W1","SPR_ICON_W3","SPR_ICON_LEATHER","SPR_ICON_W2","SPR_ICON_W4","SPR_ICON_FRAGMENT","SPR_ICON_GEL"]
GEAR_LABELS = ["cabeça","peitoral","pernas","mãos","pés","anel","amuleto"]

def make_gear_entries():
    entries = []
    for slot, names in enumerate(GEAR_NAMES):
        for tier, name in enumerate(names):
            grade = tier // 3
            defense = (slot in (0,1,2,4)) * (1 + grade * 2) + (1 if slot in (5,6) and tier >= 3 else 0)
            attack = (1 + grade) if slot == 3 else (grade if slot in (5,6) else 0)
            magic = (1 + grade) if slot in (5,6) and tier % 2 == 0 else (grade if slot == 0 and tier >= 9 else 0)
            price = 18 + (tier + 1) * (tier + 4) * 2 + slot * 17
            rarity = min(4, grade)
            desc = f"Equipamento de {GEAR_LABELS[slot]}. ATQ +{attack}, DEF +{defense}, MAG +{magic}."
            entries.append(
                f'    [IT_GEAR_FIRST + {slot*15+tier}] = {{"{name}", "{desc}", CAT_EQUIPMENT, {GEAR_ICONS[slot]}, 0, {slot}, {attack}, {defense}, {magic}, {rarity}, {price}}},'
            )
    return "\n".join(entries)

def inventory_source(s):
    start = s.find("#define W(i, d)")
    end = s.find("\n\nint item_count", start)
    if start < 0 or end < 0:
        raise SystemExit("inventory.c: tabela ITEMS não encontrada")
    table = '''#define W(i, d) {0, d, CAT_WEAPON, SPR_ICON_W0 + i, i, -1, 0, 0, 0, 0, 0}
const ItemDef ITEMS[ITEM_DEFS] = {
    W(0, "Combate corpo a corpo sem arma."),
    W(1, "Leve e rápida."),
    W(2, "Golpe lento e pesado."),
    W(3, "Equilibrada e confiável."),
    W(4, "Atira flechas."),
    W(5, "Foco de fogo; a magia também pode sair das mãos."),
    W(6, "Esmaga tudo, devagar."),
    W(7, "Forjada com runas antigas."),
    W(8, "Alcança muito longe."),
    [IT_POTION] = {"Poção", "Recupera vida e mana.", CAT_USE, SPR_ICON_POTION, 0},
    [IT_IRON] = {"Ferro", "Material deixado por monstros.", CAT_MATERIAL, SPR_ICON_IRON, MAT_IRON},
    [IT_LEATHER] = {"Couro", "Material deixado por animais e saqueadores.", CAT_MATERIAL, SPR_ICON_LEATHER, MAT_LEATHER},
    [IT_GEL] = {"Gel", "Núcleo de criatura gelatinosa.", CAT_MATERIAL, SPR_ICON_GEL, MAT_GEL},
    [IT_HERB] = {"Erva perfumada", "Item de missão.", CAT_KEY, SPR_ICON_HERB, Q_HERBS},
    [IT_CRATE] = {"Caixote", "Suprimentos da Mirela.", CAT_KEY, SPR_ICON_CRATE, Q_SUPPLIES},
    [IT_FRAGMENT] = {"Fragmento de Aethel", "Guarda um rosto: o seu.", CAT_KEY, SPR_ICON_FRAGMENT, Q_STEP},
    [IT_HORSE] = {"Sela do cavalo", "Círculo monta e desmonta.", CAT_KEY, SPR_ICON_SADDLE, 0},
''' + make_gear_entries() + "\n};"
    s = s[:start] + table + s[end:]
    a = s.find("int item_count(const Game *g, int item)")
    b = s.find("\n\n/* abas:", a)
    if a < 0 or b < 0: raise SystemExit("inventory.c: item_count não encontrado")
    count_fn = r'''
int item_count(const Game *g, int item)
{
    const Character *c = &g->slot[0].ch;
    const QuestLog *q = &g->quests;
    if (item < 0 || item >= ITEM_DEFS) return 0;
    if (item < WEAPON_COUNT) return (c->owned >> item) & 1;
    switch (item) {
    case IT_POTION: return c->potions;
    case IT_IRON:
    case IT_LEATHER:
    case IT_GEL: return c->mats[ITEMS[item].ref];
    case IT_HERB: return q->state[Q_HERBS] == QS_ACTIVE ? q->progress[Q_HERBS][0] : 0;
    case IT_CRATE: return q->state[Q_SUPPLIES] == QS_ACTIVE ? q->progress[Q_SUPPLIES][0] : 0;
    case IT_FRAGMENT: return q->state[Q_STEP] == QS_DONE || (q->state[Q_STEP] == QS_ACTIVE && q->progress[Q_STEP][1]);
    case IT_HORSE: return c->horse;
    default: return item >= IT_GEAR_FIRST ? c->items[item] : 0;
    }
}

void inventory_equip(Game *g, int item)
{
    Character *c = &g->slot[0].ch;
    if (item < 0 || item >= ITEM_DEFS) return;
    if (item < WEAPON_COUNT) {
        c->weapon = item;
        game_toast(g, "Equipado: %s", WEAPONS[item].name);
        g->hero_dirty = 1;
        return;
    }
    if (item < IT_GEAR_FIRST || item >= ITEM_DEFS || ITEMS[item].cat != CAT_EQUIPMENT) return;
    int slot = ITEMS[item].gear_slot;
    if (slot < 0 || slot >= GEAR_COUNT || c->items[item] == 0) return;
    int old = c->gear[slot];
    if (old >= IT_GEAR_FIRST && old < ITEM_DEFS)
        c->items[old]++;
    c->items[item]--;
    c->gear[slot] = item;
    game_toast(g, "Equipado: %s", ITEMS[item].name);
    g->hero_dirty = 1;
}
'''
    s = s[:a] + count_fn + s[b:]
    s = s.replace("/* abas: tudo, armas, consumíveis, materiais, missão */","/* abas: tudo, armas, consumíveis, materiais, missão, equipamentos */")
    s = s.replace("g->inv_tab = g->inv_cursor = 0;", "g->inv_tab = g->inv_cursor = g->inv_page = 0;")
    a = s.find("void inventory_update(Game *g")
    b = s.find("\n}", a) + 2
    if a < 0 or b < 2: raise SystemExit("inventory.c: inventory_update não encontrado")
    update = r'''
void inventory_update(Game *g, unsigned pressed, unsigned nav)
{
    const int cells = INV_PAGE_SIZE;
    int list[ITEM_DEFS];
    int total = inventory_list(g, g->inv_tab, list);
    int pages = (total + cells - 1) / cells;
    if (pages < 1) pages = 1;
    if (pressed & BTN_L1) { g->inv_tab = (g->inv_tab + INV_TABS - 1) % INV_TABS; g->inv_cursor = g->inv_page = 0; }
    if (pressed & BTN_R1) { g->inv_tab = (g->inv_tab + 1) % INV_TABS; g->inv_cursor = g->inv_page = 0; }
    if (pressed & BTN_L2) { g->inv_page = (g->inv_page + pages - 1) % pages; g->inv_cursor = 0; }
    if (pressed & BTN_R2) { g->inv_page = (g->inv_page + 1) % pages; g->inv_cursor = 0; }
    if (nav & BTN_LEFT) g->inv_cursor = (g->inv_cursor + cells - 1) % cells;
    if (nav & BTN_RIGHT) g->inv_cursor = (g->inv_cursor + 1) % cells;
    if (nav & BTN_UP) g->inv_cursor = (g->inv_cursor + cells - INV_COLS) % cells;
    if (nav & BTN_DOWN) g->inv_cursor = (g->inv_cursor + INV_COLS) % cells;
    if (pressed & BTN_CROSS) {
        int index = g->inv_page * cells + g->inv_cursor;
        if (index < total) {
            int item = list[index];
            if (item < WEAPON_COUNT || item >= IT_GEAR_FIRST)
                inventory_equip(g, item);
            else if (item == IT_POTION)
                combat_potion(g);
        }
    }
    if (pressed & (BTN_CIRCLE | BTN_START))
        g->mode = GAME_WORLD;
}
'''
    s = s[:a] + update + s[b:]
    return s
edit("src/inventory/inventory.c", inventory_source)

def shop_source(s):
    a = s.find("int shop_items(const Game *g, ShopItem *o)")
    b = s.find("\n\nstatic int pay", a)
    if a < 0 or b < 0: raise SystemExit("shop.c: shop_items não encontrado")
    fn = r'''
int shop_items(const Game *g, ShopItem *o)
{
    const Character *c = &g->slot[0].ch;
    int n = 0;
    switch (g->shop) {
    case SHOP_FORGE:
        for (int i = 0; i < WEAPON_COUNT; ++i) {
            if (c->owned & (1u << i)) o[n++] = (ShopItem){ITEM_EQUIP, i, 0};
            else if (WEAPONS[i].price) o[n++] = (ShopItem){ITEM_BUY, i, WEAPONS[i].price};
            else o[n++] = (ShopItem){ITEM_CRAFT, i, 0};
        }
        for (int i = IT_GEAR_FIRST; i < ITEM_DEFS; ++i) {
            if (c->items[i]) o[n++] = (ShopItem){ITEM_EQUIP, i, 0};
            else o[n++] = (ShopItem){ITEM_BUY, i, ITEMS[i].price};
        }
        break;
    case SHOP_MIRELA:
        o[n++] = (ShopItem){ITEM_POTION, 0, 15};
        for (int i = 0; i < MAT_COUNT; ++i) o[n++] = (ShopItem){ITEM_SELL, i, SELL_PRICE[i]};
        break;
    case SHOP_STABLE:
        /* Montaria continua sendo domada nos Grandes Campos. */
        break;
    default:
        break;
    }
    return n;
}
'''
    s = s[:a] + fn + s[b:]
    a = s.find("void shop_use(Game *g, const ShopItem *it)")
    b = s.find("\n\nvoid shop_update", a)
    if a < 0 or b < 0: raise SystemExit("shop.c: shop_use não encontrado")
    use = r'''
void shop_use(Game *g, const ShopItem *it)
{
    Character *c = &g->slot[0].ch;
    switch (it->kind) {
    case ITEM_EQUIP:
        inventory_equip(g, it->id);
        break;
    case ITEM_BUY:
        if (pay(g, it->price)) {
            if (it->id < WEAPON_COUNT) {
                c->owned |= 1u << it->id;
                c->weapon = it->id;
                game_toast(g, "Comprado: %s", WEAPONS[it->id].name);
            } else if (it->id >= IT_GEAR_FIRST && it->id < ITEM_DEFS) {
                c->items[it->id]++;
                game_toast(g, "Comprado: %s", ITEMS[it->id].name);
            }
        }
        break;
    case ITEM_CRAFT:
        for (int i = 0; i < MAT_COUNT; ++i)
            if (c->mats[i] < WEAPONS[it->id].mats[i]) {
                game_toast(g, "Faltam materiais");
                return;
            }
        for (int i = 0; i < MAT_COUNT; ++i) c->mats[i] -= WEAPONS[it->id].mats[i];
        c->owned |= 1u << it->id;
        c->weapon = it->id;
        game_toast(g, "Fabricado: %s", WEAPONS[it->id].name);
        quest_event(g, EV_CRAFT, 0);
        break;
    case ITEM_POTION:
        if (pay(g, it->price)) c->potions++;
        break;
    case ITEM_SELL:
        if (c->mats[it->id] > 0) { c->mats[it->id]--; c->coins += it->price; }
        break;
    case ITEM_HORSE:
        if (!c->horse && pay(g, it->price)) {
            c->horse = 1;
            game_toast(g, "Cavalo comprado! Círculo monta");
            quest_event(g, EV_BUY, 0);
        }
        break;
    default:
        if (c->hp < hero_max_hp(c) && pay(g, it->price)) c->hp = hero_max_hp(c);
        break;
    }
}
'''
    s = s[:a] + use + s[b:]
    s = s.replace("    int n = shop_items(g, items);\\n    if (nav & BTN_UP)",
                  "    int n = shop_items(g, items);\\n"
                  "    if (n <= 0) { if (pressed & (BTN_CIRCLE | BTN_START)) g->mode = GAME_WORLD; return; }\\n"
                  "    if (nav & BTN_UP)")
    return s
edit("src/inventory/shop.c", shop_source)

# ---------------------------------------------------------------------
# 4) Magia pelas mãos e loot real ao derrotar criaturas.
# ---------------------------------------------------------------------
def combat_source(s):
    foe_type_pos = s.find("FoeDef")
    foe_struct_start = s.rfind("typedef struct", 0, foe_type_pos)
    foe_names_start = s.find("const char *const FOE_NAMES[FOE_TYPES]", foe_type_pos)
    foe_names_end = s.find(";", foe_names_start) + 1
    if min(foe_struct_start, foe_names_start) < 0 or foe_names_end <= foe_names_start:
        raise SystemExit("FoeDef: tabela de monstros não encontrada")
    foe_defs = """typedef struct {
    int hp, atk, xp, coins, mat, reach;
    float speed;
    int drop_lo, drop_hi, drop_chance;
} FoeDef;
static const FoeDef FOES[FOE_TYPES] = {
    {18, 8, 12, 4, MAT_GEL, 14, 30, 0, 14, 24},
    {30, 13, 22, 7, MAT_LEATHER, 16, 56, 15, 29, 35},
    {40, 15, 28, 12, MAT_IRON, 18, 42, 30, 44, 42},
    {48, 17, 35, 15, MAT_IRON, 18, 34, 60, 74, 48},
    {200, 26, 200, 100, MAT_IRON, 30, 40, 90, 104, 100},
    {54, 16, 38, 14, MAT_LEATHER, 20, 42, 15, 44, 32},
    {62, 18, 46, 18, MAT_LEATHER, 22, 46, 15, 59, 35},
    {112, 23, 105, 48, MAT_IRON, 29, 26, 75, 89, 62},
    {58, 17, 48, 20, MAT_LEATHER, 20, 44, 30, 59, 46},
    {52, 20, 65, 26, MAT_GEL, 24, 30, 45, 74, 52},
    {145, 25, 120, 48, MAT_IRON, 26, 23, 75, 99, 72},
    {92, 24, 105, 38, MAT_GEL, 22, 49, 60, 89, 66},
    {460, 40, 600, 280, MAT_IRON, 36, 42, 90, 104, 100},
};
const char *const FOE_NAMES[FOE_TYPES] = {
    "Gosma", "Lobo", "Goblin", "Esqueleto", "Chefe goblin",
    "Javali", "Cervo", "Ogro",
    "Saqueador", "Xamã", "Golem", "Espectro", "Guardião da Cripta"
};"""
    s = s[:foe_struct_start] + foe_defs + s[foe_names_end:]
    s = s.replace("if (m->foes[i].type == FOE_CHIEF && g->chief_dead)", 
                  "if ((m->foes[i].type == FOE_CHIEF && g->chief_dead) ||\n"
                  "            (m->foes[i].type == FOE_DUNGEON_BOSS && g->dungeon_boss_dead))")
    old = '''    c->coins += d->coins;
    c->mats[d->mat] += f->type == FOE_CHIEF ? 5 : 1;
    game_toast(g, "+%d XP  +%d moedas  +%s", d->xp, d->coins, MAT_NAMES[d->mat]);'''
    new = '''    c->coins += d->coins;
    game_toast(g, "+%d XP  +%d moedas. O saque caiu no chão!", d->xp, d->coins);
    int material = IT_IRON + d->mat;
    world_drop_item(g, material, (f->type == FOE_CHIEF || f->type == FOE_DUNGEON_BOSS) ? 5 : 1, f->x + 9, f->y);
    if (rand() % 100 < d->drop_chance) {
        int item;
        if (rand() % 100 < 18)
            item = 1 + rand() % (WEAPON_COUNT - 1);
        else
            item = IT_GEAR_FIRST + d->drop_lo + rand() % (d->drop_hi - d->drop_lo + 1);
        world_drop_item(g, item, 1, f->x + 17, f->y + 2);
    }
    if ((f->type == FOE_CHIEF || f->type == FOE_DUNGEON_BOSS) && rand() % 100 < 65)
        world_drop_item(g, IT_POTION, 1, f->x - 12, f->y + 3);'''
    s = once(s, old, new, "loot no chão ao derrotar monstros")
    s = once(s,
             "    if (f->type == FOE_CHIEF)\n"
             "        g->chief_dead = 1;",
             "    if (f->type == FOE_CHIEF) g->chief_dead = 1;\n"
             "    if (f->type == FOE_DUNGEON_BOSS) g->dungeon_boss_dead = 1;",
             "morte permanente do chefe da dungeon")
    s = s.replace("f->type == FOE_CHIEF)", "(f->type == FOE_CHIEF || f->type == FOE_DUNGEON_BOSS))")
    # There are two relevant chief-only conditions in the spawn/respawn rules.
    s = s.replace("f->type == FOE_CHIEF)\n                continue;", "(f->type == FOE_CHIEF || f->type == FOE_DUNGEON_BOSS))\n                continue;")
    # Bosses and golems have a heavier attack footprint.
    s = s.replace("f->type == FOE_CHIEF ? 10 : 0", "(f->type == FOE_CHIEF || f->type == FOE_DUNGEON_BOSS) ? 10 : 0")
    s = s.replace("f->type == FOE_CHIEF ? 20 : 11", "(f->type == FOE_CHIEF || f->type == FOE_DUNGEON_BOSS) ? 20 : 11")

    # Hand magic: this does not inspect the equipped weapon.
    anchor = "void combat_heal(Game *g)"
    magic = r'''
void combat_magic(Game *g)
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

'''
    s = once(s, anchor, magic + anchor, "magia lançada pelas mãos")
    old_heal = '''    if (c->cls != CLASS_MAGE && c->cls != CLASS_CLERIC) {
        game_toast(g, "Só Mago e Clérigo curam com L1");
        return;
    }
    if (c->mp < 10) {'''
    new_heal = '''    if (c->mp < 10) {'''
    s = once(s, old_heal, new_heal, "cura sem restrição de classe")
    s = s.replace("    if (g->attack_cd > 0) g->attack_cd--;", 
                  "    if (g->attack_cd > 0) g->attack_cd--;\n"
                  "    if (g->magic_cd > 0) g->magic_cd--;")
    return s
edit("src/combat/combat.c", combat_source)

# ---------------------------------------------------------------------
# 5) Acampamentos e Cripta dentro do mundo contínuo já existente.
# ---------------------------------------------------------------------
def map_data_source(s):
    # Insert props made from existing original scenery sprites: tents, fires,
    # barrels and the ancient altar/pillars form readable locations.
    m = re.search(r"static const MapProp PROPS\[\] = \{(.*?)\};", s, re.S)
    if not m: raise SystemExit("maps_data.c: PROPS não encontrado")
    extra_props = (
        ", {OBJ_STALL, 96, 4, 3, 2}, {OBJ_GLOW, 102, 5, 1, 1}, "
        "{OBJ_BARREL, 106, 9, 1, 1}, {OBJ_HAY, 108, 4, 2, 1}, "
        "{OBJ_STALL, 176, 7, 3, 2}, {OBJ_GLOW, 182, 8, 1, 1}, "
        "{OBJ_BARREL, 188, 12, 1, 1}, {OBJ_HAY, 184, 15, 2, 1}, "
        "{OBJ_PILLAR, 31, 8, 1, 1}, {OBJ_PILLAR, 47, 8, 1, 1}, "
        "{OBJ_ALTAR, 38, 13, 2, 2}, {OBJ_PILLAR_BROKEN, 30, 16, 1, 1}"
    )
    s = s[:m.end()-2] + extra_props + s[m.end()-2:]
    fm = re.search(r"static const MapFoe WFOES\[\] = \{(.*?)\};", s, re.S)
    if not fm: raise SystemExit("maps_data.c: WFOES não encontrado")
    add = (
        ", {FOE_GOBLIN, 94, 9}, {FOE_GOBLIN, 109, 8}, "
        "{FOE_SHAMAN, 112, 12}, {FOE_RAIDER, 100, 13}, {FOE_GOBLIN, 101, 15}, "
        "{FOE_RAIDER, 174, 12}, {FOE_GOBLIN, 184, 18}, "
        "{FOE_WOLF, 188, 10}, {FOE_SHAMAN, 178, 15}, "
        "{FOE_SKELETON, 31, 7}, {FOE_WRAITH, 35, 10}, {FOE_SKELETON, 42, 11}, "
        "{FOE_GOLEM, 33, 15}, {FOE_WRAITH, 45, 16}, {FOE_SKELETON, 38, 18}, "
        "{FOE_DUNGEON_BOSS, 40, 13}"
    )
    s = s[:fm.end()-2] + add + s[fm.end()-2:]
    body = re.search(r"static const MapFoe WFOES\[\] = \{(.*?)\};", s, re.S).group(1)
    foe_count = len(re.findall(r"\{FOE_", body))
    s = re.sub(r"WFOES,\s*\d+};", f"WFOES, {foe_count}}};", s, count=1)
    new_region = """const MapRegion REGIONS[MAP_COUNT] = {
        {74, 48, 125, 95, "Vila de Brumavale", 1, 0},
        {132, 48, 191, 95, "Bosque das Brumas", 0, 1},
        {0, 46, 56, 95, "Pedralva", 1, 0},
        {0, 0, 56, 38, "Colinas Cinzentas", 0, 1},
        {60, 0, 191, 35, "Grandes Campos", 0, 0},
        {92, 3, 114, 16, "Acampamento Goblin", 0, 1},
        {172, 3, 191, 19, "Acampamento dos Saqueadores", 0, 1},
        {30, 6, 48, 20, "Cripta dos Antigos", 0, 1}
    };"""
    s, region_hits = re.subn(r"const MapRegion REGIONS\[MAP_COUNT\]\s*=\s*\{.*?\};", new_region, s, count=1, flags=re.S)
    if region_hits != 1: raise SystemExit("REGIONS: definição não encontrada")
    return s
edit("src/world/maps_data.c", map_data_source)

def map_source(s):
    a = s.find("int region_at(int tx, int ty)")
    b = s.find("\n}", a) + 2
    if a < 0 or b < 2: raise SystemExit("map.c: region_at não encontrado")
    fn = r'''
int region_at(int tx, int ty)
{
    if (tx >= 92 && tx <= 114 && ty >= 3 && ty <= 16) return MAP_GOBLIN_CAMP;
    if (tx >= 172 && tx <= 191 && ty >= 3 && ty <= 19) return MAP_BANDIT_CAMP;
    if (tx >= 30 && tx <= 48 && ty >= 6 && ty <= 20) return MAP_DUNGEON;
    for (int i = 0; i < MAP_COUNT - 3; ++i)
        if (tx >= REGIONS[i].x0 && tx <= REGIONS[i].x1 && ty >= REGIONS[i].y0 && ty <= REGIONS[i].y1)
            return i;
    return -1;
}'''
    return s[:a] + fn + s[b:]
edit("src/world/map.c", map_source)

# ---------------------------------------------------------------------
# 6) Visual: loincloth by default, armor pixels when each slot is equipped.
# ---------------------------------------------------------------------
def compose_source(s):
    s = s.replace('#include "aethel/compose.h"', '#include "aethel/compose.h"\n#include "aethel/game.h"\nstatic void hero_gear_pixels(uint32_t *cell, const Character *c, int frame);', 1)
    anchor = "/* NPCs: 2 por linha, 4 direções cada */"
    visual = r'''
/* Roupa inicial simples e pequenas camadas de equipamento. Os sprites
   continuam com a silhueta original; cada espaço equipado ganha pixels próprios. */
static void hero_gear_pixels(uint32_t *cell, const Character *c, int frame)
{
    const uint32_t cloth = 0x80a44830;
    for (int y = 22; y <= 24; ++y)
        for (int x = 10; x <= 14; ++x)
            if ((x + y + frame) % 4 != 0) cell[y * HERO_TEX + x] = cloth;

    static const uint32_t colors[5] = {0x807c7770,0x806d7f91,0x809f7444,0x805b6a83,0x80904e62};
    for (int slot = 0; slot < GEAR_COUNT; ++slot) {
        int id = c->gear[slot];
        if (id < IT_GEAR_FIRST || id >= ITEM_DEFS) continue;
        unsigned color = colors[ITEMS[id].rarity > 4 ? 4 : ITEMS[id].rarity];
        if (slot == GEAR_HEAD) {
            for (int y=2; y<=7; ++y) for (int x=8; x<=15; ++x) cell[y*HERO_TEX+x]=color;
        } else if (slot == GEAR_CHEST) {
            for (int y=11; y<=20; ++y) for (int x=7; x<=16; ++x) cell[y*HERO_TEX+x]=color;
        } else if (slot == GEAR_LEGS) {
            for (int y=22; y<=28; ++y) for (int x=7; x<=16; ++x) cell[y*HERO_TEX+x]=color;
        } else if (slot == GEAR_HANDS) {
            for (int y=17; y<=22; ++y) {
                for (int x=2; x<=6; ++x) cell[y*HERO_TEX+x]=color;
                for (int x=17; x<=21; ++x) cell[y*HERO_TEX+x]=color;
            }
        } else if (slot == GEAR_FEET) {
            for (int y=28; y<=31; ++y) {
                for (int x=5; x<=10; ++x) cell[y*HERO_TEX+x]=color;
                for (int x=14; x<=19; ++x) cell[y*HERO_TEX+x]=color;
            }
        } else if (slot == GEAR_RING || slot == GEAR_AMULET) {
            cell[19*HERO_TEX+12]=0x80f3d36b;
        }
    }
}

'''
    s = once(s, anchor, visual + anchor, "camadas visuais de roupa e armadura")
    # Classes legadas tinham túnicas e calças pintadas na própria paleta. Sem
    # equipamento, todas essas cores viram pele; só a tanga inicial permanece.
    naked = """    for (int role = 12; role < ROLE_COUNT; ++role)
        colors[role] = colors[ROLE_SKIN + ((role - 12) % 3)];
"""
    s = once(s, "    memset(dst, 0, HERO_TEX * HERO_TEX * sizeof *dst);",
             naked + "    memset(dst, 0, HERO_TEX * HERO_TEX * sizeof *dst);",
             "remover roupa de classe do personagem inicial")
    old = '''            frame(cell, HERO_TEX, RACE_RECIPE[c->race][recipe_dir[d]], 2, colors, bob[f] + small, d == 2);
        }
}'''
    new = '''            frame(cell, HERO_TEX, RACE_RECIPE[c->race][recipe_dir[d]], 2, colors, bob[f] + small, d == 2);
            hero_gear_pixels(cell, c, f);
        }
}'''
    s = once(s, old, new, "aplicar equipamento no sprite")
    return s
edit("src/characters/compose.c", compose_source)

# ---------------------------------------------------------------------
# 7) Renderização dos monstros novos, drops visíveis, inventário e ferreiro.
# ---------------------------------------------------------------------
def render_source(s):
    sprite_matches = list(re.finditer(
        r"((?:static\s+)?(?:const\s+)?int\s+\w+\s*\[\s*FOE_TYPES\s*\]\s*=\s*\{)([^}]*)(\};)",
        s, re.S
    ))
    sprite_match = next((m for m in sprite_matches
                         if "SPR_SLIME0" in m.group(2) and "SPR_CHIEF0" in m.group(2)), None)
    if not sprite_match:
        raise SystemExit("render.c: tabela de sprites de FOE_TYPES não encontrada")
    old_sprites = sprite_match.group(2)
    new_sprites = old_sprites.rstrip() + ", SPR_GOBLIN0, SPR_SKELETON0, SPR_CHIEF0, SPR_SKELETON0, SPR_CHIEF0"
    s = s[:sprite_match.start(2)] + new_sprites + s[sprite_match.end(2):]

    tint_re = re.compile(r"uint32_t\s+tint\s*=\s*[^;]*f->hurt[^;]*;", re.S)
    tint = tint_re.search(s)
    if not tint:
        raise SystemExit("render.c: expressão de cor dos monstros não encontrada")
    new_tint = """uint32_t tint = f->hurt ? 0xff6060 :
        (f->state == FS_WINDUP && (f->timer / 4) % 2) ? 0xffa040 :
        f->type == FOE_SHAMAN ? 0x8d9dff : f->type == FOE_GOLEM ? 0xa9b29a :
        f->type == FOE_WRAITH ? 0xb8e8ff : f->type == FOE_DUNGEON_BOSS ? 0xd58cff :
        f->type == FOE_RAIDER ? 0xd9a16b : 0xffffff;"""
    s = s[:tint.start()] + new_tint + s[tint.end():]
    s = s.replace("f->type == FOE_CHIEF ? OBJ_SHADOW_L : OBJ_SHADOW_S",
                  "(f->type == FOE_CHIEF || f->type == FOE_GOLEM || f->type == FOE_DUNGEON_BOSS) ? OBJ_SHADOW_L : OBJ_SHADOW_S")

    draw = r'''
static void drop_draw_all(const Scene *s)
{
    for (int i = 0; i < MAX_DROPS; ++i) {
        const GroundDrop *d = &s->g->drops[i];
        if (!d->active || d->item < 0 || d->item >= ITEM_DEFS) continue;
        const ObjRect *r = &FOE_RECTS[ITEMS[d->item].icon];
        int bob = (int)((s->g->frame / 8 + (unsigned)i) % 3);
        shadow(s, OBJ_SHADOW_S, d->x, d->y);
        gfx_sprite(TEX_FOES, r->x, r->y, r->w, r->h,
                   sx_of(s, d->x - r->w/2), sy_of(s, d->y - r->h + 1 - bob),
                   S, 0xffffff, 128);
        ui_object(OBJ_SPARK, sx_of(s, d->x + 5), sy_of(s, d->y - r->h - 5 - bob), S, 128);
    }
}
'''
    anchor = "/* 0 = dia, até 64 = noite fechada (ciclo de 6 minutos) */"
    if anchor not in s:
        raise SystemExit("render.c: marcador de atmosfera não encontrado")
    s = once(s, anchor, draw + "\n" + anchor, "renderização dos drops no chão")
    m = re.search(r"foe_draw\(([^,]+),\s*[^;]+\);", s)
    if not m:
        raise SystemExit("render.c: chamada de foe_draw não encontrada")
    scene_expr = m.group(1).strip()
    m2 = re.search(r"atmosphere\([^;]+\);", s)
    if not m2:
        raise SystemExit("render.c: chamada de atmosphere não encontrada")
    if "drop_draw_all(" not in s:
        s = s[:m2.start()] + f"drop_draw_all({scene_expr});\n    " + s[m2.start():]
    return s

edit("src/graphics/render.c", render_source)

def hud_source(s):
    s = s.replace('CLASSES[c->cls].name', 'hero_build_name(c)')
    s = s.replace('CLASSES[c->cls].desc', '"Seu estilo de combate vem das armas e armaduras que equipar."')
    # Sheet summary labels.
    s = s.replace('"%s %s - Nível %d", RACE_NAMES[c->race], hero_build_name(c), c->level',
                  '"%s - Estilo: %s - Nível %d", RACE_NAMES[c->race], hero_build_name(c), c->level')
    s = s.replace('"%s %s - Nível %d", RACE_NAMES[c->race], CLASSES[c->cls].name, c->level',
                  '"%s - Estilo: %s - Nível %d", RACE_NAMES[c->race], hero_build_name(c), c->level')
    # Replace the inventory renderer in full.
    a = s.find("void render_inventory(const Game *g)")
    if a < 0: raise SystemExit("hud.c: render_inventory não encontrado")
    b = s.find("\n}", a) + 2
    if b < 2: raise SystemExit("hud.c: fim de render_inventory não encontrado")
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
    char line[120];
    gfx_fill(0, 0, w, h, 0x100818, 64);
    ui_panel(16, 16, w - 32, h - 32);
    text_plain(36, 30, 2, 0x9a3a18, "Inventário");
    snprintf(line, sizeof line, "$ %d", c->coins);
    text_plain(w - 40 - text_width(line, 2), 30, 2, 0x9a6a00, line);
    for (int i = 0; i < INV_TABS; ++i) {
        int x = 196 + i * 70;
        gfx_fill(x, 68, 66, 26, i == g->inv_tab ? 0xa65e2a : 0xdfbd80, 128);
        text_plain(x + (66 - text_width(tabs[i], 1)) / 2, 72, 1, i == g->inv_tab ? UI_CREAM : UI_INK, tabs[i]);
    }
    slot_box(36, 68, 144, 0);
    ui_hero(60, 78, 4, (g->frame / 70) % 4 == 3 ? DIR_LEFT : (int)((g->frame / 70) % 4), 0);
    slot_box(36, 218, 42, 0);
    icon(ITEMS[c->weapon].icon, 41, 223, 2);
    text_plain(88, 228, 1, UI_INK, ITEMS[c->weapon].name);
    for (int i = 0; i < GEAR_COUNT; ++i) {
        int y = 254 + i * 21;
        gfx_fill(36, y, 144, 18, 0xd8b878, 96);
        text_plain(42, y + 1, 1, UI_MUTED, gear[i]);
        if (c->gear[i] >= IT_GEAR_FIRST && c->gear[i] < ITEM_DEFS)
            text_plain(100, y + 1, 1, UI_INK, ITEMS[c->gear[i]].name);
        else
            text_plain(148, y + 1, 1, UI_MUTED, "-");
    }
    int start = g->inv_page * INV_PAGE_SIZE;
    for (int i = 0; i < INV_PAGE_SIZE; ++i) {
        int x = 196 + (i % INV_COLS) * 49, y = 104 + (i / INV_COLS) * 48;
        slot_box(x, y, 44, i == g->inv_cursor);
        int index = start + i;
        if (index >= n) continue;
        int item = list[index];
        icon(ITEMS[item].icon, x + 6, y + 6, 2);
        int equipped = item < WEAPON_COUNT ? item == c->weapon :
            (item >= IT_GEAR_FIRST && item < ITEM_DEFS && c->gear[ITEMS[item].gear_slot] == item);
        if (equipped) text_draw(x + 4, y + 3, 1, UI_GOLD, "E");
        else if (item_count(g, item) > 1) {
            snprintf(line, sizeof line, "%d", item_count(g, item));
            text_draw(x + 34 - text_width(line, 1), y + 27, 1, 0xffffff, line);
        }
    }
    gfx_fill(196, 300, 400, 2, 0xa65e2a, 128);
    int selected = start + g->inv_cursor;
    if (selected < n) {
        int item = list[selected];
        text_plain(198, 309, 1, 0x9a3a18, ITEMS[item].name);
        text_plain(198, 329, 1, UI_INK, ITEMS[item].desc);
        if (item >= IT_GEAR_FIRST && item < ITEM_DEFS) {
            snprintf(line, sizeof line, "ATQ +%d   DEF +%d   MAG +%d   Raridade %d",
                     ITEMS[item].atk, ITEMS[item].defense, ITEMS[item].magic, ITEMS[item].rarity + 1);
            text_plain(198, 349, 1, UI_INK, line);
            text_plain(198, 369, 1, UI_MUTED, "X: equipar / trocar");
        } else if (item < WEAPON_COUNT) {
            snprintf(line, sizeof line, "Ataque %d   Alcance %d", WEAPONS[item].atk, WEAPONS[item].range);
            text_plain(198, 349, 1, UI_INK, line);
            text_plain(198, 369, 1, UI_MUTED, "X: equipar");
        } else {
            text_plain(198, 349, 1, UI_MUTED, "X: usar (quando disponível)");
        }
    } else {
        text_plain(198, 309, 1, UI_MUTED, "Espaço vazio");
    }
    snprintf(line, sizeof line, "Página %d/%d   Itens %d   Q/E abas   U/O páginas",
             g->inv_page + 1, pages, n);
    text_plain(198, 390, 1, UI_MUTED, line);
    if (g->toasts[0].timer > 0)
        text_plain(198, 410, 1, 0x9a3a18, g->toasts[0].text);
}
'''
    s = s[:a] + inv + s[b:]
    shop = r'''
static void shop_screen(const Game *g)
{
    static const char *const titles[4] = {"Forja do Bram", "Loja da Mirela", "Estábulo da Nara", "Fazenda do Otto"};
    const Character *c = &g->slot[0].ch;
    ShopItem items[SHOP_MAX];
    int n = shop_items(g, items), w = gfx_screen_w(), h = gfx_screen_h();
    int pages = (n + SHOP_ROWS - 1) / SHOP_ROWS;
    int page = g->menu / SHOP_ROWS;
    if (page >= pages) page = pages - 1;
    if (page < 0) page = 0;
    int first = page * SHOP_ROWS;
    char line[120], action[72];
    ui_panel(24, 20, w - 48, h - 40);
    text_plain(48, 36, 2, 0x9a3a18, titles[g->shop]);
    snprintf(line, sizeof line, "Moedas %d  Poções %d  Ferro %d  Couro %d  Gel %d",
             c->coins, c->potions, c->mats[0], c->mats[1], c->mats[2]);
    text_plain(48, 76, 1, UI_INK, line);
    for (int row = 0; row < SHOP_ROWS; ++row) {
        int i = first + row;
        if (i >= n) break;
        const ShopItem *it = &items[i];
        int y = 104 + row * 26;
        if (i == g->menu) gfx_fill(44, y - 4, w - 88, 24, 0xe8c070, 128);
        action[0] = '\0';
        if (it->kind == ITEM_EQUIP || it->kind == ITEM_BUY || it->kind == ITEM_CRAFT) {
            if (it->id < WEAPON_COUNT) {
                const Weapon *wp = &WEAPONS[it->id];
                text_plain(52, y, 1, UI_INK, wp->name);
                snprintf(line, sizeof line, "ATQ %d", wp->atk);
                text_plain(250, y, 1, UI_INK, line);
                if (it->kind == ITEM_EQUIP)
                    snprintf(action, sizeof action, "%s", c->weapon == it->id ? "em uso" : "equipar");
                else if (it->kind == ITEM_BUY)
                    snprintf(action, sizeof action, "comprar $%d", it->price);
                else
                    snprintf(action, sizeof action, "fabricar %dF %dC %dG", wp->mats[0], wp->mats[1], wp->mats[2]);
            } else if (it->id >= IT_GEAR_FIRST && it->id < ITEM_DEFS) {
                const ItemDef *gear = &ITEMS[it->id];
                text_plain(52, y, 1, UI_INK, gear->name);
                snprintf(line, sizeof line, "ATQ %d  DEF %d  MAG %d", gear->atk, gear->defense, gear->magic);
                text_plain(250, y, 1, UI_INK, line);
                int equipped = c->gear[gear->gear_slot] == it->id;
                if (it->kind == ITEM_EQUIP)
                    snprintf(action, sizeof action, "%s", equipped ? "em uso" : "equipar");
                else
                    snprintf(action, sizeof action, "comprar $%d", it->price);
            }
            text_plain(440, y, 1, UI_INK, action);
            continue;
        }
        switch (it->kind) {
        case ITEM_POTION: snprintf(line, sizeof line, "Poção   $%d", it->price); break;
        case ITEM_SELL:
            snprintf(line, sizeof line, "Vender %s +$%d (você tem %d)",
                     MAT_NAMES[it->id], it->price, c->mats[it->id]);
            break;
        case ITEM_HORSE: snprintf(line, sizeof line, c->horse ? "Cavalo (já é seu)" : "Cavalo  $%d", it->price); break;
        default: snprintf(line, sizeof line, "Pão fresco (cura tudo)  $%d", it->price); break;
        }
        text_plain(52, y, 1, UI_INK, line);
    }
    snprintf(line, sizeof line, "X: escolher   Página %d/%d   Círculo: sair", page + 1, pages);
    text_plain(48, h - 50, 1, UI_MUTED, line);
}
'''
    s, shop_hits = re.subn(r"static void shop_screen\(const Game \*g\)\s*\{.*?\n\}", shop, s, count=1, flags=re.S)
    if shop_hits != 1: raise SystemExit("shop_screen: função original não encontrada")
    return s
edit("src/interface/hud.c", hud_source)

# ---------------------------------------------------------------------
# 8) Remover escolha de classe da tela inicial; mostrar build por gear.
# ---------------------------------------------------------------------
def screens_source(s):
    # Hide any legacy class selector in the creator and replace its description.
    s, _ = re.subn(r"option\s*\(\s*CF_CLASS\s*,[^;]*\);",
                   'option(CF_CLASS, g, "Estilo", "Definido pelos equipamentos", 0);',
                   s, count=1, flags=re.S)
    s = re.sub(r"const\s+ClassDef\s*\*\s*k\s*=\s*&CLASSES\[c->cls\]\s*;",
               "/* sem classe fixa */", s)
    s = s.replace("k->name", '"Aventureiro"')
    s = s.replace("k->desc", '"Seu estilo nasce das armas e equipamentos que você escolher."')
    s = s.replace("k->weapons", '"Punhos e magia pelas mãos"')
    s = s.replace('CLASSES[c->cls].name', '"Aventureiro"')
    s = s.replace('CLASSES[c->cls].desc', '"Seu estilo nasce dos equipamentos."')
    s = s.replace('CLASSES[c->cls].weapons', '"Punhos"')
    s = s.replace("Armas: %s", "Começa desarmado, só de tanguinha.")
    return s

edit("src/interface/screens.c", screens_source)

# ---------------------------------------------------------------------
# 9) Adapta testes para o fluxo sem classe e valida a base do novo sistema.
# ---------------------------------------------------------------------
def tests_source(s):
    s = s.replace("CHECK(c->stat[ST_INT] == CLASSES[CLASS_MAGE].base[ST_INT] + RACE_BONUS[RACE_ELF][ST_INT] + 6);",
                  "CHECK(c->stat[ST_INT] == CLASSES[CLASS_MAGE].base[ST_INT] + RACE_BONUS[RACE_ELF][ST_INT]);")
    s = s.replace("CHECK(c->skill_points == 2);", "CHECK(c->skill_points == 4);")
    s = s.replace("lv.level == 3 && lv.xp == 5 && lv.skill_points == 2",
                  "lv.level == 3 && lv.xp == 5 && lv.skill_points == 4")
    s = s.replace("lv.stat[ST_INT] == ch[CLASS_MAGE].stat[ST_INT] + 6",
                  "lv.stat[ST_INT] == ch[CLASS_MAGE].stat[ST_INT]")
    s = s.replace("h->cls == CLASS_ROGUE", "h->cls == CLASS_WARRIOR")
    s = s.replace("g.slot[0].body.speed == CLASSES[CLASS_ROGUE].speed",
                  "fabsf(g.slot[0].body.speed - hero_move_speed(h)) < 0.01f")
    s = s.replace("CHECK(lv.level == 3 && lv.xp == 5 && lv.skill_points == 2);",
                  "CHECK(lv.level == 3 && lv.xp == 5 && lv.skill_points == 4);")
    s = s.replace("CHECK(lv.stat[ST_INT] == ch[CLASS_MAGE].stat[ST_INT] + 6);",
                  "CHECK(lv.stat[ST_INT] == ch[CLASS_MAGE].stat[ST_INT]);")
    s = s.replace("h->cls == CLASS_ROGUE", "h->cls == CLASS_WARRIOR")
    s = s.replace("CHECK(h->cls == CLASS_WARRIOR);", "CHECK(h->cls == CLASS_WARRIOR); /* paleta visual; classe não é escolhida */")
    s = s.replace("CHECK(g.slot[0].body.speed == CLASSES[CLASS_ROGUE].speed);",
                  "CHECK(fabsf(g.slot[0].body.speed - hero_move_speed(h)) < 0.01f);")
    s = s.replace("CHECK(fabsf(g.slot[0].body.speed - CLASSES[CLASS_ROGUE].speed) < 0.01f);",
                  "CHECK(fabsf(g.slot[0].body.speed - hero_move_speed(h)) < 0.01f);")
    s = s.replace("CHECK(shop_items(&g, items) == WEAPON_COUNT);",
                  "CHECK(shop_items(&g, items) == WEAPON_COUNT + IT_GEAR_COUNT);")
    # Existing inventory test now has one additional tab and a larger grid.
    if "void test_v10_equipment_and_drops" not in s:
        s += r'''

static void test_v10_equipment_and_drops(void)
{
    Game g;
    game_init(&g);
    Character *c = &g.slot[0].ch;
    hero_create_base(c);
    g.has_hero = 1;
    g.mode = GAME_WORLD;
    g.map = MAP_VILLAGE;
    g.slot[0].body.x = 200.0f;
    g.slot[0].body.y = 200.0f;
    CHECK(c->weapon == 0);
    CHECK(c->gear[GEAR_HEAD] == 0 && c->gear[GEAR_CHEST] == 0);
    CHECK(c->gear[GEAR_LEGS] == 0 && c->gear[GEAR_FEET] == 0);
    CHECK(IT_GEAR_COUNT >= 100);
    int armor = IT_GEAR_FIRST + GEAR_CHEST * 15 + 12;
    c->items[armor] = 1;
    int old_def = hero_defense(c);
    inventory_equip(&g, armor);
    CHECK(c->gear[GEAR_CHEST] == armor);
    CHECK(c->items[armor] == 0);
    CHECK(hero_defense(c) > old_def);
    int drop_item = IT_GEAR_FIRST + GEAR_HEAD * 15 + 10;
    world_drop_item(&g, drop_item, 1, c->gear[0] ? g.slot[0].body.x : 120.0f, g.slot[0].body.y);
    g.drops[0].x = g.slot[0].body.x;
    g.drops[0].y = g.slot[0].body.y;
    PadState pads[PAD_COUNT] = {0};
    pads[0].pressed = BTN_CROSS;
    pads[0].held = BTN_CROSS;
    game_update(&g, pads, 1280, 720, 1.0f / 60.0f);
    CHECK(item_count(&g, drop_item) == 1);
    CHECK(hero_magic_attack(c) > c->stat[ST_INT]);
}
'''
        # Invoke from the existing test runner.
        m = re.search(r"(int main\(void\)\s*\{)", s)
        if not m: raise SystemExit("test_logic.c: main não encontrado")
        s = s[:m.start()] + "static void test_v10_equipment_and_drops(void);\n\n" + s[m.start():]
        m = re.search(r"(int main\(void\)\s*\{)", s)
        s = s[:m.end()] + "\n    test_v10_equipment_and_drops();" + s[m.end():]
    return s
edit("tests/test_logic.c", tests_source)

# Update legacy HUD/creation descriptions where they still claim fixed classes.
for rel in ["src/interface/hud.c"]:
    s = read(rel)
    s = s.replace('"L1 cura."', '"Q/L1: magia pelas mãos   U/L2: cura."')
    s = s.replace('"L1: cura"', '"Q/L1: magia pelas mãos"')
    write(rel, s)

# Documentation in the Windows package.
readme = root / "README-WINDOWS.txt"
if readme.is_file():
    r = readme.read_text(encoding="utf-8")
    r += "\n\nAETHEL v1.0.0 - progressão sem classes, 105 peças novas de equipamento,\n"
    r += "loot físico no chão, ferreiro com armaduras, acampamentos de monstros,\n"
    r += "Cripta dos Antigos e magia lançada diretamente pelas mãos.\n"
    r += "Controles: Q/L1 lança magia; U/L2 cura; X/clique coleta drops; R1 abre inventário;\n"
    r += "L2/R2 (U/O no teclado) mudam a página do inventário.\n"
    readme.write_text(r, encoding="utf-8", newline="\n")

print("AETHEL v1.0.0 RPG overhaul aplicado: personagem sem classe/armadura, 105 equipamentos, loot no chão, ferreiro expandido, magia pelas mãos, acampamentos, Cripta e inventário 8x4 paginado.")
