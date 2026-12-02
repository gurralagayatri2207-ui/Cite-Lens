from __future__ import annotations

from collections.abc import Iterator
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth.security import decode_token
from ..container import Container
from ..db.models import Collection, CollectionMember, Role, User

bearer = HTTPBearer(auto_error=False)


def get_container(request: Request) -> Container:
    c: Container = request.app.state.container
    return c


def get_db(c: Annotated[Container, Depends(get_container)]) -> Iterator[Session]:
    with c.sf() as s:
        yield s


DB = Annotated[Session, Depends(get_db)]
C = Annotated[Container, Depends(get_container)]


def current_user(
    cred: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)], c: C, db: DB
) -> User:
    if cred is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "not authenticated")
    try:
        claims = decode_token(cred.credentials, c.settings.jwt_secret)
    except jwt.PyJWTError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid or expired token") from exc
    user = db.get(User, claims["sub"])
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "user disabled or missing")
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def require_role(*roles: Role):
    def dep(user: CurrentUser) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "insufficient role")
        return user

    return dep


Admin = Annotated[User, Depends(require_role(Role.ADMIN))]
Writer = Annotated[User, Depends(require_role(Role.ADMIN, Role.ANALYST))]


def accessible_collection_ids(db: Session, user: User) -> list[str]:
    if user.role == Role.ADMIN:
        return [r for (r,) in db.execute(select(Collection.id)).all()]
    member = [r for (r,) in db.execute(
        select(CollectionMember.collection_id).where(CollectionMember.user_id == user.id)).all()]
    owned = [r for (r,) in db.execute(select(Collection.id).where(Collection.owner_id == user.id)).all()]
    return sorted(set(member) | set(owned))


def require_collection(db: Session, user: User, collection_id: str) -> Collection:
    col = db.get(Collection, collection_id)
    # 404 (not 403) so existence of other tenants' collections is not revealed
    if col is None or collection_id not in accessible_collection_ids(db, user):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "collection not found")
    return col
