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

### BL-007 — Ajuda: tours e "pergunte ao manual" ✅ (2026-12-18)
- [x] Tour de primeiro uso (6 passos, uma vez por navegador; "Refazer o tour" na página Ajuda).
- [x] "Perguntar ao manual": o navegador escolhe os 3 guias mais ligados à pergunta e a IA (tarefa `help_answer`) responde só com eles. Conta na cota de IA.
- [x] Métrica de guias abertos (`help_guide_views`, só o id do guia) e ranking em Admin › Sistema.
- [ ] Tour com destaque na própria tela (spotlight nos botões), se o tour em janela não bastar.

### BL-008 — Backup local
- [ ] Rodar `pg_dump` diário do `cosmos_db` para uma pasta fora do repositório, com retenção de 7 dias.
- [ ] Copiar os originais do volume `cosmos_storage` (fotos), que só passa a existir na Fase 3.

### BL-009 — Proteger a `main` no GitHub ✅ (2026-12-17)
- [x] `main` exige PR com os checks `backend`, `frontend` e `docker` verdes e a branch atualizada.
- [x] Push direto e force-push bloqueados, inclusive para o admin.
- Sem exigência de aprovação, porque o projeto tem uma pessoa só.

### BL-010 — Ficha de campo em PDF pelo servidor ✅ (2026-12-18)
- [x] `GET /sessions/{id}/field-sheet.pdf` (ReportLab, BSD) e o botão "Baixar PDF" na ficha.
- [ ] Tutoriais em PDF pelo servidor (hoje continuam pelo "Imprimir" do navegador).

### BL-011 — Melhorias do calendário e do planejador ✅ (2026-12-18, menos o e-mail)
- [x] Lembretes de eventos: aviso no sino do topo (beat a cada 15 min) e notificação do navegador com a aba aberta.
- [ ] Lembrete por e-mail: falta configurar SMTP (e decidir o provedor).
- [x] Mapa da faixa de totalidade/anel dos eclipses solares (cálculo nosso, Terra esférica; largura conferida com 2026 e 2027).
- [ ] Faixa do eclipse com o achatamento da Terra e os limites da penumbra (visibilidade da fase parcial).
- [x] Alvo personalizado (RA/Dec digitados), também no plate solving.
- [ ] Mais alvos no catálogo embutido.
- [x] "Copiloto da noite" (tarefa `session_advice`), só com os fatos do plano, sem coordenadas.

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
- [x] Retenção dos originais (`retention_days_raw`, só com empilhamento pronto), com aviso e link para baixar antes. (2026-12-18)
- [x] Upload retomável em partes de 8 MB (24 h para continuar). (2026-12-18)
- [x] Empilhar várias noites (cada uma com a própria calibração) e flat-darks. (2026-12-18)
- [x] Drizzle 2x (Bayer drizzle) e redução de estrelas no tratamento. (2026-12-18)
- [ ] Drizzle mais rápido (hoje ~20 s por frame de 18 MP, em Python/numpy).
- [x] Debayer Malvar-He-Cutler (menos cor falsa que o bilinear) e correção cosmética de pixels quentes. (2026-12-18)
- [x] Plate solving com dica (alvo, cabeçalho FITS ou kit) e calibração de cor fotométrica pelo Gaia (VizieR II/374). (2026-12-18)
- [ ] Plate solving às cegas (sem alvo nem escala) e sem internet (catálogo local).
- [x] Análise da imagem empilhada, recomendação de tratamento e explicação pela IA. Novos passos: deconvolução, HDR, contraste local e SCNR. (2026-12-18)
- [ ] Prévia do tratamento mais rápida para imagens muito grandes (cache do empilhamento reduzido).

### BL-014 — Lua, planetas e edição por IA (2026-12-30)
- [x] Empilhamento e tratamento próprios da Lua, conferência prévia e comparação com a melhor foto. (2026-12-30)
- [ ] Validar o método da Lua com RAW, fases crescentes e outros telescópios.
- [x] Empilhamento planetário a partir de vídeo (SER, AVI, MP4, MOV). (2026-12-30)
- [ ] Validar o planetário com vídeos reais (até agora só vídeo sintético).
- [x] Mosaico da Lua. (2026-12-30)
- [x] IA que avalia a foto e modo criativo separado e marcado (D-012). (2026-12-30)
- [ ] Testar o fundo por IA e a limpeza da paisagem com chave paga (na gratuita os modelos de imagem não têm cota).

## Ideias pós-MVP
- Migração de armazenamento para S3/R2.
- Cobrança (Stripe).
- Clubes/organizações com chave de IA própria.
- Tiles deep-zoom.
