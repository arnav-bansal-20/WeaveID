"""Pure escrow transition table. No I/O — trivially unit-testable over the full 8x8 state matrix."""

from __future__ import annotations

from app.core.errors import Conflict, Forbidden
from app.models.enums import EscrowState

S = EscrowState

# (from_state, to_state) -> roles allowed to trigger this transition
ALLOWED_TRANSITIONS: dict[tuple[EscrowState, EscrowState], frozenset[str]] = {
    (S.CREATED, S.FUNDED): frozenset({"buyer", "system"}),
    (S.FUNDED, S.YARN_RELEASED): frozenset({"buyer"}),
    (S.YARN_RELEASED, S.PROGRESS_SUBMITTED): frozenset({"weaver"}),
    (S.PROGRESS_SUBMITTED, S.DELIVERED_VERIFIED): frozenset({"buyer"}),
    (S.DELIVERED_VERIFIED, S.RELEASED): frozenset({"buyer"}),
    # Cancellation is only permitted before yarn is released (or by admin when resolving a dispute).
    (S.CREATED, S.CANCELLED): frozenset({"buyer", "weaver"}),
    (S.FUNDED, S.CANCELLED): frozenset({"buyer", "weaver"}),
    # Either party can freeze an active funded commission into DISPUTED.
    (S.FUNDED, S.DISPUTED): frozenset({"buyer", "weaver"}),
    (S.YARN_RELEASED, S.DISPUTED): frozenset({"buyer", "weaver"}),
    (S.PROGRESS_SUBMITTED, S.DISPUTED): frozenset({"buyer", "weaver"}),
    (S.DELIVERED_VERIFIED, S.DISPUTED): frozenset({"buyer", "weaver"}),
    # Only an admin can exit DISPUTED.
    (S.DISPUTED, S.RELEASED): frozenset({"admin"}),
    (S.DISPUTED, S.CANCELLED): frozenset({"admin"}),
}

TERMINAL_STATES: frozenset[EscrowState] = frozenset({S.RELEASED, S.CANCELLED})


def assert_transition_allowed(current: EscrowState | str, target: EscrowState, actor_role: str) -> None:
    cur = EscrowState(current)
    allowed_roles = ALLOWED_TRANSITIONS.get((cur, target))
    if allowed_roles is None:
        raise Conflict(f"illegal escrow transition {cur.value} -> {target.value}", code="illegal_transition")
    if actor_role not in allowed_roles:
        raise Forbidden(f"role '{actor_role}' cannot transition {cur.value} -> {target.value}")
