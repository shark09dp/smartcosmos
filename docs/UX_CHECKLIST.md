# Checklist de UX por tela

Legenda:
- ✅ verificado no código
- 👁 conferir na tela (visual ou celular)
- — não se aplica

Critérios:
- **Vazio:** mensagem e próxima ação.
- **Carregando:** skeleton.
- **Erro:** aviso em português.
- **Sucesso:** toast.
- **Ajuda:** F1 abre o guia da tela.
- **Vermelho:** o modo vermelho cobre a tela toda.
- **Celular:** gavetas em tela cheia e tabelas com rolagem própria.

| Tela | Vazio | Carregando | Erro | Sucesso | Ajuda | Vermelho | Celular |
|---|---|---|---|---|---|---|---|
| Entrar / Cadastro | — | ✅ botão ocupado | ✅ | ✅ | — | ✅ | 👁 |
| Início | ✅ checklist de primeiros passos | ✅ | ✅ | — | ✅ | ✅ | 👁 |
| Equipamentos (4 abas de itens) | ✅ "Cadastrar primeira câmera…" | ✅ | ✅ | ✅ | ✅ por aba | ✅ | 👁 |
| Kits | ✅ explica o que é um kit | ✅ | ✅ | ✅ | ✅ | ✅ | 👁 |
| Calculadora | — | — | ✅ validação de campos | — | ✅ | ✅ | 👁 |
| Minha conta | — | ✅ | ✅ | — | ✅ | ✅ | 👁 |
| Admin › Usuários / Planos | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | 👁 |
| Admin › IA | ✅ "sem chave cadastrada" | ✅ | ✅ | ✅ teste de conexão | ✅ | ✅ | 👁 |
| Admin › Sistema | — | ✅ | ✅ | ✅ filas | ✅ | ✅ | 👁 |
| Calendário (mês e lista) | ✅ "nenhum evento com esses filtros" | ✅ + "calculando o ano…" | ✅ | ✅ gaveta do evento | ✅ | ✅ | 👁 |
| Planejador (noite e sessões) | ✅ "cadastre um local" / "nenhuma sessão" | ✅ | ✅ | ✅ salvar sessão | ✅ | ✅ | 👁 |
| Sessão e ficha de campo | — | ✅ | ✅ 404 em português | ✅ checklist e notas | ✅ | ✅ | 👁 |
| Locais | ✅ "cadastre seu primeiro local" | ✅ | ✅ | ✅ | ✅ | ✅ | 👁 |
| Tutoriais (lista e artigo) | ✅ | — | ✅ tutorial inexistente | — | ✅ | ✅ | 👁 |
| Ajuda (central e artigo) | ✅ busca sem resultado | — | — | — | — | ✅ | 👁 |

## Padrões
- **Tema escuro nativo.** O **modo vermelho** (tecla R ou botão flutuante) troca só os tokens de cor e fica salvo no navegador. Ele preserva a adaptação dos olhos ao escuro no campo.
- **Impressão:** `@media print` usa fundo branco, texto preto e esconde o menu. A ficha de campo e os tutoriais saem em A4 (margem de 12 mm, sem cortar blocos no meio).
- **Atalhos:**
  - ⌘K / Ctrl+K: paleta de comandos;
  - F1 ou Ctrl+/: ajuda;
  - R: modo vermelho;
  - Esc: fecha gavetas.
- **Confirmações** pelo `useConfirm` (nunca `confirm()`), com texto que diz o que vai acontecer.
- **Abas na URL** (`?tab=`): o F5 e o link direto voltam para a mesma aba.
