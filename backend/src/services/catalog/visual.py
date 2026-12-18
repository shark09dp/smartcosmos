"""Oculares e acessórios. Ocular: `category` = desenho ótico (Huygens, Plössl, grande angular...).
Os modelos "genéricos" cobrem as oculares que vêm nos kits de entrada, sem marca."""
from ._helpers import accessory, eyepiece

EYEPIECES: list[dict] = [
    # As que vêm nos kits de entrada (antigas e atuais)
    eyepiece("Genérico", "H20mm (Huygens)", 20, 40, barrel="0.965", category="Huygens", notes="Ocular de kit antigo, padrão 0,965\"."),
    eyepiece("Genérico", "H12.5mm (Huygens)", 12.5, 40, barrel="0.965", category="Huygens"),
    eyepiece("Genérico", "SR4mm (Ramsden simétrica)", 4, 35, barrel="0.965", category="Ramsden", notes="Aumento alto demais na maioria dos kits."),
    eyepiece("Genérico", "K25mm (Kellner)", 25, 45, category="Kellner"),
    eyepiece("Genérico", "K10mm (Kellner)", 10, 45, category="Kellner"),
    eyepiece("Genérico", "H25mm / MA25mm", 25, 40, category="Huygens"),
    eyepiece("Genérico", "MA10mm / K9mm", 10, 40, category="Kellner"),
    eyepiece("Genérico", "Plössl 32mm", 32, 52, category="Plössl"),
    eyepiece("Genérico", "Plössl 25mm", 25, 52, category="Plössl"),
    eyepiece("Genérico", "Plössl 20mm", 20, 52, category="Plössl"),
    eyepiece("Genérico", "Plössl 12.5mm", 12.5, 52, category="Plössl"),
    eyepiece("Genérico", "Plössl 10mm", 10, 52, category="Plössl"),
    eyepiece("Genérico", "Plössl 6.3mm", 6.3, 52, category="Plössl"),
    eyepiece("Genérico", "Grande angular 66° 6mm", 6, 66, category="grande angular"),
    eyepiece("Genérico", "Grande angular 66° 9mm", 9, 66, category="grande angular"),
    eyepiece("Genérico", "Grande angular 66° 15mm", 15, 66, category="grande angular"),
    eyepiece("Genérico", "Grande angular 66° 20mm", 20, 66, category="grande angular"),
    # Zoom
    eyepiece("Celestron", "Zoom 8-24mm", 8, 40, focal_max=24, category="zoom", notes="Campo aparente de 40° (24 mm) a 60° (8 mm)."),
    eyepiece("SVBony", "SV135 Zoom 7-21mm", 7, 40, focal_max=21, category="zoom"),
    eyepiece("Baader", "Hyperion Zoom Mark IV 8-24mm", 8, 50, focal_max=24, category="zoom", notes="Campo aparente de 50° (24 mm) a 68° (8 mm)."),
    # Marcas
    eyepiece("Celestron", "Omni Plössl 32mm", 32, 50, category="Plössl"),
    eyepiece("Celestron", "Omni Plössl 9mm", 9, 50, category="Plössl"),
    eyepiece("Celestron", "X-Cel LX 25mm", 25, 60, category="grande angular"),
    eyepiece("Celestron", "X-Cel LX 9mm", 9, 60, category="grande angular"),
    eyepiece("Celestron", "X-Cel LX 5mm", 5, 60, category="grande angular"),
    eyepiece("Explore Scientific", "68° 24mm", 24, 68, category="grande angular"),
    eyepiece("Explore Scientific", "82° 14mm", 14, 82, category="ultra grande angular"),
    eyepiece("Explore Scientific", "82° 6.7mm", 6.7, 82, category="ultra grande angular"),
    eyepiece("Tele Vue", "Panoptic 24mm", 24, 68, category="grande angular"),
    eyepiece("Tele Vue", "Nagler 13mm T6", 13, 82, category="ultra grande angular"),
    eyepiece("SVBony", "SV215 3-8mm (planetária zoom)", 3, 60, focal_max=8, category="zoom"),
    eyepiece("Genérico", "SWA 32mm 2\" (70°)", 32, 70, barrel="2", category="grande angular"),
]

ACCESSORIES: list[dict] = [
    # Barlow e redutores
    accessory("Astromania", "Barlow ED 2\" 2x Dual Power (1,5x destacável)", "barlow", factor=2.0, barrel="2\" e 1,25\"",
              notes="Com o elemento destacável rosqueado direto na câmera ou na ocular, vira 1,5x."),
    accessory("Genérico", "Barlow 2x 1,25\"", "barlow", factor=2.0, barrel="1,25\""),
    accessory("Genérico", "Barlow 3x 1,25\"", "barlow", factor=3.0, barrel="1,25\""),
    accessory("Genérico", "Barlow 1,5x 1,25\" (de kit)", "barlow", factor=1.5, barrel="1,25\""),
    accessory("Celestron", "X-Cel LX Barlow 2x", "barlow", factor=2.0, barrel="1,25\""),
    accessory("Celestron", "Omni Barlow 2x", "barlow", factor=2.0, barrel="1,25\""),
    accessory("Celestron", "Redutor/corretor f/6.3 (SCT)", "reducer", factor=0.63),
    accessory("Sky-Watcher", "Redutor/aplanador 0,85x (Evostar ED)", "reducer", factor=0.85),
    accessory("SVBony", "SV193 aplanador/redutor 0,8x", "reducer", factor=0.8),
    accessory("Genérico", "Aplanador de campo 1x", "reducer", factor=1.0, notes="Só corrige a curvatura do campo; não muda a focal."),
    # Diagonais
    accessory("Genérico", "Diagonal 90° 1,25\"", "diagonal", barrel="1,25\""),
    accessory("Genérico", "Prisma de imagem correta 45° 1,25\"", "diagonal", barrel="1,25\"",
              notes="Imagem direita (bom de dia); em aumento alto rende menos que o espelho de 90°."),
    accessory("Genérico", "Diagonal dielétrica 90° 2\"", "diagonal", barrel="2\""),
    # Adaptadores
    accessory("Genérico", "Anel T2 para Canon EF/EF-S", "adapter", notes="Liga a DSLR Canon ao nariz T2."),
    accessory("Genérico", "Anel T2 para Nikon F", "adapter"),
    accessory("Genérico", "Anel T2 para Sony E", "adapter"),
    accessory("Genérico", "Nariz T2 1,25\"", "adapter", barrel="1,25\""),
    accessory("Genérico", "Nariz T2 2\" (M48x0,75)", "adapter", barrel="2\"", notes="Menos vinheta que o de 1,25\" em sensor APS-C."),
    accessory("Genérico", "Adaptador de ocular para câmera (projeção)", "adapter", barrel="1,25\""),
    # Foco
    accessory("Genérico", "Máscara de Bahtinov", "focus_aid", notes="Use o tamanho do diâmetro externo do tubo ou da lente."),
    # Disparo
    accessory("Canon", "RS-60E3 (cabo 2,5 mm)", "remote_shutter", notes="Disparador com fio das Rebel, xxD de 3 dígitos e M/R de entrada."),
    accessory("Canon", "TC-80N3 (timer, conector N3)", "remote_shutter", notes="Intervalômetro das linhas 5D, 6D e 7D."),
    accessory("JJC", "Intervalômetro (cabo P2 2,5 mm, padrão RS-60E3)", "remote_shutter",
              notes="Disparos em série, exposição Bulb e intervalo. Funciona nas Canon com entrada de 2,5 mm."),
    accessory("Genérico", "Intervalômetro com cabo Nikon MC-DC2", "remote_shutter"),
    # Smartphone
    accessory("Genérico", "Adaptador universal de smartphone para ocular", "phone_adapter", notes="Fotografia afocal: câmera do celular encostada na ocular."),
    accessory("Celestron", "NexYZ (adaptador de smartphone 3 eixos)", "phone_adapter"),
    # Fixação
    accessory("Genérico", "Trilho cauda de andorinha padrão Vixen", "mounting"),
    accessory("Genérico", "Sela / grampo Vixen com rosca 1/4\" e 3/8\"", "mounting"),
    accessory("Genérico", "Trilho Losmandy (D)", "mounting"),
    accessory("Genérico", "Cabeça esférica (ball head)", "mounting"),
    # Outros
    accessory("Genérico", "Resistência antiorvalho (USB)", "other"),
    accessory("Genérico", "Bateria / power bank 12 V", "other"),
    accessory("Genérico", "Buscadora de ponto vermelho", "other"),
]
