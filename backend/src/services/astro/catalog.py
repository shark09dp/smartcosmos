"""Catálogos fixos: alvos populares para astrofotografia e chuvas de meteoros anuais.

Coordenadas J2000 (catálogos públicos: Messier, NGC/IC). Tamanho aparente em minutos de arco (o maior eixo).
Chuvas de meteoros: parâmetros da lista de trabalho da International Meteor Organization (IMO), usados com o crédito
"Source: International Meteor Organization (IMO) – www.imo.net" (docs/DECISOES.md). O pico de cada ano é calculado pela
longitude solar (λ☉, J2000), que é o que se repete de ano a ano; a data muda um pouco.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Target:
    key: str
    name: str
    designation: str
    kind: str  # milky_way | nebula | galaxy | cluster | globular | planetary | dark_nebula | region
    ra_hours: float
    dec_deg: float
    magnitude: float | None
    size_arcmin: float
    difficulty: str  # iniciante | intermediario | avancado
    focal_min_mm: int
    focal_max_mm: int
    tip: str


TARGETS: tuple[Target, ...] = (
    Target("milky-way-core", "Núcleo da Via Láctea", "Sgr A*", "milky_way", 17.7611, -29.008, None, 1800, "iniciante", 12, 35,
           "O alvo nº 1 com tripé fixo. Melhor de março a outubro no hemisfério sul, em noite sem Lua."),
    Target("lmc", "Grande Nuvem de Magalhães", "LMC", "galaxy", 5.3928, -69.756, 0.9, 650, "iniciante", 24, 135,
           "Galáxia vizinha visível a olho nu do hemisfério sul. Fica bem com lente de 35 a 85 mm."),
    Target("smc", "Pequena Nuvem de Magalhães", "SMC", "galaxy", 0.8789, -72.83, 2.7, 320, "iniciante", 35, 200,
           "Ao lado do aglomerado 47 Tucanae: dá para pegar os dois no mesmo quadro."),
    Target("m42", "Nebulosa de Órion", "M42", "nebula", 5.5881, -5.391, 4.0, 85, "iniciante", 135, 1000,
           "Brilhante e fácil: aparece até em exposições curtas. Cuidado para não estourar o centro (faça também fotos curtas)."),
    Target("orion-belt", "Cinturão e Espada de Órion", "Órion", "region", 5.6, -1.5, None, 600, "iniciante", 35, 135,
           "Região ampla com M42, Cabeça de Cavalo e a Chama. Boa para lente de 50 a 85 mm com rastreador."),
    Target("carina", "Nebulosa de Carina", "NGC 3372", "nebula", 10.7522, -59.867, 1.0, 120, "iniciante", 85, 600,
           "Uma das nebulosas mais brilhantes do céu do sul, maior e mais forte que Órion."),
    Target("omega-centauri", "Omega Centauri", "NGC 5139", "globular", 13.4464, -47.479, 3.9, 36, "iniciante", 300, 1500,
           "O maior aglomerado globular da Via Láctea. Use exposições curtas para não estourar o centro."),
    Target("47-tucanae", "47 Tucanae", "NGC 104", "globular", 0.4014, -72.081, 4.1, 31, "iniciante", 300, 1500,
           "Aglomerado globular brilhante, sempre alto no céu do sul na primavera."),
    Target("m31", "Galáxia de Andrômeda", "M31", "galaxy", 0.7123, 41.269, 3.4, 190, "intermediario", 135, 600,
           "Fica baixa no horizonte norte para quem está no Brasil: escolha um local com o norte livre."),
    Target("m45", "Plêiades", "M45", "cluster", 3.79, 24.117, 1.6, 110, "iniciante", 135, 600,
           "Aglomerado brilhante; a nebulosidade azul só aparece com bastante tempo de integração."),
    Target("m8", "Nebulosa da Lagoa", "M8", "nebula", 18.0603, -24.38, 6.0, 90, "iniciante", 200, 1000,
           "Brilhante e perto do núcleo da Via Láctea. Junto da Trífida (M20) num quadro de 300 a 500 mm."),
    Target("m20", "Nebulosa Trífida", "M20", "nebula", 18.0397, -23.03, 6.3, 28, "intermediario", 400, 1500,
           "Mistura de nebulosa vermelha e azul. Fica a 1,5° da Lagoa."),
    Target("m16", "Nebulosa da Águia", "M16", "nebula", 18.3133, -13.82, 6.0, 35, "intermediario", 400, 1500,
           "Os Pilares da Criação ficam no centro: precisam de focal longa e bastante integração."),
    Target("m17", "Nebulosa Ômega (Cisne)", "M17", "nebula", 18.3406, -16.18, 6.0, 11, "intermediario", 600, 2000,
           "Pequena e brilhante; responde bem a filtros dual band."),
    Target("rho-ophiuchi", "Complexo de Rho Ophiuchi", "ρ Oph", "region", 16.4261, -23.44, None, 240, "avancado", 85, 300,
           "O campo mais colorido do céu (perto de Antares). Exige céu muito escuro e muitas horas de integração."),
    Target("m7", "Aglomerado de Ptolomeu", "M7", "cluster", 17.8975, -34.79, 3.3, 80, "iniciante", 135, 600,
           "Aglomerado aberto visível a olho nu, na cauda do Escorpião."),
    Target("m6", "Aglomerado da Borboleta", "M6", "cluster", 17.6722, -32.25, 4.2, 25, "iniciante", 300, 1000,
           "Fica a 4° de M7: os dois cabem num quadro de 135 a 200 mm."),
    Target("m22", "Aglomerado de Sagitário", "M22", "globular", 18.6067, -23.905, 5.1, 32, "iniciante", 400, 1500,
           "Um dos globulares mais brilhantes, alto no céu do Brasil no inverno."),
    Target("m4", "Aglomerado M4", "M4", "globular", 16.3931, -26.526, 5.6, 36, "intermediario", 400, 1500,
           "Ao lado de Antares; pode entrar no mesmo quadro de Rho Ophiuchi."),
    Target("jewel-box", "Caixinha de Joias", "NGC 4755", "cluster", 12.895, -60.37, 4.2, 10, "intermediario", 600, 2000,
           "Pequeno aglomerado de estrelas coloridas ao lado do Cruzeiro do Sul."),
    Target("southern-pleiades", "Plêiades do Sul", "IC 2602", "cluster", 10.7167, -64.40, 1.9, 50, "iniciante", 135, 600,
           "Aglomerado brilhante na região de Carina, sempre visível do sul do Brasil."),
    Target("coalsack", "Saco de Carvão e Cruzeiro do Sul", "Coalsack", "dark_nebula", 12.8333, -62.5, None, 420, "iniciante", 35, 135,
           "Nebulosa escura ao lado do Cruzeiro: precisa de céu escuro para o contraste aparecer."),
    Target("running-chicken", "Nebulosa da Galinha Correndo", "IC 2944", "nebula", 11.6389, -63.37, 4.5, 75, "avancado", 300, 1000,
           "Nebulosa de emissão fraca; vai muito melhor com filtro dual band e rastreamento."),
    Target("ngc-6188", "Dragões de Ara", "NGC 6188", "nebula", 16.6681, -48.65, None, 20, "avancado", 300, 1000,
           "Nebulosa fraca e dramática; pede filtro de banda estreita e várias horas."),
    Target("centaurus-a", "Centaurus A", "NGC 5128", "galaxy", 13.4244, -43.019, 6.8, 26, "intermediario", 600, 2000,
           "Galáxia com uma faixa de poeira marcante; ótima para o hemisfério sul."),
    Target("m83", "Cata-vento do Sul", "M83", "galaxy", 13.6169, -29.866, 7.5, 13, "intermediario", 800, 2500,
           "Galáxia espiral vista de frente; precisa de focal longa e boa integração."),
    Target("ngc-253", "Galáxia do Escultor", "NGC 253", "galaxy", 0.7925, -25.288, 7.1, 27, "intermediario", 600, 2000,
           "Galáxia grande e brilhante, alta no céu do Brasil na primavera."),
    Target("m104", "Galáxia do Sombreiro", "M104", "galaxy", 12.6664, -11.623, 8.0, 9, "intermediario", 1000, 3000,
           "Pequena: precisa de telescópio. A faixa de poeira aparece com bom foco e céu estável."),
    Target("m33", "Galáxia do Triângulo", "M33", "galaxy", 1.5642, 30.66, 5.7, 70, "avancado", 400, 1000,
           "Grande mas de brilho superficial baixo: céu escuro é essencial. Baixa no horizonte norte no Brasil."),
    Target("m51", "Galáxia do Rodamoinho", "M51", "galaxy", 13.4981, 47.195, 8.4, 11, "avancado", 1000, 3000,
           "Muito baixa para quem está no Brasil: só vale do Norte/Nordeste, com horizonte norte limpo."),
    Target("m27", "Nebulosa do Haltere", "M27", "planetary", 19.9933, 22.72, 7.5, 8, "intermediario", 800, 2500,
           "Nebulosa planetária brilhante; vai bem com filtro dual band."),
    Target("helix", "Nebulosa da Hélice", "NGC 7293", "planetary", 22.4939, -20.837, 7.6, 25, "avancado", 600, 2000,
           "Grande e fraca: pede céu escuro e filtro de banda estreita."),
    Target("rosette", "Nebulosa da Roseta", "NGC 2237", "nebula", 6.5625, 4.983, 9.0, 80, "intermediario", 300, 1000,
           "Grande nebulosa de emissão; com filtro dual band dá bom resultado mesmo com Lua."),
    Target("horsehead", "Cabeça de Cavalo e Chama", "IC 434 / NGC 2024", "nebula", 5.6831, -2.458, 7.3, 60, "avancado", 300, 1000,
           "Clássico difícil: a Cabeça de Cavalo só aparece com muita integração e céu escuro."),
)

TARGETS_BY_KEY = {t.key: t for t in TARGETS}


@dataclass(frozen=True)
class Shower:
    code: str  # código IMO
    name: str
    peak_solar_longitude: float  # λ☉ J2000
    start: tuple[int, int]  # (mês, dia) do início da atividade
    end: tuple[int, int]
    ra_deg: float  # radiante no pico
    dec_deg: float
    velocity_kms: int
    zhr: int
    parent: str
    major: bool


SHOWERS: tuple[Shower, ...] = (
    Shower("QUA", "Quadrântidas", 283.15, (12, 28), (1, 12), 230, 49, 41, 80, "asteroide 2003 EH1", True),
    Shower("ACE", "Alfa Centaurídeas", 319.2, (1, 31), (2, 20), 210, -59, 58, 6, "desconhecido", False),
    Shower("LYR", "Líridas", 32.32, (4, 14), (4, 30), 271, 34, 49, 18, "cometa C/1861 G1 (Thatcher)", False),
    Shower("ETA", "Eta Aquáridas", 45.5, (4, 19), (5, 28), 338, -1, 66, 50, "cometa 1P/Halley", True),
    Shower("SDA", "Delta Aquáridas do Sul", 127.0, (7, 12), (8, 23), 340, -16, 41, 25, "cometa 96P/Machholz (provável)", True),
    Shower("CAP", "Alfa Capricórnidas", 127.0, (7, 3), (8, 15), 307, -10, 23, 5, "cometa 169P/NEAT", False),
    Shower("PER", "Perseidas", 140.0, (7, 17), (8, 24), 48, 58, 59, 100, "cometa 109P/Swift-Tuttle", True),
    Shower("DRA", "Dracônidas", 195.4, (10, 6), (10, 10), 262, 54, 20, 10, "cometa 21P/Giacobini-Zinner", False),
    Shower("ORI", "Oriônidas", 208.0, (10, 2), (11, 7), 95, 16, 66, 20, "cometa 1P/Halley", True),
    Shower("STA", "Táuridas do Sul", 197.0, (9, 10), (11, 20), 32, 9, 27, 5, "cometa 2P/Encke", False),
    Shower("NTA", "Táuridas do Norte", 230.0, (10, 20), (12, 10), 58, 22, 29, 5, "cometa 2P/Encke", False),
    Shower("LEO", "Leônidas", 235.27, (11, 6), (11, 30), 152, 22, 71, 15, "cometa 55P/Tempel-Tuttle", True),
    Shower("GEM", "Geminídeas", 262.2, (12, 4), (12, 20), 112, 33, 35, 150, "asteroide 3200 Phaethon", True),
    Shower("URS", "Ursídeas", 270.7, (12, 17), (12, 26), 217, 76, 33, 10, "cometa 8P/Tuttle", False),
)

SHOWERS_BY_CODE = {s.code: s for s in SHOWERS}
