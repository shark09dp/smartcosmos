from datetime import datetime, timedelta, timezone

import pytest

from src.models import QuotaReservation
from src.services import quota_service as qs

GB = 1024 ** 3


async def test_reserva_dentro_do_limite_e_efetivacao(world):
    res = await qs.reserve(world.db, world.a, "storage_bytes", GB)
    await qs.commit(world.db, world.a, res.id)
    s = await qs.summary(world.db, world.a)
    storage = next(i for i in s["items"] if i["kind"] == "storage_bytes")
    assert storage["used"] == GB and storage["reserved"] == 0 and storage["limit"] == 2 * GB


async def test_reservas_somam_e_barram_acima_do_limite(world):
    await qs.reserve(world.db, world.a, "storage_bytes", int(1.5 * GB))
    with pytest.raises(qs.QuotaExceeded) as exc:
        await qs.reserve(world.db, world.a, "storage_bytes", GB)
    assert "Armazenamento" in str(exc.value)
    # B não é afetado pelo uso de A
    await qs.reserve(world.db, world.b, "storage_bytes", GB)


async def test_liberar_devolve_a_cota(world):
    res = await qs.reserve(world.db, world.a, "full_stacks", 3)
    with pytest.raises(qs.QuotaExceeded):
        await qs.reserve(world.db, world.a, "full_stacks", 1)
    await qs.release(world.db, world.a, res.id)
    await qs.reserve(world.db, world.a, "full_stacks", 1)


async def test_plano_personal_e_ilimitado(world):
    await qs.reserve(world.db, world.admin, "ai_reports", 10_000)


async def test_reserva_vencida_nao_conta_e_e_apagada(world):
    world.db.add(QuotaReservation(user_id=world.a.id, kind="ai_reports", amount=3, expires_at=datetime.now(timezone.utc) - timedelta(minutes=1)))
    await world.db.flush()
    await qs.reserve(world.db, world.a, "ai_reports", 3)
    assert await qs.expire_reservations(world.db) >= 1


async def test_mudanca_do_plano_pelo_admin_vale_na_hora(world):
    with pytest.raises(qs.QuotaExceeded):
        await qs.reserve(world.db, world.a, "ai_reports", 4)
    r = await world.client.patch("/admin/plans/free", json={"ai_reports_month": 10}, headers=world.hadmin)
    assert r.status_code == 200
    await qs.reserve(world.db, world.a, "ai_reports", 4)


async def test_admin_troca_plano_do_usuario(world):
    r = await world.client.patch(f"/admin/users/{world.a.id}", json={"plan_code": "personal"}, headers=world.hadmin)
    assert r.status_code == 200 and r.json()["plan_code"] == "personal"
    usage = (await world.client.get("/me/usage", headers=world.ha)).json()
    assert all(i["limit"] is None for i in usage["items"])
