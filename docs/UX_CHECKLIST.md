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
| Ajuda (central e artigo) | ✅ busca sem resultado | — | — | — | — | ✅ | 👁 |

## Padrões
- **Tema escuro nativo.** O **modo vermelho** (tecla R ou botão flutuante) troca só os tokens de cor e fica salvo no navegador. Ele preserva a adaptação dos olhos ao escuro no campo.
- **Impressão:** `@media print` usa fundo branco, texto preto e esconde o menu. As fichas de campo (Fase 2) seguem esse padrão.
- **Atalhos:**
  - ⌘K / Ctrl+K: paleta de comandos;
  - F1 ou Ctrl+/: ajuda;
  - R: modo vermelho;
  - Esc: fecha gavetas.
- **Confirmações** pelo `useConfirm` (nunca `confirm()`), com texto que diz o que vai acontecer.
- **Abas na URL** (`?tab=`): o F5 e o link direto voltam para a mesma aba.
