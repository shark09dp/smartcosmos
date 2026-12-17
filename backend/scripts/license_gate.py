"""Barreira de licenças das dependências Python (roda no CI; docs/DECISOES.md D-001, docs/BACKLOG.md BL-001).

    python scripts/license_gate.py                 (modo de LICENSE_MODE, padrão personal)
    python scripts/license_gate.py --mode commercial

Falha (código 1) se houver pacote instalado com licença proibida:
- sempre: AGPL, SSPL, BUSL, "proprietary"/"commercial license" (não são compatíveis com o SmartCosmos);
- em commercial: também licenças "non-commercial"/"NC" e os componentes de NONCOMMERCIAL_COMPONENTS (ex.: bm3d).
Licença não informada só gera aviso (confira à mão e, se ok, registre em ACCEPTED).
"""
import argparse
import os
import re
import sys
from importlib import metadata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.core.license_mode import NONCOMMERCIAL_COMPONENTS  # noqa: E402

ALWAYS_FORBIDDEN = re.compile(r"\bAGPL|Affero|\bSSPL|Server Side Public|\bBUSL|Business Source|Proprietary|Commercial License", re.I)
NONCOMMERCIAL = re.compile(r"non[- ]?commercial|\bBY-NC\b|\bNC\b|-NC-", re.I)

# Pacotes conferidos à mão cuja licença não aparece nos metadados (nome em minúsculas -> licença real).
ACCEPTED: dict[str, str] = {}


def license_of(dist: metadata.Distribution) -> str:
    md = dist.metadata
    lic = (md.get("License-Expression") or "").strip()
    if not lic:
        raw = (md.get("License") or "").strip()
        lic = raw.splitlines()[0][:120] if raw else ""
    classifiers = [c.split(" :: ")[-1] for c in (md.get_all("Classifier") or []) if c.startswith("License ::")]
    return "; ".join(x for x in [lic, *classifiers] if x)


def check(packages: list[tuple[str, str]], mode: str) -> tuple[list[str], list[str]]:
    errors, warnings = [], []
    for name, lic in packages:
        key = name.lower()
        if key in ACCEPTED:
            continue
        if ALWAYS_FORBIDDEN.search(lic):
            errors.append(f"{name}: licença proibida ({lic})")
        elif mode == "commercial" and (key in NONCOMMERCIAL_COMPONENTS or NONCOMMERCIAL.search(lic)):
            errors.append(f"{name}: uso não comercial ({lic or NONCOMMERCIAL_COMPONENTS.get(key)}) com LICENSE_MODE=commercial (BL-001)")
        elif not lic:
            warnings.append(f"{name}: licença não informada nos metadados")
    return errors, warnings


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["personal", "commercial"], default=os.environ.get("LICENSE_MODE", "personal"))
    args = parser.parse_args()
    packages = sorted({(d.metadata.get("Name") or "?", license_of(d)) for d in metadata.distributions()})
    errors, warnings = check(packages, args.mode)
    for w in warnings:
        print(f"aviso: {w}")
    if errors:
        print(f"license_gate ({args.mode}) falhou:\n- " + "\n- ".join(errors))
        return 1
    print(f"license_gate ({args.mode}) ok: {len(packages)} pacotes conferidos.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
