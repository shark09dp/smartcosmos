"""Filtros. Quase todos existem em vários tamanhos (1,25", 2", clip-in, rosca de lente): informe o seu no cadastro."""
from ._helpers import filt

FILTERS: list[dict] = [
    # Anti-poluição de banda larga
    filt("Optolong", "L-Pro", "light_pollution"),
    filt("Optolong", "CLS", "light_pollution"),
    filt("Astronomik", "CLS", "light_pollution"),
    filt("IDAS", "LPS-D1", "light_pollution"),
    filt("SVBony", "CLS", "light_pollution"),
    filt("SVBony", "UHC", "light_pollution"),
    filt("Baader", "Moon & Skyglow (neodímio)", "light_pollution", notes="Também melhora o contraste lunar e planetário."),
    filt("Kase", "Neutral Night", "light_pollution", size="rosca de lente / quadrado"),
    filt("Hoya", "Starscape", "light_pollution", size="rosca de lente"),
    # Dual band / multibanda (para câmeras coloridas)
    filt("Optolong", "L-eNhance", "dual_band", bandpass="Hα 10 nm + OIII/Hβ 24 nm"),
    filt("Optolong", "L-eXtreme", "dual_band", bandpass="Hα 7 nm + OIII 7 nm"),
    filt("Optolong", "L-Ultimate", "dual_band", bandpass="Hα 3 nm + OIII 3 nm"),
    filt("Antlia", "ALP-T", "dual_band", bandpass="Hα 5 nm + OIII 5 nm"),
    filt("SVBony", "SV220 dual band", "dual_band", bandpass="Hα 7 nm + OIII 7 nm"),
    filt("ZWO", "Duo-Band", "dual_band", bandpass="Hα 15 nm + OIII 35 nm"),
    filt("STC Astro", "Duo-Narrowband", "dual_band", bandpass="Hα + OIII"),
    # Banda estreita (câmeras monocromáticas)
    filt("Genérico", "Hα 7 nm", "narrowband", bandpass="Hα 7 nm"),
    filt("Genérico", "OIII 7 nm", "narrowband", bandpass="OIII 7 nm"),
    filt("Genérico", "SII 7 nm", "narrowband", bandpass="SII 7 nm"),
    # Corte UV/IR (câmeras astro coloridas e câmeras modificadas)
    filt("Baader", "UV/IR Cut / L", "uv_ir_cut"),
    filt("SVBony", "UV/IR Cut", "uv_ir_cut"),
    # Lunar e solar
    filt("Genérico", "Filtro lunar ND96 (13% de transmissão)", "lunar", size="1,25\""),
    filt("Genérico", "Filtro lunar polarizador variável", "lunar", size="1,25\""),
    filt("Baader", "AstroSolar (filme solar ND 5.0)", "solar", notes="Na FRENTE do telescópio ou da lente, bem preso. Nunca na ocular."),
    filt("Thousand Oaks", "SolarLite (filme solar)", "solar", notes="Na FRENTE do telescópio ou da lente, bem preso. Nunca na ocular."),
    # Efeito
    filt("KnightX", "Star +4 (estrela de 4 pontas)", "other", size="rosca de lente",
         notes="Filtro de efeito: cria raios nas estrelas brilhantes. Não muda a exposição."),
    filt("Genérico", "Filtro difusor / soft (estrelas maiores)", "other", size="rosca de lente"),
]
