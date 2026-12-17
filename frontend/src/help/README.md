# frontend/src/help

## Propósito
Ajuda contextual. Cada módulo declara seus guias em `modules/<módulo>/help/`; aqui ficam os tipos e o registro.

| Arquivo | Responsabilidade |
|---|---|
| `types.ts` | `HelpGuide` (título, resumo, contextos `{route, tab?}`, blocos: texto, passos, dica, aviso, tabela) |
| `registry.ts` | junta os guias dos módulos; busca por contexto |
| `search.ts` | busca da central de ajuda |
| `events.ts` | `openHelp(slug?)` e `notifyUrlChange()` |

## Regra
Todo item de menu e toda aba precisam de pelo menos um guia. `npm run check:help` (no CI) falha se faltar.
