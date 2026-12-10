"""Репозиторий групп/тегов доменов (TASK-0073, ADR 043)."""

from __future__ import annotations

from collections.abc import Sequence
from enum import Enum
from typing import Any, cast

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.engine import CursorResult

from src.db.models import DomainGroup, UserDomain, UserDomainGroup
from src.db.repositories.base import BaseRepository
from src.utils.group_fields import group_fields, valid_id


class Omitted(Enum):
    VALUE = 0


class GroupRepository(BaseRepository):
    """CRUD групп (scoped user_id) + membership attach/detach (idempotent) + counts."""

    async def create(
        self,
        user_id: int,
        *,
        name: str,
        kind: str,
        color: str | None = None,
        icon: str | None = None,
    ) -> DomainGroup:
        """Создаёт новую группу для пользователя."""
        fields = group_fields(
            {"name": name, "kind": kind, "color": color, "icon": icon}, create=True
        )
        name = fields["name"]
        row = DomainGroup(
            user_id=user_id,
            name=name,
            kind=kind,
            color=color,
            icon=icon,
        )
        self.session.add(row)
        await self.session.flush()
        await self.session.refresh(row)
        return row

    async def get(self, user_id: int, group_id: int) -> DomainGroup | None:
        """Возвращает группу, если принадлежит пользователю."""
        if not valid_id(group_id):
            return None
        stmt = select(DomainGroup).where(DomainGroup.id == group_id, DomainGroup.user_id == user_id)
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def list_for_user(self, user_id: int) -> Sequence[DomainGroup]:
        """Список групп пользователя (без counts)."""
        stmt = (
            select(DomainGroup)
            .where(DomainGroup.user_id == user_id)
            .order_by(DomainGroup.kind, DomainGroup.name)
        )
        res = await self.session.execute(stmt)
        return res.scalars().all()

    async def list_with_counts(self, user_id: int) -> list[tuple[DomainGroup, int]]:
        """Группы + кол-во доменов в каждой (один запрос, outerjoin + group_by, без N+1)."""
        stmt = (
            select(DomainGroup, func.count(UserDomainGroup.group_id).label("cnt"))
            .outerjoin(UserDomainGroup, UserDomainGroup.group_id == DomainGroup.id)
            .where(DomainGroup.user_id == user_id)
            .group_by(DomainGroup.id)
            .order_by(DomainGroup.kind, DomainGroup.name)
        )
        res = await self.session.execute(stmt)
        return [(row[0], int(row[1] or 0)) for row in res.all()]

    async def update(
        self,
        user_id: int,
        group_id: int,
        *,
        name: str | Omitted = Omitted.VALUE,
        color: str | None | Omitted = Omitted.VALUE,
        icon: str | None | Omitted = Omitted.VALUE,
    ) -> DomainGroup | None:
        """Validate the entire patch; omitted fields differ from explicit null."""
        fields = {
            k: v
            for k, v in {"name": name, "color": color, "icon": icon}.items()
            if v is not Omitted.VALUE
        }
        validated = group_fields(fields) if fields else {}
        grp = await self.get(user_id, group_id)
        if grp is None:
            return None
        for key, value in validated.items():
            setattr(grp, key, value)
        await self.session.flush()
        return grp

    async def delete(self, user_id: int, group_id: int) -> bool:
        """Удаляет группу (и membership каскадом). Возвращает True если была."""
        if not valid_id(group_id):
            return False
        stmt = delete(DomainGroup).where(DomainGroup.id == group_id, DomainGroup.user_id == user_id)
        result = cast(CursorResult[Any], await self.session.execute(stmt))
        return (result.rowcount or 0) > 0

    async def attach(self, user_id: int, group_id: int, user_domain_id: int) -> bool:
        """Привязывает домен к группе (idempotent via ON CONFLICT DO NOTHING).
        Проверяет, что group и user_domain принадлежат user_id.
        Возвращает True если добавлена новая связь, False если уже была.
        """
        if not valid_id(user_domain_id):
            return False
        # ownership checks (prevent cross-user attach)
        grp = await self.get(user_id, group_id)
        if not grp:
            return False
        ud_stmt = select(UserDomain.id).where(
            UserDomain.id == user_domain_id, UserDomain.user_id == user_id
        )
        ud_res = await self.session.execute(ud_stmt)
        if ud_res.scalar_one_or_none() is None:
            return False

        stmt = (
            pg_insert(UserDomainGroup)
            .values(user_domain_id=user_domain_id, group_id=group_id)
            .on_conflict_do_nothing(
                index_elements=[UserDomainGroup.user_domain_id, UserDomainGroup.group_id]
            )
        )
        result = cast(CursorResult[Any], await self.session.execute(stmt))
        await self.session.flush()
        return (result.rowcount or 0) > 0

    async def bulk_attach(self, user_id: int, group_id: int, domain_ids: Sequence[int]) -> int:
        """Insert scoped memberships in one batch; conflicts never inflate the count."""
        if not valid_id(group_id) or any(not valid_id(value) for value in domain_ids):
            raise ValueError("invalid group or domain ids")
        if not domain_ids:
            return 0
        owned = (
            select(UserDomain.id, DomainGroup.id)
            .select_from(UserDomain)
            .join(DomainGroup, DomainGroup.user_id == UserDomain.user_id)
            .where(
                UserDomain.user_id == user_id,
                UserDomain.id.in_(domain_ids),
                DomainGroup.id == group_id,
                DomainGroup.user_id == user_id,
            )
            .order_by(UserDomain.id)
        )
        result = await self.session.execute(
            pg_insert(UserDomainGroup)
            .from_select(["user_domain_id", "group_id"], owned)
            .on_conflict_do_nothing(
                index_elements=[UserDomainGroup.user_domain_id, UserDomainGroup.group_id]
            )
            .returning(UserDomainGroup.user_domain_id)
        )
        changed = len(result.scalars().all())
        await self.session.flush()
        return changed

    async def detach(self, user_id: int, group_id: int, user_domain_id: int) -> bool:
        """Отвязывает домен от группы (scoped по user_id группы)."""
        grp = await self.get(user_id, group_id)
        if not grp:
            return False
        if not valid_id(user_domain_id):
            return False
        owned = await self.session.scalar(
            select(UserDomain.id).where(
                UserDomain.id == user_domain_id, UserDomain.user_id == user_id
            )
        )
        if owned is None:
            return False
        stmt = delete(UserDomainGroup).where(
            UserDomainGroup.group_id == group_id,
            UserDomainGroup.user_domain_id == user_domain_id,
        )
        result = cast(CursorResult[Any], await self.session.execute(stmt))
        await self.session.flush()
        return (result.rowcount or 0) > 0

    async def get_groups_for_domain(
        self, user_id: int, user_domain_id: int
    ) -> Sequence[DomainGroup]:
        """Список групп для конкретного user_domain (scoped)."""
        stmt = (
            select(DomainGroup)
            .join(UserDomainGroup, UserDomainGroup.group_id == DomainGroup.id)
            .where(
                DomainGroup.user_id == user_id,
                UserDomainGroup.user_domain_id == user_domain_id,
            )
            .order_by(DomainGroup.name)
        )
        res = await self.session.execute(stmt)
        return res.scalars().all()

    async def list_user_domain_ids_in_group(self, user_id: int, group_id: int) -> list[int]:
        """Список user_domain_id в группе (с проверкой владения группой)."""
        grp = await self.get(user_id, group_id)
        if not grp:
            return []
        stmt = select(UserDomainGroup.user_domain_id).where(UserDomainGroup.group_id == group_id)
        res = await self.session.execute(stmt)
        return [int(r[0]) for r in res.all()]

    async def groups_by_user_domain_ids(self, ud_ids: list[int]) -> dict[int, list[int]]:
        """Batch: ud_id -> list[group_id] (no user scope here, caller ensures)."""
        if not ud_ids:
            return {}
        stmt = select(UserDomainGroup.user_domain_id, UserDomainGroup.group_id).where(
            UserDomainGroup.user_domain_id.in_(ud_ids)
        )
        res = await self.session.execute(stmt)
        out: dict[int, list[int]] = {}
        for udid, gid in res.all():
            out.setdefault(int(udid), []).append(int(gid))
        return out
