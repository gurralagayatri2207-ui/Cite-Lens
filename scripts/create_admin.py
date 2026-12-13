#!/usr/bin/env python
"""Create (or promote) an admin user without demo accounts.  uv run python scripts/create_admin.py you@co.com"""
from __future__ import annotations

import getpass
import sys

from sqlalchemy import select

from atlasrag.auth.security import hash_password
from atlasrag.config import get_settings
from atlasrag.db.models import Base, Role, User
from atlasrag.db.session import make_engine, make_session_factory


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: create_admin.py <email>")
        return 2
    email = sys.argv[1].lower()
    pw = getpass.getpass("Password (min 10 chars): ")
    if len(pw) < 10 or len(pw.encode()) > 72 or pw != getpass.getpass("Repeat: "):
        print("passwords differ or outside 10 characters to 72 bytes")
        return 1
    s = get_settings()
    eng = make_engine(s.database_url)
    if s.database_url.startswith("sqlite"):
        Base.metadata.create_all(eng)
    with make_session_factory(eng)() as db:
        u = db.scalar(select(User).where(User.email == email))
        if u:
            u.role, u.password_hash, u.is_active = Role.ADMIN, hash_password(pw), True
        else:
            db.add(User(email=email, name="Admin", role=Role.ADMIN, password_hash=hash_password(pw)))
        db.commit()
    print(f"admin ready: {email}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
