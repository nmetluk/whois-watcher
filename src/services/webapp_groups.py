"""WebApp group DTOs and ownership rules, independent of HTTP."""

from typing import Any

from src.db.models import DomainGroup
from src.db.repositories import DomainRepository, GroupRepository
from src.utils.group_fields import group_fields, valid_id


class GroupNotFoundError(LookupError):
    pass


def group_dto(group: DomainGroup, count: int = 0) -> dict[str, Any]:
    return {
        "id": group.id,
        "name": group.name,
        "kind": group.kind,
        "color": group.color,
        "icon": group.icon,
        "count": count,
    }


class WebAppGroupsService:
    def __init__(self, groups: GroupRepository, domains: DomainRepository):
        self.groups = groups
        self.domains = domains

    async def require_group(self, uid: int, gid: int) -> DomainGroup:
        group = await self.groups.get(uid, gid) if valid_id(gid) else None
        if group is None:
            raise GroupNotFoundError("group not found")
        return group

    async def list(self, uid: int) -> list[dict[str, Any]]:
        return [group_dto(g, count) for g, count in await self.groups.list_with_counts(uid)]

    async def write(self, uid: int, payload: object, gid: int | None = None) -> dict[str, Any]:
        fields = group_fields(payload, create=gid is None)
        group: DomainGroup | None
        if gid is None:
            fields.setdefault("kind", "client")
            group = await self.groups.create(uid, **fields)
        else:
            await self.require_group(uid, gid)
            group = await self.groups.update(uid, gid, **fields)
            if group is None:
                raise GroupNotFoundError("group not found")
        return next((g for g in await self.list(uid) if g["id"] == group.id), group_dto(group))

    async def delete(self, uid: int, gid: int) -> None:
        await self.require_group(uid, gid)
        if not await self.groups.delete(uid, gid):
            raise GroupNotFoundError("group not found")

    async def membership(self, uid: int, gid: int, did: int, *, attach: bool) -> bool:
        await self.require_group(uid, gid)
        domain = await self.domains.get_by_id(uid, did) if valid_id(did) else None
        if domain is None:
            raise GroupNotFoundError("domain not found")
        operation = self.groups.attach if attach else self.groups.detach
        return await operation(uid, gid, did)
