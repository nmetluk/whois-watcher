"""Validated, scoped batch mutations; the caller owns the business transaction."""

from dataclasses import dataclass
from typing import Literal

from src.config.limits import Limits
from src.db.repositories import DomainRepository, GroupRepository
from src.utils.database_ids import valid_id

BulkAction = Literal["delete", "add_to_group"]


class BulkValidationError(ValueError):
    def __init__(self, code: str, status: int = 400) -> None:
        super().__init__(code)
        self.code = code
        self.status = status


class BulkNotFoundError(LookupError):
    """Foreign and missing target groups are deliberately indistinguishable."""


@dataclass(frozen=True, slots=True)
class BulkRequest:
    action: BulkAction
    ids: tuple[int, ...]
    requested: int
    group_id: int | None = None

    @classmethod
    def parse(cls, payload: object, limits: Limits) -> "BulkRequest":
        if not isinstance(payload, dict):
            raise BulkValidationError("invalid_payload")
        if payload.keys() - {"action", "ids", "group_id"}:
            raise BulkValidationError("invalid_payload")
        raw_action = payload.get("action")
        if not isinstance(raw_action, str):
            raise BulkValidationError("invalid_action")
        action: BulkAction
        if raw_action.strip() == "delete":
            action = "delete"
        elif raw_action.strip() == "add_to_group":
            action = "add_to_group"
        else:
            raise BulkValidationError("invalid_action")
        allowed = {"action", "ids"} | ({"group_id"} if action == "add_to_group" else set())
        if payload.keys() - allowed:
            raise BulkValidationError("invalid_payload")
        raw_ids = payload.get("ids")
        if not isinstance(raw_ids, list):
            raise BulkValidationError("invalid_ids")
        if len(raw_ids) > limits.webapp_bulk_max_ids:
            raise BulkValidationError("batch_too_large", 413)
        if any(not valid_id(value) for value in raw_ids):
            raise BulkValidationError("invalid_ids")
        gid = payload.get("group_id")
        if action == "add_to_group" and not valid_id(gid):
            raise BulkValidationError("invalid_group_id")
        return cls(action, tuple(dict.fromkeys(raw_ids)), len(raw_ids), gid)


class WebAppBulkService:
    def __init__(self, domains: DomainRepository, groups: GroupRepository) -> None:
        self.domains = domains
        self.groups = groups

    async def execute(self, user_id: int, request: BulkRequest) -> int:
        if request.action == "delete":
            return await self.domains.bulk_remove_by_ids(user_id, request.ids)
        assert request.group_id is not None
        if await self.groups.get(user_id, request.group_id) is None:
            raise BulkNotFoundError
        return await self.groups.bulk_attach(user_id, request.group_id, request.ids)
