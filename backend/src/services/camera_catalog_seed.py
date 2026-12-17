"""Catálogo inicial de câmeras (valores nominais dos fabricantes: sensor em mm e resolução em pixels).

O tamanho do pixel é calculado (largura do sensor / pixels na largura), salvo quando informado. Carga idempotente:
`seed_camera_catalog` atualiza pelo `model`, sem duplicar. Os números servem às calculadoras; a ficha da câmera do usuário
pode corrigir qualquer valor.
"""
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.equipment import CameraCatalog
from .equipment_calc import pixel_size_um

# (marca, modelo, categoria, sensor_l_mm, sensor_a_mm, res_x, res_y, padrão CFA)
CAMERAS: list[tuple[str, str, str, float, float, int, int, str | None]] = [
    ("Canon", "EOS Rebel T7 / 2000D", "dslr", 22.3, 14.9, 6000, 4000, "RGGB"),
    ("Canon", "EOS Rebel T7i / 800D", "dslr", 22.3, 14.9, 6000, 4000, "RGGB"),
    ("Canon", "EOS 90D", "dslr", 22.3, 14.8, 6960, 4640, "RGGB"),
    ("Canon", "EOS 6D", "dslr", 35.8, 23.9, 5472, 3648, "RGGB"),
    ("Canon", "EOS 6D Mark II", "dslr", 35.9, 24.0, 6240, 4160, "RGGB"),
    ("Canon", "EOS 5D Mark IV", "dslr", 36.0, 24.0, 6720, 4480, "RGGB"),
    ("Canon", "EOS R", "mirrorless", 36.0, 24.0, 6720, 4480, "RGGB"),
    ("Canon", "EOS Ra", "mirrorless", 36.0, 24.0, 6720, 4480, "RGGB"),
    ("Canon", "EOS RP", "mirrorless", 35.9, 24.0, 6240, 4160, "RGGB"),
    ("Canon", "EOS R6", "mirrorless", 35.9, 23.9, 5472, 3648, "RGGB"),
    ("Canon", "EOS R8", "mirrorless", 35.9, 23.9, 6000, 4000, "RGGB"),
    ("Canon", "EOS R5", "mirrorless", 36.0, 24.0, 8192, 5464, "RGGB"),
    ("Canon", "EOS R7", "mirrorless", 22.3, 14.8, 6960, 4640, "RGGB"),
    ("Canon", "EOS R10", "mirrorless", 22.3, 14.9, 6000, 4000, "RGGB"),
    ("Nikon", "D3500", "dslr", 23.5, 15.6, 6000, 4000, "RGGB"),
    ("Nikon", "D5600", "dslr", 23.5, 15.6, 6000, 4000, "RGGB"),
    ("Nikon", "D7500", "dslr", 23.5, 15.7, 5568, 3712, "RGGB"),
    ("Nikon", "D750", "dslr", 35.9, 24.0, 6016, 4016, "RGGB"),
    ("Nikon", "D850", "dslr", 35.9, 23.9, 8256, 5504, "RGGB"),
    ("Nikon", "Z5", "mirrorless", 35.9, 23.9, 6016, 4016, "RGGB"),
    ("Nikon", "Z6 II", "mirrorless", 35.9, 23.9, 6048, 4024, "RGGB"),
    ("Nikon", "Z7 II", "mirrorless", 35.9, 23.9, 8256, 5504, "RGGB"),
    ("Nikon", "Z f", "mirrorless", 35.9, 23.9, 6048, 4032, "RGGB"),
    ("Nikon", "Z50", "mirrorless", 23.5, 15.7, 5568, 3712, "RGGB"),
    ("Sony", "Alpha 7 III", "mirrorless", 35.6, 23.8, 6000, 4000, "RGGB"),
    ("Sony", "Alpha 7 IV", "mirrorless", 35.9, 23.9, 7008, 4672, "RGGB"),
    ("Sony", "Alpha 7S III", "mirrorless", 35.6, 23.8, 4240, 2832, "RGGB"),
    ("Sony", "Alpha 7R IV", "mirrorless", 35.7, 23.8, 9504, 6336, "RGGB"),
    ("Sony", "Alpha 6400", "mirrorless", 23.5, 15.6, 6000, 4000, "RGGB"),
    ("Sony", "ZV-E10", "mirrorless", 23.5, 15.6, 6000, 4000, "RGGB"),
    ("Fujifilm", "X-T30", "mirrorless", 23.5, 15.6, 6240, 4160, None),
    ("Fujifilm", "X-T4", "mirrorless", 23.5, 15.6, 6240, 4160, None),
    ("Fujifilm", "X-T5", "mirrorless", 23.5, 15.6, 7728, 5152, None),
    ("Pentax", "K-70", "dslr", 23.5, 15.6, 6000, 4000, "RGGB"),
    ("Pentax", "K-1 Mark II", "dslr", 35.9, 24.0, 7360, 4912, "RGGB"),
    ("ZWO", "ASI2600MC Pro", "astro", 23.5, 15.7, 6248, 4176, "RGGB"),
    ("ZWO", "ASI533MC Pro", "astro", 11.31, 11.31, 3008, 3008, "RGGB"),
    ("ZWO", "ASI294MC Pro", "astro", 19.1, 13.0, 4144, 2822, "RGGB"),
    ("ZWO", "ASI585MC", "astro", 11.2, 6.3, 3840, 2160, "RGGB"),
    ("ZWO", "ASI224MC", "astro", 4.9, 3.7, 1304, 976, "RGGB"),
]


async def seed_camera_catalog(db: AsyncSession) -> int:
    for brand, model, category, w, h, rx, ry, cfa in CAMERAS:
        values = dict(
            brand=brand, model=model, category=category, sensor_width_mm=w, sensor_height_mm=h,
            resolution_x=rx, resolution_y=ry, pixel_size_um=round(pixel_size_um(w, rx), 2), cfa_pattern=cfa,
            extra={"xtrans": True} if brand == "Fujifilm" else {},
        )
        stmt = insert(CameraCatalog).values(**values)
        await db.execute(stmt.on_conflict_do_update(index_elements=["model"], set_={k: v for k, v in values.items() if k != "model"}))
    return len(CAMERAS)
