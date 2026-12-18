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
- A imagem só é enviada no recurso visual opcional, com consentimento.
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
