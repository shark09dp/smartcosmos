"""Base de conhecimento técnico do tratamento (contexto da IA) e montagem do prompt do "Assistente de tratamento".

A IA não navega: o conhecimento vem desta base, escrita a partir da documentação e de guias de referência
(lista em FONTES, também em docs/DECISOES.md D-010). Para cada problema medido, a IA recebe só o trecho daquele problema,
os números e os ajustes que o SmartCosmos já escolheu; ela explica, não decide (regra 12 do CLAUDE.md).
"""
import json

FONTES = [
    "Documentação do Siril (fluxo de processamento, extração de fundo, drizzle, calibração fotométrica): siril.readthedocs.io",
    "Siril: An Advanced Tool for Astronomical Image Processing (Richard et al., 2024), arXiv:2408.03346",
    "Cardiel et al. (2021), RGB photometric calibration of 213 million Gaia stars, VizieR II/374",
    "Fruchter & Hook (2002), Drizzle: a method for the linear reconstruction of undersampled images",
    "Richardson (1972) e Lucy (1974): deconvolução iterativa",
    "r/astrophotography wiki: Common Imaging Issues; BAA: Understanding image defects; Sky at Night: common mistakes",
]

# chave -> (o que é, como o tratamento corrige, como evitar na captura)
KNOWLEDGE: dict[str, dict[str, str]] = {
    "gradient": {
        "causa": "Brilho desigual do céu: poluição luminosa no horizonte, Lua, luz próxima. Cresce em direção a um lado ou canto e esconde o sinal fraco.",
        "tratamento": "Modelar o fundo com amostras só de céu (sem objeto) e subtrair, ainda com a imagem linear, antes da calibração de cor e do stretch. Polinômio de grau baixo não come objetos grandes; modelos de IA (GraXpert) lidam melhor com gradientes complexos. Força alta demais pode apagar nebulosidade tênue que ocupa o campo todo.",
        "captura": "Fotografar com o alvo alto no céu, longe do lado da cidade e sem Lua; filtro de poluição luminosa ajuda com lâmpadas de sódio.",
    },
    "vignetting": {
        "causa": "Escurecimento radial nos cantos, da óptica e de adaptadores estreitos. Também concentra poeira (rosquinhas escuras).",
        "tratamento": "Só os flats corrigem de verdade (dividem pela resposta real do sistema). A extração de fundo atenua o que sobra, mas não recupera sinal e pode deixar anéis.",
        "captura": "Fazer flats a cada sessão, sem mexer no foco nem na câmera: tela branca uniforme ou céu do crepúsculo, histograma em torno de 1/3 a 1/2.",
    },
    "color_cast": {
        "causa": "Céu com cor dominante: laranja do sódio, azul/verde do LED, balanço de branco da câmera.",
        "tratamento": "Neutralizar o fundo (céu cinza) e depois calibrar a cor das estrelas. A calibração fotométrica (PCC) compara cada estrela com o catálogo Gaia e é a mais fiel; a calibração pela média das estrelas é a alternativa sem plate solving.",
        "captura": "Fotografar em RAW (o balanço de branco não estraga os dados) e, em céu muito urbano, usar filtro de poluição luminosa.",
    },
    "green": {
        "causa": "Excesso de verde: matrizes Bayer têm dois pixels verdes e quase nenhum objeto do céu profundo é verde.",
        "tratamento": "SCNR (\"average neutral\"): o verde não passa da média de vermelho e azul. Força moderada; em nebulosas de oxigênio (OIII, azul-esverdeado) exagerar apaga cor real.",
        "captura": "Nada a fazer na captura: é comum em câmeras coloridas.",
    },
    "noise": {
        "causa": "Pouca integração total para o brilho do alvo; o ruído cai com a raiz do tempo total (4x mais tempo = metade do ruído).",
        "tratamento": "Redução de ruído depois do stretch, mais forte no fundo. Força alta demais deixa aparência de plástico e apaga detalhe fino; wavelet é rápida, BM3D e IA preservam melhor a textura mas demoram mais.",
        "captura": "Mais tempo total (várias noites somadas), céu mais escuro, temperatura mais baixa do sensor e ISO adequado da câmera (ISO de melhor faixa dinâmica).",
    },
    "soft_stars": {
        "causa": "Estrelas maiores que o necessário: foco, seeing (turbulência), acompanhamento ou óptica.",
        "tratamento": "Deconvolução (Richardson-Lucy) com a PSF medida nas estrelas, ainda linear e só onde há sinal. Exagero cria anéis escuros em volta das estrelas e granulado no fundo; precisa de boa relação sinal/ruído.",
        "captura": "Focar com máscara de Bahtinov a cada mudança de temperatura e conferir o foco durante a noite.",
    },
    "undersampled": {
        "causa": "Estrelas com menos de 2 pixels de FWHM: escala de pixel grande (focal curta). Estrelas ficam quadradas e cores falsas aparecem nas bordas.",
        "tratamento": "Drizzle 2x no empilhamento recupera resolução se houver dithering (pequenos deslocamentos entre frames) e muitos frames; aumenta o ruído por pixel. Deconvolução não ajuda neste caso.",
        "captura": "Fazer dithering entre exposições (mover poucos pixels a cada frame) ou deixar a montagem derivar levemente.",
    },
    "elongated": {
        "causa": "Estrelas ovais: falha de acompanhamento (alinhamento polar, vento, balanceamento), exposição longa demais para a montagem, ou coma e inclinação do sensor (só nos cantos).",
        "tratamento": "Não há correção perfeita; a redução de estrelas diminui o efeito visual. Frames muito ruins devem ficar fora do empilhamento.",
        "captura": "Exposições mais curtas, alinhamento polar melhor, montagem balanceada; se só nos cantos, ajustar o espaçamento do corretor.",
    },
    "many_stars": {
        "causa": "Campo cheio de estrelas (Via Láctea, focal curta) disputa a atenção com a nebulosa.",
        "tratamento": "Redução de estrelas por erosão só dentro da máscara de estrelas, depois do stretch. Moderada: exagero deixa estrelas com aspecto de buraco ou halos.",
        "captura": "Nada a fazer: é característica do campo.",
    },
    "saturated_cores": {
        "causa": "Núcleos estourados: o centro de galáxias e de nebulosas brilhantes (como M42) satura no sensor ou fica sem detalhe no stretch.",
        "tratamento": "Compressão de alcance dinâmico (HDR) depois do stretch traz de volta o detalhe do núcleo; se saturou já no sensor, não há o que recuperar.",
        "captura": "Para alvos com núcleo muito brilhante, fazer também uma série de exposições curtas e combinar.",
    },
    "black_clip": {
        "causa": "Pixels zerados no fundo: o dark ou bias subtraiu mais do que devia (temperatura ou ISO diferentes) ou o nível de preto da câmera é baixo.",
        "tratamento": "Dado perdido não volta; o fundo fica um pouco mais claro no stretch para não piorar.",
        "captura": "Darks com o mesmo ISO, exposição e temperatura dos lights; em câmeras astronômicas, aumentar o offset.",
    },
    "hot_pixels": {
        "causa": "Pixels quentes ou frios que sobreviveram ao empilhamento (sem darks ou sem dithering suficiente).",
        "tratamento": "Correção cosmética no empilhamento (troca o pixel isolado pela mediana dos vizinhos da mesma cor) ou darks; a rejeição por mediana ajuda mais com dithering.",
        "captura": "Darks na mesma temperatura e dithering entre frames.",
    },
    "faint_object": {
        "causa": "Objeto tênue com pouco sinal acima do céu.",
        "tratamento": "Stretch mais forte com o fundo num nível baixo, redução de ruído mais forte e contraste local leve; não forçar saturação (ruído colorido).",
        "captura": "Mais integração e céu mais escuro valem mais que qualquer tratamento.",
    },
}

TREATMENT_SYSTEM = (
    "Você é o Assistente de tratamento do SmartCosmos, especialista em astrofotografia, falando com um iniciante. "
    "Escreva em português do Brasil, claro e prático. Regras: (1) use SOMENTE os números medidos e os ajustes "
    "escolhidos que receber; não invente medidas, causas que os dados não mostram nem outros valores de ajuste; "
    "(2) use a base de conhecimento enviada para explicar causas e correções; (3) não cite marcas nem fontes externas. "
    "Estrutura: 1) O que a imagem tem (2 a 4 frases, do mais importante ao menos importante); 2) O que cada ajuste "
    "recomendado faz e por quê (uma linha por ajuste relevante); 3) Se o resultado não agradar, o que mexer primeiro e "
    "em que direção; 4) Duas ou três dicas para a próxima captura. No máximo 350 palavras, sem tabelas."
)


def build_prompt(analysis: dict, advice: dict, context: dict) -> str:
    """Fatos (sem local, sem nome de arquivo, sem imagem) + ajustes escolhidos + trechos da base para os problemas achados."""
    keys = [p["key"] for p in advice.get("problems", []) if p["key"] in KNOWLEDGE]
    payload = {
        "alvo": {k: context.get(k) for k in ("target_name", "target_kind") if context.get(k)},
        "medidas": {k: analysis.get(k) for k in ("width", "height", "channels", "background_snr", "gradient", "signal", "stars",
                                                 "color", "moon", "planet", "black_clip_pct", "hot_pixels_per_mp", "scale_arcsec", "fov_deg")},
        "empilhamento": {k: context.get(k) for k in ("frames", "integration_s", "calibration") if context.get(k) is not None},
        "plate_solving": (analysis.get("astrometry") or {}).get("summary"),
        "problemas_detectados": [{"chave": p["key"], "gravidade": p["severity"], "titulo": p["title"], "fato": p["fact"]} for p in advice.get("problems", [])],
        "ajustes_recomendados": {"preset": advice.get("preset"), "parametros": advice.get("params"), "motivos": advice.get("reasons")},
        "base_de_conhecimento": {k: KNOWLEDGE[k] for k in dict.fromkeys(keys)},
    }
    return (
        "Medidas da imagem empilhada e ajustes que o SmartCosmos recomendou (JSON). Explique para um iniciante.\n\n"
        + json.dumps(payload, ensure_ascii=False, indent=1, default=str)
    )
