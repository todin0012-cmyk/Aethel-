# AETHEL PS2

Projeto de RPG de aventura em desenvolvimento para PlayStation 2.

## Versão-base

- Base recebida: AETHEL v0.3
- Plataforma-alvo: PlayStation 2
- Linguagem principal: C
- Build: PS2SDK / Makefile
- Artefato esperado: `.ELF`

## Estrutura esperada

O pacote-fonte deve preservar as pastas originais do projeto, incluindo:

- `src/` — código-fonte
- `include/` — cabeçalhos
- `assets/` — recursos gráficos e outros assets
- `tools/` — ferramentas de desenvolvimento
- `tests/` — testes
- `Makefile` — compilação
- `.github/workflows/` — automação de build, se existente
- `README.md` e licença

## Como enviar a versão-base

Envie o arquivo ZIP original do projeto para a raiz deste repositório usando **Add file → Upload files**. Não extraia nem reorganize o conteúdo antes do envio. Depois do upload, confirme em um commit.

**Importante:** mantenha uma cópia local do ZIP original. As próximas alterações devem partir de uma versão identificada e testada, sem sobrescrever a base estável.

## Fluxo de desenvolvimento

1. Registrar a versão-base.
2. Inspecionar o código e executar os testes.
3. Desenvolver mudanças em branches separadas.
4. Compilar o ELF para PS2.
5. Testar no emulador e, quando possível, no console real.
6. Registrar cada versão e seus resultados.

Nenhuma funcionalidade é considerada concluída apenas por compilar: precisa de teste funcional.
