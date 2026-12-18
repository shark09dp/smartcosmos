# SmartCosmos — Backlog

## 🔒 Obrigatório antes de liberar o software para outros usuários

### BL-001 — Desativar componentes de uso não comercial
Origem: [D-001](DECISOES.md). Os itens abaixo são permitidos hoje só porque o uso é pessoal.

| Componente | Licença | Onde é usado | Substituto em modo `commercial` |
|---|---|---|---|
| Modelos de IA do GraXpert (background, denoise, deconvolução: ONNX) | CC BY-NC-SA 4.0 | Worker: extração de gradiente e denoise por IA | Extração de fundo estatística (Background2D + RBF) e modelos próprios, se houver |
| `bm3d` (Tampere University) | Uso não comercial | Worker: denoise | Wavelet (`scikit-image`) e NLM (`OpenCV`) |

Checklist:
- [ ] Mudar `LICENSE_MODE=commercial` em produção.
- [ ] Confirmar que os presets "Auto-Cosmos" usam só métodos permitidos e que a qualidade continua aceitável.
- [ ] Remover os arquivos `.onnx` do GraXpert do volume de modelos e o `bm3d` da imagem do worker.
- [ ] Confirmar que o CI (`license-gate`) passa em modo `commercial`.
- [ ] Rever a página `/creditos`.

### BL-002 — IA com plano pago
Origem: [D-002](DECISOES.md) e [D-006](DECISOES.md).
- [ ] Cadastrar a chave profissional do Claude e torná-la o provedor padrão.
- [ ] Se o Gemini continuar ativo, só com faturamento habilitado (`paid_tier_confirmed=true`). Em modo `commercial`, o sistema exige isso.
- [ ] Revisar o teto de gasto mensal por provedor e o roteamento por plano.

### BL-003 — Jurídico
- [ ] Revisão por advogado dos termos de uso (18+, aviso de IA) e da política de privacidade (LGPD).
- [ ] Reler os termos atuais da Anthropic, do Gemini, da IMO, da NASA, da MET Norway e do GeoNames.

## Sugestões técnicas (da Fase 1)

### BL-004 — Isolamento também no banco (Postgres RLS)
Hoje o isolamento por `user_id` é feito no código, com teste. Antes de abrir para outras pessoas, a sugestão é:
- [ ] Ativar Row Level Security nas tabelas do usuário, com `SET LOCAL app.user_id` por requisição.
- [ ] Criar um papel de banco sem `BYPASSRLS` para a API.

### BL-005 — Limite de tentativas de login
- [ ] Bloquear por e-mail e IP no Redis (por exemplo, 5 erros em 15 min), com aviso claro na tela.
- [ ] Obrigatório antes de expor o app fora de `localhost`.

### BL-006 — Imagem científica do worker (Fase 3) ✅ (2026-12-18)
- [x] Criar uma imagem separada para `worker-light` e `worker-heavy` (`Dockerfile.worker`) com astropy, astroalign, sep, rawpy, scipy, scikit-image, opencv-python-headless, PyWavelets, Pillow, tifffile e onnxruntime. O photutils e o ccdproc não foram necessários: o SEP mede as estrelas e a calibração é feita no nosso código.
- [x] Manter a API leve, sem essas dependências.
- [x] Rodar o `license-gate` também na imagem do worker.

### BL-007 — Ajuda: tours e "pergunte ao manual"
- [ ] Tour guiado de primeiro uso (como no mestre_erp).
- [ ] Perguntas em linguagem natural sobre os guias, respondidas pela IA só com o texto dos guias.
- [ ] Medir quais guias são abertos, para melhorar os que ninguém acha.

### BL-008 — Backup local
- [ ] Rodar `pg_dump` diário do `cosmos_db` para uma pasta fora do repositório, com retenção de 7 dias.
- [ ] Copiar os originais do volume `cosmos_storage` (fotos), que só passa a existir na Fase 3.

### BL-009 — Proteger a `main` no GitHub ✅ (2026-12-17)
- [x] `main` exige PR com os checks `backend`, `frontend` e `docker` verdes e a branch atualizada.
- [x] Push direto e force-push bloqueados, inclusive para o admin.
- Sem exigência de aprovação, porque o projeto tem uma pessoa só.

### BL-010 — Ficha de campo em PDF pelo servidor
Hoje a ficha e os tutoriais saem pelo "Imprimir / Salvar como PDF" do navegador, com layout A4 no `@media print`.
- [ ] Gerar o PDF no backend (ReportLab), para enviar por e-mail ou baixar no celular sem a janela de impressão.

### BL-011 — Melhorias do calendário e do planejador
- [ ] Alertas de evento (e-mail ou notificação) para eventos marcados.
- [ ] Mapa da faixa de totalidade dos eclipses solares (hoje mostramos o ponto de máximo e as circunstâncias locais).
- [ ] Mais alvos no catálogo e alvo personalizado (RA/Dec digitados).
- [ ] "Copiloto da noite": a IA reescreve o resumo da noite em linguagem mais conversada, só com os fatos calculados.

### BL-012 — Catálogo e equipamentos (sugestões de 2026-12-18)
- [ ] Calculadora: montagem altazimutal GoTo (e smart telescopes) ainda conta como "sem acompanhamento" no NPF; tratar com limite pela rotação de campo.
- [ ] Ocular: tabela de aumento, campo real e pupila de saída por telescópio cadastrado.
- [ ] Kit com Barlow/redutor do inventário (hoje o fator vai no campo do telescópio).
- [ ] Smartphones: mais modelos (iPhone, Pixel) depois de conferir sensor e resolução do modo noturno; Unistellar Odyssey/Odyssey Pro (dados do sensor divergem entre fontes).
- [ ] Sugestão de item para o catálogo direto pela tela ("meu equipamento não está na lista").

### BL-013 — Processamento: próximos passos (sugestões de 2026-12-18)
- [x] Validar o adaptador do GraXpert com os modelos reais (2026-12-18). Modelos: extração de fundo 1.0.1 e denoise 3.0.2, baixados pelo GraXpert 3.0.2 oficial.
  - Denoise idêntico ao do GraXpert (diferença média de 0,00003).
  - Extração de fundo com correlação de 0,9985.
- [ ] Deixar a IA do GraXpert mais rápida. No worker só com CPU (2 threads), o denoise por IA levou ~110 s numa imagem de 900×600, então uma foto inteira de 18 MP levaria dezenas de minutos. Opções:
  - mais threads no `worker-heavy`;
  - prévia só em versão reduzida;
  - aviso de tempo estimado na tela;
  - GPU.
- [ ] Testar com RAW reais de várias câmeras (CR2 da T3i, CR3, NEF, ARW, DNG do Galaxy S25+, FITS do Seestar) e ajustar os limites do diagnóstico com sessões reais.
- [ ] Aplicar `retention_days_raw` do plano (apagar originais antigos, mantendo os resultados), com aviso antes.
- [ ] Upload retomável (arquivo grande que cai no meio recomeça do ponto onde parou).
- [ ] Empilhar sessões diferentes do mesmo alvo (várias noites) e flat-darks.
- [ ] Drizzle 2x para focais curtas e redução de estrelas no tratamento.
- [ ] Debayer melhor que o bilinear (VNG/AHD) e calibração de cor fotométrica (PCC, junto com plate solving).
- [ ] Prévia do tratamento mais rápida para imagens muito grandes (cache do empilhamento reduzido).

## Ideias pós-MVP
- Plate solving e PCC (calibração de cor fotométrica).
- Migração de armazenamento para S3/R2.
- Cobrança (Stripe).
- Clubes/organizações com chave de IA própria.
- Tiles deep-zoom.
