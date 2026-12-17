from sqlalchemy import select

from src.models import AuditLog


async def test_lista_e_busca_usuarios(world):
    r = await world.client.get("/admin/users", params={"q": world.a.email}, headers=world.hadmin)
    assert r.status_code == 200
    assert [u["email"] for u in r.json()["items"]] == [world.a.email]


async def test_admin_nao_se_rebaixa(world):
    r = await world.client.patch(f"/admin/users/{world.admin.id}", json={"is_superadmin": False}, headers=world.hadmin)
    assert r.status_code == 409


async def test_desativar_usuario_bloqueia_acesso_e_audita(world):
    r = await world.client.patch(f"/admin/users/{world.a.id}", json={"is_active": False}, headers=world.hadmin)
    assert r.status_code == 200
    assert (await world.client.get("/me", headers=world.ha)).status_code == 401
    logs = (await world.db.execute(select(AuditLog).where(AuditLog.action == "admin.user_update"))).scalars().all()
    assert any(log.target == f"user:{world.a.id}" for log in logs)


async def test_plano_inexistente(world):
    r = await world.client.patch(f"/admin/users/{world.a.id}", json={"plan_code": "nao-existe"}, headers=world.hadmin)
    assert r.status_code == 422


async def test_meta_publica(world):
    r = await world.client.get("/meta")
    assert r.json()["license_mode"] in ("personal", "commercial")
    lic = (await world.client.get("/meta/licenses")).json()
    assert any(p["name"].lower() == "fastapi" for p in lic["python"])
