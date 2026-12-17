"""O usuário A nunca vê nem altera nada do usuário B (equipamentos, kits, calculadora por kit)."""


async def test_equipamento_isolado(world, camera_payload, lens_payload):
    cam = (await world.client.post("/equipment", json=camera_payload, headers=world.ha)).json()
    lens = (await world.client.post("/equipment", json=lens_payload, headers=world.ha)).json()

    assert (await world.client.get("/equipment", headers=world.hb)).json() == []
    assert (await world.client.put(f"/equipment/{cam['id']}", json=camera_payload, headers=world.hb)).status_code == 404
    assert (await world.client.delete(f"/equipment/{cam['id']}", headers=world.hb)).status_code == 404

    # B não monta kit com equipamento de A
    r = await world.client.post("/rigs", json={"name": "x", "camera_id": cam["id"], "optic_id": lens["id"]}, headers=world.hb)
    assert r.status_code == 404


async def test_kit_isolado(world, camera_payload, lens_payload):
    cam = (await world.client.post("/equipment", json=camera_payload, headers=world.ha)).json()
    lens = (await world.client.post("/equipment", json=lens_payload, headers=world.ha)).json()
    rig = (await world.client.post("/rigs", json={"name": "Via Láctea", "camera_id": cam["id"], "optic_id": lens["id"]}, headers=world.ha)).json()

    assert (await world.client.get("/rigs", headers=world.hb)).json() == []
    assert (await world.client.delete(f"/rigs/{rig['id']}", headers=world.hb)).status_code == 404
    assert (await world.client.post("/calculators/exposure", json={"rig_id": rig["id"]}, headers=world.hb)).status_code == 404
    assert (await world.client.post("/calculators/exposure", json={"rig_id": rig["id"]}, headers=world.ha)).status_code == 200


async def test_uso_de_cotas_e_do_proprio_usuario(world):
    r = await world.client.get("/me/usage", headers=world.ha)
    assert r.status_code == 200
    assert r.json()["plan"]["code"] == "free"
