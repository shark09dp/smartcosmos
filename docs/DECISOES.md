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
