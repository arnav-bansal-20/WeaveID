"""Phase 3 service interface for simulated milestone-based escrow state machine."""

from __future__ import annotations

from typing import Protocol

ESCROW_MILESTONE_TYPES = (
    "ORDER_APPROVED",
    "ESCROW_FUNDED",
    "YARN_PAYMENT_RELEASED",
    "WEAVING_PROGRESS_SUBMITTED",
    "DELIVERY_VERIFIED",
    "FINAL_PAYMENT_RELEASED",
)


class EscrowServiceInterface(Protocol):
    def initialize_simulated_escrow(self, order_id: int, total_amount_paise: int) -> dict[str, object]:
        """Create a simulated escrow account and milestone schedule for an approved order."""
        ...

    def advance_milestone(
        self,
        escrow_account_id: int,
        milestone_type: str,
        actor_user_id: int,
        evidence_ref: str | None = None,
    ) -> dict[str, object]:
        """Advance a milestone and append an immutable TransactionEvent record."""
        ...


class UnimplementedEscrowService:
    """Placeholder implementation for Phase 2 foundation (no real payment transfers)."""

    def initialize_simulated_escrow(self, order_id: int, total_amount_paise: int) -> dict[str, object]:
        raise NotImplementedError("Full simulated escrow state machine will be implemented in Phase 3")

    def advance_milestone(
        self,
        escrow_account_id: int,
        milestone_type: str,
        actor_user_id: int,
        evidence_ref: str | None = None,
    ) -> dict[str, object]:
        raise NotImplementedError("Escrow milestone execution will be implemented in Phase 3")
