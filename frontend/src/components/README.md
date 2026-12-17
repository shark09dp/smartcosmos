# frontend/src/components

## ui/ (design system)
Use **só** estes componentes e os tokens de cor (`bg-surface`, `text-ink`, `border-line`, `success|warning|danger|info|neutral`). Cor fixa quebra o modo vermelho.

| Arquivo | Componentes |
|---|---|
| `core.tsx` | `Button`, `ButtonLink`, `Field`, `Input`/`Select`/`Textarea`, `Card`, `PageHeader`, `StatusBadge`, `Banner`, `KpiCard`, `ProgressBar`, `Skeleton`/`SkeletonCard`, `EmptyState` (com ação e link para ajuda), `ErrorState`, `cn` |
| `data.tsx` | `Tabs`, `DataTable` |
| `overlays.tsx` | `Modal` e `SlideOverDrawer` sobre `<dialog>` nativo, `UiProviders`, `useToast`, `useConfirm` |
| `index.ts` | exporta tudo |

## shell/
`AppShell`, `Sidebar` (itens vêm dos manifestos em `modules/`), `CommandPalette` (⌘K), `PublicShell` (telas sem login), `AdminGate`, `nav.ts`.

## help/
`HelpDrawer` (F1 / Ctrl+/ / `openHelp()`), `HelpBlocks` (renderiza os blocos dos guias), `useGuides` (guias da rota e aba atuais).
