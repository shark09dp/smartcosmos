# SmartCosmos — Registro de Decisões

Decisões de arquitetura e de licenciamento já tomadas. Cada entrada diz o que foi decidido e por quê.

## D-001 — Modo de licenciamento: `personal` agora, `commercial` no lançamento (2026-12-16)
- Hoje o SmartCosmos é **de uso pessoal**, sem outros usuários e sem cobrança.
- Por isso podemos usar componentes de **uso não comercial**:
  - modelos de IA do GraXpert (CC BY-NC-SA 4.0);
  - pacote `bm3d` (Tampere University, uso não comercial).
- Tudo que só é permitido em uso pessoal fica atrás da variável `LICENSE_MODE=personal|commercial`.
- Em `commercial`, esses componentes ficam indisponíveis em tempo de execução e o CI barra a build se eles estiverem presentes.
- Antes de abrir para outros usuários, siga o backlog **BL-001** em [BACKLOG.md](BACKLOG.md).

## D-002 — Provedor de IA configurável pelo admin, chave do sistema (2026-12-16)
- Há **uma chave por provedor, do sistema**, cadastrada pelo superadmin em `/admin/ai`.
- **Não há BYOK** (cada usuário trazer a própria chave). Motivos:
  - os Commercial Terms da Anthropic (A.1) permitem usar a chave da empresa para atender os próprios usuários;
  - os termos do Gemini definem a API como "not for consumer use";
  - as cotas por plano dependem de a conta de IA ser do sistema.
- Provedores suportados: **Gemini** e **Claude**.
  - Agora: Gemini no plano gratuito, para validação pessoal.
  - Futuro: Claude com chave profissional.
- O modelo de dados já prevê uma chave por organização (clube) no futuro. Isso não está ativo.

## D-003 — Idade mínima de 18 anos (2026-12-16)
- Os termos de uso exigem 18 anos ou mais, e o cadastro pede confirmação disso.
- Motivo: os termos do Gemini proíbem apps "directed towards or likely to be accessed by individuals under the age of 18".

## D-004 — Fontes de dados astronômicos (2026-12-16)
- **Chuvas de meteoros: IMO.** O uso comercial é permitido com estas condições:
  - crédito "Source: International Meteor Organization (IMO) – www.imo.net", com link e ano da edição;
  - sem logo e sem sugerir endosso;
  - valores calculados por nós aparecem marcados como nossos;
  - sem exportação em massa nem API pública do dataset.
- **Eclipses solares:** tabela NASA/Espenak, com o crédito "Eclipse Predictions by Fred Espenak, NASA/GSFC". Sem logo da NASA.
- **Eclipses lunares, fases da Lua, oposições e conjunções:** calculados por nós com `skyfield` e efemérides JPL.
- O Copiloto de IA nunca atribui informação diretamente à NASA.
- Os dados do IAU MDC não são usados, porque não têm termos de uso publicados.

## D-005 — Clima e geocoding (2026-12-16)
- **Clima:** MET Norway (api.met.no), gratuito com atribuição. Funciona em uso pessoal e comercial, então não haverá migração. Os termos devem ser conferidos antes da Fase 2.
- **Geocoding:** base local GeoNames (CC BY 4.0), sem chamadas externas. O Nominatim público não será usado.

## D-006 — Privacidade nos prompts de IA (2026-12-16)
- O prompt recebe apenas métricas e EXIF **sem GPS e sem número de série**.
- A imagem só é enviada no recurso visual opcional, com consentimento. **(Revisto pela D-012: o clique no recurso basta.)**
- Agora o Gemini gratuito é aceitável, porque os dados enviados são só os do próprio dono. No plano gratuito, o Google pode usar os dados para treinamento e revisão humana.
- Para outros usuários, é obrigatório usar plano pago (ver **BL-002**).

## D-007 — Eclipses solares calculados por nós, não copiados da NASA (2026-12-17)
- Muda a D-004: os eclipses solares também são **calculados pelo SmartCosmos** a partir das efemérides JPL DE421, pelo eixo da sombra da Lua (gama e cone da umbra).
- O cálculo foi conferido com o catálogo NASA/Espenak para 2026–2030: mesmas datas e tipos, horário a menos de 1 minuto e gama igual até a terceira casa. Está coberto por teste automático.
- Com isso, nenhum dado da NASA é exibido, e o crédito "Eclipse Predictions by Fred Espenak" deixa de ser necessário. A página `/creditos` lista o JPL (DE421) e o Skyfield.
- Ganho para o usuário: as **circunstâncias locais** (visível ou não, horários, % do Sol coberto) são calculadas para o local dele.

## D-008 — Previsão do tempo e cidades: detalhes de uso (2026-12-17)
- **MET Norway:**
  - endpoint Locationforecast 2.0 "complete";
  - coordenadas arredondadas a 2 casas (~1 km), o que também protege o ponto exato;
  - cache no Redis até o `Expires` da resposta (mínimo 10 min, máximo 2 h);
  - User-Agent configurável em `MET_USER_AGENT`. Os termos pedem um contato; o padrão não tem contato e você deve preencher o seu no `.env`.
- **GeoNames:**
  - arquivo `cities1000` (cidades com 1.000 habitantes ou mais, ~170 mil), carregado uma vez pelo worker;
  - a busca é feita no nosso banco: o texto digitado nunca sai do servidor;
  - o fuso de coordenadas soltas (GPS) vem da cidade mais próxima.
- **IMO:** usamos só os parâmetros das 14 chuvas anuais (radiante, ZHR, longitude solar do pico, velocidade), com crédito em cada evento e em `/creditos`. A data do pico é calculada por nós a cada ano pela longitude solar. Não há exportação em massa.

## D-009 — Processamento de imagens: bibliotecas e escolhas técnicas (2026-12-18)
- **Bibliotecas aprovadas**, só na imagem dos workers:
  - astropy, sep, astroalign, rawpy (LibRaw, LGPL), scipy, scikit-image, opencv-python-headless, Pillow, tifffile e onnxruntime;
  - PyWavelets (MIT), dependência do denoise por wavelet do scikit-image.
  - A API continua leve.
- **Componentes não comerciais**, só com `LICENSE_MODE=personal`:
  - bm3d e bm4d;
  - modelos de IA do GraXpert (CC BY-NC-SA 4.0).
  - Os modelos não vêm no repositório nem na imagem: o dono os coloca em `models/`.
  - O código que usa os modelos é nosso: o contrato de entrada e saída foi implementado a partir do código-fonte público, sem copiar o programa.
- **Upload** em corpo bruto (streaming direto para o disco), sem multipart, para evitar uma dependência a mais e não segurar arquivos grandes na memória.
- **Arquivos** servidos por link assinado de curta duração, preso ao dono, para que `<img>` e downloads funcionem sem expor o token de acesso.
- **Integração:**
  - os frames alinhados vão para um cubo float16 em disco e são integrados por blocos de linhas, o que limita a memória;
  - a rejeição usa mediana e MAD, porque com poucos frames o sigma-clipping por média e desvio não consegue rejeitar o satélite;
  - o ganho de ruído é medido pela diferença entre pixels vizinhos, que não se confunde com o gradiente do céu.

## D-010 — Tratamento inteligente, astrometria e melhorias do BL-007/010/011/013 (2026-12-18)
- **Quem decide o tratamento:** regras determinísticas (`services/treatment_advisor.py`) a partir das medidas da imagem empilhada. A IA (tarefa `treatment_advice`) só explica os problemas e os valores escolhidos; não muda parâmetro. Regra 12 do CLAUDE.md.
- **Base de conhecimento** (`services/treatment_knowledge.py`): resumo nosso, com as nossas palavras, das fontes listadas em `FONTES`: documentação e artigo do Siril (Richard et al. 2024), Cardiel et al. 2021 (Gaia RGB), Fruchter & Hook 2002 (drizzle), Richardson 1972 e Lucy 1974 (deconvolução) e guias de defeitos comuns (wiki do r/astrophotography, BAA, Sky at Night). Vai no prompt só o trecho dos problemas detectados. Não há busca na web em tempo real: o conteúdo é revisado e versionado no repositório.
- **Plate solving e PCC:** só as coordenadas do centro da foto (e o raio) vão ao VizieR, catálogo II/374 (fotometria RGB sintética de estrelas Gaia, Cardiel et al. 2021). Foto, local e nomes de arquivo nunca saem. Sem internet ou sem solução, a cor cai para a calibração pelas estrelas. Créditos da ESA/Gaia e do CDS/VizieR em `/creditos`.
- **Empilhamento:** debayer Malvar-He-Cutler (implementação nossa do artigo de 2004), correção cosmética antes do alinhamento, flat-darks, drizzle 2x (Bayer drizzle, gota quadrada com `pixfrac`) e várias noites com calibração por noite.
- **Retenção dos originais:** só em sessão com empilhamento pronto; o frame vira `archived`, a cota volta e um aviso vai para o sino.
- **Notificações:** no app (sino) e no navegador. E-mail fica para quando houver SMTP (BL-011).
- **Faixa do eclipse:** cálculo nosso a partir das efemérides DE421 (Terra esférica); o mapa usa os continentes da Natural Earth (domínio público). Marcado como aproximado na tela.
- **Copiloto da noite e Pergunte ao manual:** seguem a D-006. O Copiloto recebe só o plano (sem coordenadas nem nome do local). O manual recebe só a pergunta e o texto público dos guias.
- **ReportLab** (BSD, com Pillow e charset-normalizer) entra no `requirements.txt` da API para a ficha de campo em PDF. Aprovado no pedido de 2026-12-18 ("implemente todas essas melhorias").

## D-011 — Lua com método próprio e garantia de qualidade (2026-12-30)
- **Três métodos:** Lua (alinha pela superfície), céu profundo (estrelas) e melhor foto (sem empilhar). O sistema sugere pelo alvo e pela imagem; a pessoa pode trocar. Planetas ficam em "melhor foto" até haver fotos reais para validar um método próprio.
- **Nunca pior que a foto sozinha:** o empilhamento só é recomendado se reduzir o ruído de forma mensurável sem perder detalhe demais e se uma parte razoável das fotos alinhar. Senão, a base do tratamento é a melhor foto, com o motivo na tela.
- **Exposições diferentes da Lua não se misturam**, e flats estourados são ignorados com aviso.
- **O tratamento continua por algoritmo, sem IA que gera imagem:** ela pode inventar crateras e estrelas. Qualquer uso futuro de edição por IA será separado do resultado real e marcado (BL-014).
- **Gemini gratuito:** relatório e tratamento com `gemini-helium`; tarefas simples com `gemini-3.5-flash-lite`. O teste de modelos envia só um texto mínimo.

## D-012 — Foto enviada à IA, avaliação visual e modo criativo (2026-12-30)
- **Decisão do dono (2026-12-30):** as fotos podem ser enviadas ao Google. Revê a parte da D-006 que exigia consentimento à parte. A tela avisa, e só o clique em "Avaliar com IA" ou na limpeza do modo criativo envia a foto.
- **O que continua proibido enviar:** GPS, local, número de série e nome de arquivo. A foto é reduzida e regravada sem EXIF.
- **Avaliação visual (`photo_review`):** a IA vê a foto e sugere valores. Só entram ajustes que existem no preset, dentro da faixa e com passo máximo, e só com o clique da pessoa. Quem trata é o algoritmo. É uma exceção à regra "a IA só reescreve fatos", e o texto sai marcado como gerado por IA.
- **Modo criativo (`creative_image`):** separado do tratamento. A IA nunca redesenha o astro: gera só o fundo, ou edita só as áreas marcadas; se mudar o resto, a edição é recusada.
- **Custo:** imagem só com chave paga. Cada uma é registrada com o preço do modelo e conta no teto mensal.
- **Plano gratuito:** o Google pode usar o que é enviado. Aceito só para as fotos do dono; para outras pessoas, plano pago (BL-002).
- **Vídeo planetário e mosaico:** implementação nossa, sem dependência nova. O planetário foi validado só com vídeo sintético (BL-014). Revê a D-011, que deixava planetas em "melhor foto".
