"""Smart telescopes: câmera, ótica e montagem altazimutal GoTo num só aparelho.

Sensor = câmera principal (teleobjetiva): (largura mm, altura mm, pixels na largura, pixels na altura, pixel µm).
Fontes: fichas dos fabricantes e revisões de revistas (Sky at Night, Astronomy, Space.com, B&H), conferidas em 2026-12.
"""
from ._helpers import smart

IMX462 = (5.57, 3.13, 1920, 1080, 2.9)   # 1/2,8"
IMX662 = (5.57, 3.13, 1920, 1080, 2.9)   # 1/2,8"
IMX585 = (11.14, 6.26, 3840, 2160, 2.9)  # 1/1,2"
IMX415 = (5.57, 3.13, 3840, 2160, 1.45)  # 1/2,8"
IMX678 = (7.68, 4.32, 3840, 2160, 2.0)   # 1/1,8"
IMX676 = (7.07, 7.07, 3536, 3536, 2.0)   # 1/1,6" quadrado
IMX178 = (7.43, 4.99, 3096, 2080, 2.4)   # 1/1,8"
IMX347 = (7.86, 4.46, 2712, 1538, 2.9)   # 1/1,8"

SMART_TELESCOPES: list[dict] = [
    smart("ZWO", "Seestar S50", 2023, aperture=50, focal=250, sensor=IMX462, notes="Apocromático tripleto f/5. Tem modo equatorial."),
    smart("ZWO", "Seestar S30", 2024, aperture=30, focal=150, sensor=IMX662, notes="f/5. Imagem sai na vertical (1080×1920)."),
    smart("ZWO", "Seestar S30 Pro", 2025, aperture=30, focal=160, sensor=IMX585, notes="Quadrupleto ED f/5,3."),
    smart("ZWO", "Seestar S50 Pro", 2026, aperture=50, focal=260, sensor=IMX585, notes="Sensor 1/1,2\" 4K (8,3 MP)."),
    smart("DwarfLab", "Dwarf II", 2022, aperture=24, focal=100, sensor=IMX415, notes="f/4,2; tem câmera grande angular separada."),
    smart("DwarfLab", "Dwarf 3", 2024, aperture=35, focal=150, sensor=IMX678, notes="f/4,3; filtros internos (incl. dual band)."),
    smart("Vaonis", "Vespera", 2021, aperture=50, focal=200, sensor=IMX462, notes="Apocromático quadrupleto f/4."),
    smart("Vaonis", "Vespera II", 2024, aperture=50, focal=250, sensor=IMX585, notes="f/5; 8,3 MP."),
    smart("Vaonis", "Vespera Pro", 2023, aperture=50, focal=250, sensor=IMX676, notes="f/5; 12,5 MP, sensor quadrado."),
    smart("Vaonis", "Vespera Pro II", 2025, aperture=50, focal=245, sensor=IMX676, notes="f/4,9; 12,5 MP, sensor quadrado."),
    smart("Vaonis", "Stellina", 2018, aperture=80, focal=400, sensor=IMX178, notes="Apocromático f/5."),
    smart("Celestron", "Origin", 2024, aperture=152, focal=335, sensor=IMX178, design="other", notes="RASA f/2,2 (câmera na frente do tubo)."),
    smart("Celestron", "Origin Mark II", 2025, aperture=152, focal=335, sensor=IMX678, design="other", notes="RASA f/2,2."),
    smart("Unistellar", "eVscope 2", 2021, aperture=114, focal=450, sensor=IMX347, design="newtonian", notes="Newtoniano f/3,9 com ocular eletrônica."),
    smart("Unistellar", "eQuinox 2", 2023, aperture=114, focal=450, sensor=IMX347, design="newtonian", notes="Newtoniano f/3,9."),
]
