"""Domain enumerations shared across models, schemas, and services."""

from __future__ import annotations

from enum import StrEnum


class Role(StrEnum):
    WEAVER = "weaver"
    BUYER = "buyer"
    ADMIN = "admin"


class ImagePurpose(StrEnum):
    LISTING = "listing"
    FINGERPRINT = "fingerprint"
    PROGRESS = "progress"
    DELIVERY = "delivery"


class ListingStatus(StrEnum):
    DRAFT = "draft"
    APPROVED = "approved"
    PUBLISHED = "published"
    ARCHIVED = "archived"


class FingerprintStatus(StrEnum):
    ACTIVE = "active"
    REVOKED = "revoked"


class NegotiationStatus(StrEnum):
    OPEN = "open"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    EXPIRED = "expired"


class EscrowState(StrEnum):
    CREATED = "CREATED"
    FUNDED = "FUNDED"
    YARN_RELEASED = "YARN_RELEASED"
    PROGRESS_SUBMITTED = "PROGRESS_SUBMITTED"
    DELIVERED_VERIFIED = "DELIVERED_VERIFIED"
    RELEASED = "RELEASED"
    CANCELLED = "CANCELLED"
    DISPUTED = "DISPUTED"


class PaymentKind(StrEnum):
    FUND = "fund"
    RELEASE = "release"
    REFUND = "refund"


class PaymentStatus(StrEnum):
    PENDING = "pending"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class DisputeStatus(StrEnum):
    OPEN = "open"
    RESOLVED_RELEASE = "resolved_release"
    RESOLVED_REFUND = "resolved_refund"


class AgentActionKind(StrEnum):
    LISTING_DRAFT = "listing_draft"
    PRICE_SUGGESTION = "price_suggestion"
    OUTREACH = "outreach"
    COUNTER_OFFER = "counter_offer"


class AgentActionStatus(StrEnum):
    PROPOSED = "proposed"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXECUTED = "executed"
