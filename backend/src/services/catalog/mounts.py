"""Montagens e tripés. Carga em kg é a nominal do fabricante (sem contrapeso extra); para foto, use metade a 2/3."""
from ._helpers import mount

MOUNTS: list[dict] = [
    # Tripés (não acompanham o céu)
    mount("Genérico", "Tripé fotográfico (rosca 1/4\")", "fixed_tripod", category="tripé"),
    mount("Genérico", "Tripé de topografia (rosca 5/8\")", "fixed_tripod", category="tripé", notes="Robusto e barato; com adaptador 5/8\" → 3/8\" recebe rastreadores."),
    # Rastreadores (star trackers)
    mount("Sky-Watcher", "Star Adventurer Mini (SAM)", "star_tracker", 3.0, category="rastreador"),
    mount("Sky-Watcher", "Star Adventurer 2i", "star_tracker", 5.0, category="rastreador"),
    mount("Sky-Watcher", "Star Adventurer GTi", "star_tracker", 5.0, category="rastreador", year=2021,
          notes="GoTo equatorial nos dois eixos; carga com contrapeso. Aceita autoguiagem."),
    mount("iOptron", "SkyGuider Pro", "star_tracker", 5.0, category="rastreador"),
    mount("iOptron", "SkyTracker Pro", "star_tracker", 3.0, category="rastreador"),
    mount("Vixen", "Polarie", "star_tracker", 2.0, category="rastreador"),
    mount("Vixen", "Polarie U", "star_tracker", 2.5, category="rastreador"),
    mount("Move Shoot Move", "Nano Tracker", "star_tracker", 2.0, category="rastreador"),
    mount("Benro", "Polaris (com módulo astro)", "star_tracker", 7.0, category="rastreador"),
    # Equatoriais
    mount("Sky-Watcher / Celestron", "EQ1 com motor no eixo AR", "equatorial", 3.0, category="entrada",
          notes="Montagem de kit (Mercury, PowerSeeker). Pouca carga: só lentes leves e câmera."),
    mount("Sky-Watcher / Celestron", "EQ1 sem motor", "fixed_tripod", 3.0, category="entrada", notes="Sem motor não acompanha o céu sozinha."),
    mount("Sky-Watcher", "EQ2 com motor", "equatorial", 3.5, category="entrada"),
    mount("Celestron", "CG-2 / EQ2 (kits AstroMaster)", "fixed_tripod", 3.5, category="entrada", notes="Sem motor; com motor opcional, troque o tipo para Equatorial."),
    mount("Sky-Watcher", "EQ3-2 com motor", "equatorial", 5.5),
    mount("Sky-Watcher", "EQ3 Pro SynScan GoTo", "equatorial", 5.5),
    mount("Celestron", "CG-4", "equatorial", 9.0),
    mount("Sky-Watcher", "EQ5 / EQ5 Pro SynScan", "equatorial", 9.0),
    mount("Celestron", "Advanced VX (AVX)", "equatorial", 13.6),
    mount("Sky-Watcher", "HEQ5 Pro", "equatorial", 13.6),
    mount("Sky-Watcher", "EQ6-R Pro", "equatorial", 20.0),
    mount("Sky-Watcher", "AZ-EQ5 GT", "equatorial", 15.0),
    mount("iOptron", "CEM26", "equatorial", 12.0),
    mount("iOptron", "GEM28", "equatorial", 12.7),
    mount("iOptron", "CEM40", "equatorial", 18.0),
    mount("ZWO", "AM3 (harmônica)", "equatorial", 8.0, notes="8 kg sem contrapeso; 13 kg com contrapeso."),
    mount("ZWO", "AM5 (harmônica)", "equatorial", 13.0, notes="13 kg sem contrapeso; 20 kg com contrapeso."),
    mount("Sky-Watcher", "Wave 100i (harmônica)", "equatorial", 10.0),
    # Altazimutais GoTo (acompanham o céu, mas o campo gira)
    mount("Sky-Watcher", "AZ-GTi", "altaz_goto", 5.0, notes="Com firmware e cunha, funciona em modo equatorial."),
    mount("Sky-Watcher", "AZ GoTo SynScan", "altaz_goto", 5.0),
    mount("Celestron", "NexStar SLT", "altaz_goto", 4.0),
    mount("Celestron", "NexStar SE (braço único)", "altaz_goto", 5.5),
    mount("Celestron", "NexStar Evolution", "altaz_goto", 8.0),
]
