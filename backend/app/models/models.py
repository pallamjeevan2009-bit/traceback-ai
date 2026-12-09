import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.database.session import Base
from app.database.types import VectorType


def utcnow():
    return datetime.now(timezone.utc)


def new_uuid() -> str:
    return str(uuid.uuid4())


class Organization(Base):
    __tablename__ = "organizations"

    id = Column(String(36), primary_key=True, default=new_uuid)
    organization_name = Column(String(200), nullable=False, unique=True, index=True)
    organization_type = Column(String(80), nullable=False, default="university")
    address = Column(String(300), nullable=False)
    city = Column(String(120), nullable=False, index=True)
    contact_email = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    users = relationship("User", back_populates="organization")
    found_items = relationship("FoundItem", back_populates="organization")
    lost_items = relationship("LostItem", back_populates="organization")


class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=new_uuid)
    full_name = Column(String(150), nullable=False)
    email = Column(String(255), nullable=False, unique=True, index=True)
    phone = Column(String(30), nullable=True)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(30), nullable=False, default="user", index=True)
    organization_id = Column(
        String(36), ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    email_verified = Column(Boolean, default=False, nullable=False)
    verification_token = Column(String(128), nullable=True)
    reset_token = Column(String(128), nullable=True)
    reset_token_expires = Column(DateTime(timezone=True), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    deletion_requested = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    organization = relationship("Organization", back_populates="users")
    lost_items = relationship("LostItem", back_populates="user", cascade="all, delete-orphan")
    found_items = relationship("FoundItem", back_populates="user", cascade="all, delete-orphan")
    notifications = relationship("Notification", back_populates="user", cascade="all, delete-orphan")


class Category(Base):
    __tablename__ = "categories"

    id = Column(String(36), primary_key=True, default=new_uuid)
    name = Column(String(100), nullable=False, unique=True, index=True)
    description = Column(String(255), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class LostItem(Base):
    __tablename__ = "lost_items"

    id = Column(String(36), primary_key=True, default=new_uuid)
    report_code = Column(String(32), nullable=False, unique=True, index=True)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    organization_id = Column(
        String(36), ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    item_name = Column(String(200), nullable=False)
    category = Column(String(100), nullable=False, index=True)
    description = Column(Text, nullable=False)
    colour = Column(String(80), nullable=False, index=True)
    brand = Column(String(100), nullable=True)
    distinctive_features = Column(Text, nullable=True)
    lost_location = Column(String(255), nullable=False)
    city = Column(String(120), nullable=False, index=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    lost_at = Column(DateTime(timezone=True), nullable=False, index=True)
    contact_preference = Column(String(40), nullable=False, default="in_app")
    ai_extracted_features = Column(JSON, nullable=True)
    status = Column(String(40), nullable=False, default="open", index=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", back_populates="lost_items")
    organization = relationship("Organization", back_populates="lost_items")
    matches = relationship("Match", back_populates="lost_item", cascade="all, delete-orphan")


class FoundItem(Base):
    __tablename__ = "found_items"

    id = Column(String(36), primary_key=True, default=new_uuid)
    report_code = Column(String(32), nullable=False, unique=True, index=True)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    organization_id = Column(
        String(36), ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    item_name = Column(String(200), nullable=False)
    category = Column(String(100), nullable=False, index=True)
    description = Column(Text, nullable=False)
    colour = Column(String(80), nullable=False, index=True)
    brand = Column(String(100), nullable=True)
    # Encrypted private identifying features never exposed to unverified users
    private_features = Column(Text, nullable=False)
    public_features = Column(Text, nullable=True)
    item_condition = Column(String(80), nullable=False, default="good")
    found_location = Column(String(255), nullable=False)
    city = Column(String(120), nullable=False, index=True)
    # Restricted storage location (only visible to finder, org staff, admin, assigned agent)
    storage_location = Column(String(255), nullable=False)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    found_at = Column(DateTime(timezone=True), nullable=False, index=True)
    ai_extracted_features = Column(JSON, nullable=True)
    status = Column(String(40), nullable=False, default="available", index=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", back_populates="found_items")
    organization = relationship("Organization", back_populates="found_items")
    matches = relationship("Match", back_populates="found_item", cascade="all, delete-orphan")


class ItemImage(Base):
    __tablename__ = "item_images"

    id = Column(String(36), primary_key=True, default=new_uuid)
    report_type = Column(String(20), nullable=False, index=True)  # "lost" or "found"
    report_id = Column(String(36), nullable=False, index=True)
    image_url = Column(String(500), nullable=False)
    public_id = Column(String(255), nullable=True)
    is_redacted = Column(Boolean, default=False, nullable=False)
    analysis_json = Column(JSON, nullable=True)
    image_embedding = Column(VectorType(512), nullable=True)
    uploaded_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    __table_args__ = (
        Index("ix_item_images_report", "report_type", "report_id"),
    )


class ItemEmbedding(Base):
    __tablename__ = "item_embeddings"

    id = Column(String(36), primary_key=True, default=new_uuid)
    report_type = Column(String(20), nullable=False)
    report_id = Column(String(36), nullable=False)
    text_embedding = Column(VectorType(384), nullable=True)
    image_embedding = Column(VectorType(512), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    __table_args__ = (
        UniqueConstraint("report_type", "report_id", name="uq_item_embeddings_report"),
        Index("ix_item_embeddings_report", "report_type", "report_id"),
    )


class Match(Base):
    __tablename__ = "matches"

    id = Column(String(36), primary_key=True, default=new_uuid)
    lost_item_id = Column(String(36), ForeignKey("lost_items.id", ondelete="CASCADE"), nullable=False, index=True)
    found_item_id = Column(String(36), ForeignKey("found_items.id", ondelete="CASCADE"), nullable=False, index=True)
    image_score = Column(Float, nullable=False, default=0.0)
    text_score = Column(Float, nullable=False, default=0.0)
    category_score = Column(Float, nullable=False, default=0.0)
    colour_score = Column(Float, nullable=False, default=0.0)
    location_score = Column(Float, nullable=False, default=0.0)
    time_score = Column(Float, nullable=False, default=0.0)
    feature_score = Column(Float, nullable=False, default=0.0)
    overall_score = Column(Float, nullable=False, default=0.0, index=True)
    confidence_tier = Column(String(40), nullable=False, default="Low Match")
    matching_attributes = Column(JSON, nullable=True)
    differences = Column(JSON, nullable=True)
    ai_explanation = Column(Text, nullable=True)
    status = Column(String(40), nullable=False, default="pending", index=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    lost_item = relationship("LostItem", back_populates="matches")
    found_item = relationship("FoundItem", back_populates="matches")
    verifications = relationship("OwnershipVerification", back_populates="match", cascade="all, delete-orphan")
    recovery_case = relationship("RecoveryCase", back_populates="match", uselist=False, cascade="all, delete-orphan")

    __table_args__ = (
        UniqueConstraint("lost_item_id", "found_item_id", name="uq_match_lost_found"),
    )


class OwnershipVerification(Base):
    __tablename__ = "ownership_verifications"

    id = Column(String(36), primary_key=True, default=new_uuid)
    match_id = Column(String(36), ForeignKey("matches.id", ondelete="CASCADE"), nullable=False, index=True)
    claimant_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    questions = Column(JSON, nullable=False)
    submitted_answers = Column(JSON, nullable=True)
    encrypted_reference_data = Column(Text, nullable=False)
    verification_status = Column(String(50), nullable=False, default="Pending Verification", index=True)
    confidence_score = Column(Float, nullable=True)
    ai_assessment = Column(JSON, nullable=True)
    attempts = Column(Integer, nullable=False, default=0)
    max_attempts = Column(Integer, nullable=False, default=3)
    reviewed_by = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reviewer_notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    match = relationship("Match", back_populates="verifications")
    claimant = relationship("User", foreign_keys=[claimant_id])
    reviewer = relationship("User", foreign_keys=[reviewed_by])


class RecoveryCase(Base):
    __tablename__ = "recovery_cases"

    id = Column(String(36), primary_key=True, default=new_uuid)
    case_code = Column(String(32), nullable=False, unique=True, index=True)
    match_id = Column(String(36), ForeignKey("matches.id", ondelete="CASCADE"), nullable=False, unique=True)
    claimant_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    finder_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    assigned_agent_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    handover_location = Column(String(255), nullable=True)
    suggested_locations = Column(JSON, nullable=True)
    scheduled_at = Column(DateTime(timezone=True), nullable=True)
    recovery_status = Column(String(50), nullable=False, default="Match Identified", index=True)
    claimant_confirmed = Column(Boolean, default=False, nullable=False)
    finder_confirmed = Column(Boolean, default=False, nullable=False)
    agent_confirmed = Column(Boolean, default=False, nullable=False)
    timeline = Column(JSON, nullable=False, default=list)
    messages = Column(JSON, nullable=False, default=list)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    match = relationship("Match", back_populates="recovery_case")
    claimant = relationship("User", foreign_keys=[claimant_id])
    finder = relationship("User", foreign_keys=[finder_id])
    assigned_agent = relationship("User", foreign_keys=[assigned_agent_id])


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(String(36), primary_key=True, default=new_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(200), nullable=False)
    message = Column(Text, nullable=False)
    notification_type = Column(String(60), nullable=False, index=True)
    related_entity_type = Column(String(40), nullable=True)
    related_entity_id = Column(String(36), nullable=True)
    dedup_key = Column(String(128), nullable=True, index=True)
    is_read = Column(Boolean, default=False, nullable=False, index=True)
    email_sent = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    user = relationship("User", back_populates="notifications")


class AgentLog(Base):
    __tablename__ = "agent_logs"

    id = Column(String(36), primary_key=True, default=new_uuid)
    agent_name = Column(String(100), nullable=False, index=True)
    action = Column(String(120), nullable=False)
    input_reference = Column(String(200), nullable=True)
    output_summary = Column(Text, nullable=True)
    execution_status = Column(String(40), nullable=False, default="success", index=True)
    execution_time_ms = Column(Float, nullable=False, default=0.0)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class FraudAlert(Base):
    __tablename__ = "fraud_alerts"

    id = Column(String(36), primary_key=True, default=new_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    report_type = Column(String(30), nullable=True)
    report_id = Column(String(36), nullable=True, index=True)
    risk_level = Column(String(30), nullable=False, default="medium", index=True)
    reason = Column(Text, nullable=False)
    review_status = Column(String(40), nullable=False, default="pending", index=True)
    reviewed_by = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    user = relationship("User", foreign_keys=[user_id])


class RevokedToken(Base):
    __tablename__ = "revoked_tokens"

    id = Column(String(36), primary_key=True, default=new_uuid)
    jti = Column(String(64), nullable=False, unique=True, index=True)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(String(36), primary_key=True, default=new_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    action = Column(String(120), nullable=False)
    resource_type = Column(String(60), nullable=True)
    resource_id = Column(String(64), nullable=True)
    details = Column(JSON, nullable=True)
    ip_address = Column(String(64), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
