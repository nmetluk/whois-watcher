"""Typed identity of one reservation, never a proof of completed observation."""

from dataclasses import dataclass
from uuid import UUID

from src.domain_history.vocabulary import Subsystem


@dataclass(frozen=True)
class ObservationToken:
    subsystem: Subsystem
    domain: str
    generation: UUID
    order: int
    id: UUID

    def __post_init__(self) -> None:
        if (
            not isinstance(self.order, int)
            or isinstance(self.order, bool)
            or not 0 < self.order < 2**63
        ):
            raise ValueError("observation_order")
        if not isinstance(self.generation, UUID) or not isinstance(self.id, UUID):
            raise ValueError("observation_identity")
