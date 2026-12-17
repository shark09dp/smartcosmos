from src.core.config import settings

from .conftest import PASSWORD


def _reg(email="nova@smartcosmos-teste.com.br", **kw):
    body = {"name": "Nova Pessoa", "email": email, "password": "Senha123abc", "age_confirmed_18": True, "accept_terms": True}
    body.update(kw)
    return body


async def test_cadastro_exige_18_anos(world):
    r = await world.client.post("/auth/register", json=_reg(age_confirmed_18=False))
    assert r.status_code == 422
    assert "18 anos" in r.text


async def test_cadastro_exige_termos(world):
    r = await world.client.post("/auth/register", json=_reg(accept_terms=False))
    assert r.status_code == 422


async def test_cadastro_cria_usuario_no_free_e_cookie(world):
    r = await world.client.post("/auth/register", json=_reg())
    assert r.status_code == 201, r.text
    assert settings.REFRESH_COOKIE_NAME in r.cookies
    me = await world.client.get("/me", headers={"Authorization": f"Bearer {r.json()['access_token']}"})
    assert me.json()["plan_code"] == "free"
    dup = await world.client.post("/auth/register", json=_reg())
    assert dup.status_code == 409


async def test_cadastro_fechado(world, monkeypatch):
    monkeypatch.setattr(settings, "REGISTRATION_OPEN", False)
    r = await world.client.post("/auth/register", json=_reg(email="outra@smartcosmos-teste.com.br"))
    assert r.status_code == 403


async def test_login_errado_e_certo(world):
    bad = await world.client.post("/auth/login", json={"email": world.a.email, "password": "errada123"})
    assert bad.status_code == 401
    ok = await world.client.post("/auth/login", json={"email": world.a.email.upper(), "password": PASSWORD})
    assert ok.status_code == 200
    assert ok.json()["access_token"]


async def test_refresh_gira_e_reuso_encerra_sessoes(world):
    login = await world.client.post("/auth/login", json={"email": world.a.email, "password": PASSWORD})
    first = login.cookies[settings.REFRESH_COOKIE_NAME]
    world.client.cookies.clear()
    r1 = await world.client.post("/auth/refresh", cookies={settings.REFRESH_COOKIE_NAME: first})
    assert r1.status_code == 200
    second = r1.cookies[settings.REFRESH_COOKIE_NAME]
    assert second != first
    world.client.cookies.clear()
    # reuso do token antigo: recusa e revoga também o novo
    reuse = await world.client.post("/auth/refresh", cookies={settings.REFRESH_COOKIE_NAME: first})
    assert reuse.status_code == 401
    world.client.cookies.clear()
    after = await world.client.post("/auth/refresh", cookies={settings.REFRESH_COOKIE_NAME: second})
    assert after.status_code == 401


async def test_rotas_exigem_token(world):
    for path in ("/me", "/equipment", "/rigs", "/me/usage", "/admin/users"):
        r = await world.client.get(path)
        assert r.status_code == 401, path


async def test_usuario_comum_nao_entra_no_admin(world):
    for path in ("/admin/users", "/admin/plans", "/admin/ai", "/admin/system", "/admin/audit"):
        r = await world.client.get(path, headers=world.ha)
        assert r.status_code == 403, path
