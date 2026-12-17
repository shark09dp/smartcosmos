import pytest

from src.services import equipment_calc as calc


async def test_camera_calcula_pixel_quando_ausente(world, camera_payload):
    r = await world.client.post("/equipment", json=camera_payload, headers=world.ha)
    assert r.status_code == 201
    assert r.json()["specs"]["pixel_size_um"] == pytest.approx(3.72, abs=0.01)


async def test_specs_validadas_por_tipo(world):
    bad = {"kind": "lens", "name": "x", "specs": {"focal_mm": 14}}  # sem abertura
    assert (await world.client.post("/equipment", json=bad, headers=world.ha)).status_code == 422
    extra = {"kind": "mount", "name": "x", "specs": {"type": "star_tracker", "campo_inventado": 1}}
    assert (await world.client.post("/equipment", json=extra, headers=world.ha)).status_code == 422


async def test_nao_muda_tipo_e_nao_exclui_em_uso(world, camera_payload, lens_payload):
    cam = (await world.client.post("/equipment", json=camera_payload, headers=world.ha)).json()
    lens = (await world.client.post("/equipment", json=lens_payload, headers=world.ha)).json()
    r = await world.client.put(f"/equipment/{cam['id']}", json=lens_payload, headers=world.ha)
    assert r.status_code == 422
    await world.client.post("/rigs", json={"name": "Kit", "camera_id": cam["id"], "optic_id": lens["id"]}, headers=world.ha)
    r = await world.client.delete(f"/equipment/{cam['id']}", headers=world.ha)
    assert r.status_code == 409
    assert "Kit" in r.json()["detail"]


async def test_kit_confere_tipos(world, camera_payload, lens_payload):
    cam = (await world.client.post("/equipment", json=camera_payload, headers=world.ha)).json()
    lens = (await world.client.post("/equipment", json=lens_payload, headers=world.ha)).json()
    r = await world.client.post("/rigs", json={"name": "Errado", "camera_id": lens["id"], "optic_id": cam["id"]}, headers=world.ha)
    assert r.status_code == 422


async def test_catalogo_busca(world):
    r = await world.client.get("/camera-catalog", params={"q": "6d"}, headers=world.ha)
    models = [c["model"] for c in r.json()]
    assert "EOS 6D" in models and "EOS 6D Mark II" in models


async def test_kit_com_telescopio_e_rastreador(world, camera_payload):
    cam = (await world.client.post("/equipment", json=camera_payload, headers=world.ha)).json()
    scope = (await world.client.post("/equipment", json={"kind": "telescope", "name": "ED80", "specs": {"aperture_mm": 80, "focal_mm": 600, "reducer_factor": 0.85}}, headers=world.ha)).json()
    mount = (await world.client.post("/equipment", json={"kind": "mount", "name": "Star Adventurer", "specs": {"type": "star_tracker"}}, headers=world.ha)).json()
    rig = (await world.client.post("/rigs", json={"name": "Deep sky", "camera_id": cam["id"], "optic_id": scope["id"], "mount_id": mount["id"]}, headers=world.ha)).json()
    r = (await world.client.post("/calculators/exposure", json={"rig_id": rig["id"]}, headers=world.ha)).json()
    assert r["tracking"] is True
    assert r["npf_simple_s"] == pytest.approx(round(calc.npf_simple(510, 510 / 80, 3.72), 1), abs=0.05)


async def test_calculadora_livre_exige_valores(world):
    r = await world.client.post("/calculators/exposure", json={"focal_mm": 14}, headers=world.ha)
    assert r.status_code == 422
