#!/usr/bin/env python3
"""Fix SDL transparency and PS2 alpha conversion in the native Windows port."""
from pathlib import Path
import sys


def replace_once(source: str, old: str, new: str, label: str) -> str:
    count = source.count(old)
    if count == 1:
        return source.replace(old, new, 1)
    if count == 0 and new in source:
        return source
    raise SystemExit(f"Patch abortado: trecho {label!r} esperado uma vez, encontrado {count}.")


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("Uso: fix_windows_sprite_render.py <pasta-do-port>")
    root = Path(sys.argv[1])
    source_path = root / "src" / "graphics" / "gfx_sdl.c"
    if not source_path.is_file():
        raise SystemExit(f"Não encontrei o backend SDL: {source_path}")

    source = source_path.read_text(encoding="utf-8")
    source = replace_once(
        source,
        "    if (t->texture) SDL_SetTextureScaleMode(t->texture, SDL_ScaleModeNearest);\n",
        "    if (t->texture) {\n"
        "        SDL_SetTextureScaleMode(t->texture, SDL_ScaleModeNearest);\n"
        "        /* Preserve pixels transparentes dos sprites; SDL inicia em BLENDMODE_NONE. */\n"
        "        SDL_SetTextureBlendMode(t->texture, SDL_BLENDMODE_BLEND);\n"
        "    }\n",
        "modo de mistura das texturas",
    )

    old_upload = (
        "void gfx_upload(TextureId id, const uint32_t *rgba)\n"
        "{\n"
        "    if (id < 0 || id >= TEX_COUNT || !textures[id].texture || !rgba) return;\n"
        "    SDL_UpdateTexture(textures[id].texture, NULL, rgba,\n"
        "                      textures[id].w * (int)sizeof(uint32_t));\n"
        "}\n"
    )
    new_upload = (
        "void gfx_upload(TextureId id, const uint32_t *rgba)\n"
        "{\n"
        "    if (id < 0 || id >= TEX_COUNT || !textures[id].texture || !rgba) return;\n"
        "    /* Sprites compostos usam alpha PS2 (0..128; 128 = opaco),\n"
        "       mas SDL usa alpha 0..255. Mantenha os bytes RGBA e converta alpha. */\n"
        "    size_t count = (size_t)textures[id].w * (size_t)textures[id].h;\n"
        "    Uint32 *converted = (Uint32 *)malloc(count * sizeof(Uint32));\n"
        "    if (!converted) return;\n"
        "    for (size_t i = 0; i < count; ++i) {\n"
        "        Uint32 pixel = (Uint32)rgba[i];\n"
        "        unsigned alpha = (pixel >> 24) & 0xFFu;\n"
        "        if (alpha <= 128u) alpha = (alpha * 255u + 64u) / 128u;\n"
        "        converted[i] = (pixel & 0x00FFFFFFu) | ((Uint32)alpha << 24);\n"
        "    }\n"
        "    SDL_UpdateTexture(textures[id].texture, NULL, converted,\n"
        "                      textures[id].w * (int)sizeof(Uint32));\n"
        "    free(converted);\n"
        "}\n"
    )
    source = replace_once(source, old_upload, new_upload, "conversão de alpha PS2 para SDL")
    source_path.write_text(source, encoding="utf-8", newline="\n")
    print("Correção aplicada: blend transparente + alpha PS2 0..128 convertido para SDL 0..255.")


if __name__ == "__main__":
    main()
