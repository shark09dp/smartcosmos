"""Valores de referência das calculadoras (critério de aceite da Fase 1)."""
import pytest

from src.services import equipment_calc as calc


def test_npf_referencia_14mm_f28_pixel_43():
    # (35·2,8 + 30·4,3) / 14 = (98 + 129) / 14 = 16,21 s
    assert calc.npf_simple(14, 2.8, 4.3) == pytest.approx(16.21, abs=0.05)


def test_npf_completa_no_equador_celeste():
    # (16,856·2,8 + 0,0997·14 + 13,713·4,3) / 14 = 7,68 s
    assert calc.npf_full(14, 2.8, 4.3, 0) == pytest.approx(7.68, abs=0.05)


def test_npf_completa_cresce_com_a_declinacao():
    assert calc.npf_full(14, 2.8, 4.3, 60) == pytest.approx(calc.npf_full(14, 2.8, 4.3, 0) * 2, rel=1e-6)


def test_regra_500_full_frame_e_aps_c():
    assert calc.rule_500(14, 1.0) == pytest.approx(35.7, abs=0.1)
    crop = calc.crop_factor(22.3, 14.9)
    assert crop == pytest.approx(1.61, abs=0.01)
    assert calc.rule_500(14, crop) == pytest.approx(22.2, abs=0.1)


def test_campo_de_visao_e_escala():
    assert calc.fov_deg(36, 14) == pytest.approx(104.3, abs=0.1)
    assert calc.pixel_scale_arcsec(3.76, 600) == pytest.approx(1.29, abs=0.01)


def test_relatorio_recomenda_a_menor_entre_npf_simples_e_500():
    r = calc.exposure_report(sensor_w_mm=36, sensor_h_mm=24, pixel_um=4.3, focal_mm=14, f_number=2.8)
    assert r["recommended_s"] == pytest.approx(16.2, abs=0.05)
    assert r["crop_factor"] == 1.0
    assert any("NPF" in n for n in r["notes"])
