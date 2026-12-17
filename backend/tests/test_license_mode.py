"""D-001 / BL-001: componentes de uso não comercial só no modo personal."""
import pytest

from scripts.license_gate import check
from src.core import license_mode
from src.core.config import settings


def test_bm3d_passa_no_pessoal_e_falha_no_comercial():
    pkgs = [("fastapi", "MIT"), ("bm3d", "")]
    assert check(pkgs, "personal")[0] == []
    errors, _ = check(pkgs, "commercial")
    assert any("bm3d" in e for e in errors)


def test_licenca_nc_falha_no_comercial():
    pkgs = [("modelo-x", "CC BY-NC-SA 4.0")]
    assert check(pkgs, "personal")[0] == []
    assert check(pkgs, "commercial")[0]


def test_agpl_falha_sempre():
    assert check([("lib-agpl", "GNU Affero General Public License v3")], "personal")[0]


def test_lgpl_e_gpl_de_biblioteca_nao_sao_barradas():
    assert check([("sep", "LGPL-3.0-or-later"), ("x", "BSD-3-Clause")], "commercial")[0] == []


def test_bloqueio_em_tempo_de_execucao(monkeypatch):
    monkeypatch.setattr(settings, "LICENSE_MODE", "personal")
    license_mode.require_noncommercial("bm3d")
    monkeypatch.setattr(settings, "LICENSE_MODE", "commercial")
    with pytest.raises(license_mode.NonCommercialBlocked):
        license_mode.require_noncommercial("graxpert-models")
