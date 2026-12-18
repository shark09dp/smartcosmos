# frontend/src/modules

## Propósito
Cada módulo declara um manifesto (`manifest.ts`) com os itens de menu (rótulo, rota, ícone, só admin?) e os guias de ajuda. `registry.ts` junta todos; o menu lateral, a paleta ⌘K e a ajuda leem daqui.

| Módulo | Conteúdo |
|---|---|
| `core` | Início, Equipamentos, Minha conta, Ajuda; 5 guias |
| `ceu` | Calendário, Planejador, Locais, Tutoriais; 5 guias |
| `processar` | Processar fotos (sessões, frames, diagnóstico, empilhar, tratar, Copiloto IA); 4 guias |
| `admin` | Usuários, Planos, IA, Sistema; 3 guias |
