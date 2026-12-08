"""Export all ORM models so SQLAlchemy and Alembic discover every table."""

from app.models.ai_approval import (
    ApprovalDecision,
    ApprovalRequest,
    ConversationMessage,
    ConversationSession,
    SimulatedOutreach,
)
from app.models.authentication import FabricFingerprint, VerificationRecord
from app.models.escrow import (
    Dispute,
    DisputeEvidence,
    EscrowAccount,
    EscrowMilestone,
    LocalNotification,
    MilestoneEvidence,
    OrderDelivery,
    TransactionEvent,
)
from app.models.marketplace import (
    BuyerMatch,
    BuyerRequirement,
    CatalogueItem,
    Negotiation,
    NegotiationOffer,
    Order,
    OrderEvent,
    OrderItem,
    Product,
    ProductImage,
    ProductInventory,
)
from app.models.user import ArtisanProfile, BuyerProfile, Role, User

__all__ = [
    "ApprovalDecision",
    "ApprovalRequest",
    "ArtisanProfile",
    "BuyerMatch",
    "BuyerProfile",
    "BuyerRequirement",
    "CatalogueItem",
    "ConversationMessage",
    "ConversationSession",
    "Dispute",
    "DisputeEvidence",
    "EscrowAccount",
    "EscrowMilestone",
    "FabricFingerprint",
    "LocalNotification",
    "MilestoneEvidence",
    "Negotiation",
    "NegotiationOffer",
    "Order",
    "OrderDelivery",
    "OrderEvent",
    "OrderItem",
    "Product",
    "ProductImage",
    "ProductInventory",
    "Role",
    "SimulatedOutreach",
    "TransactionEvent",
    "User",
    "VerificationRecord",
]
