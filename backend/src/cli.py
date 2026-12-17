"""Linha de comando de administração.

    python -m src.cli create-admin --email voce@exemplo.com --name "Seu Nome"   (pede a senha no terminal)
    python -m src.cli seed                                                      (catálogo de câmeras; idempotente)

O primeiro superadmin nasce aqui (nunca pela API) e recebe o plano Personal (sem limites).
"""
import argparse
import asyncio
import getpass
import os
import sys
import uuid
from datetime import datetime, timezone

from sqlalchemy import func, select

from .core.database import AsyncSessionLocal, engine
from .core.security import get_password_hash
from .models.plan import Plan
from .models.user import User
from .services.camera_catalog_seed import seed_camera_catalog


async def create_admin(email: str, name: str, password: str) -> None:
    async with AsyncSessionLocal() as db:
        plan = await db.scalar(select(Plan).where(Plan.code == "personal"))
        user = await db.scalar(select(User).where(func.lower(User.email) == email.lower()))
        if user:
            user.is_superadmin, user.is_active, user.plan_id = True, True, plan.id
            user.password_hash = get_password_hash(password)
            print(f"Usuário {email} já existia: agora é superadmin (senha redefinida).")
        else:
            uid = uuid.uuid4()
            db.add(User(id=uid, tenant_id=uid, email=email.lower(), name=name, password_hash=get_password_hash(password),
                        plan_id=plan.id, is_superadmin=True, age_confirmed_18=True, accepted_terms_at=datetime.now(timezone.utc)))
            print(f"Superadmin {email} criado no plano Personal.")
        await db.commit()
    await engine.dispose()


async def seed() -> None:
    async with AsyncSessionLocal() as db:
        n = await seed_camera_catalog(db)
        await db.commit()
    await engine.dispose()
    print(f"Catálogo de câmeras: {n} modelos conferidos.")


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m src.cli")
    sub = parser.add_subparsers(dest="cmd", required=True)
    ca = sub.add_parser("create-admin")
    ca.add_argument("--email", required=True)
    ca.add_argument("--name", required=True)
    sub.add_parser("seed")
    args = parser.parse_args()
    if args.cmd == "create-admin":
        password = os.environ.get("ADMIN_PASSWORD") or getpass.getpass("Senha (mín. 8, letras e números): ")
        if len(password) < 8 or password.isdigit() or password.isalpha():
            sys.exit("Senha fraca: use pelo menos 8 caracteres com letras e números.")
        asyncio.run(create_admin(args.email, args.name, password))
    elif args.cmd == "seed":
        asyncio.run(seed())


if __name__ == "__main__":
    main()
