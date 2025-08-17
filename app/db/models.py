import uuid
from enum import Enum as PyEnum
from sqlalchemy import Column, Integer, String, DateTime, Numeric, Text, ForeignKey, Index, CheckConstraint
from sqlalchemy.sql import func
from sqlalchemy.dialects.postgresql import UUID, ENUM
from sqlalchemy.orm import relationship
from app.db.database import Base


class PartType(PyEnum):
    """Enum for part types."""
    CTL = "CTL"
    ASSEMBLY = "ASSEMBLY"


# Create PostgreSQL ENUM type
part_type_enum = ENUM(PartType, name="part_type_enum", create_type=False)


class Part(Base):
    """Part model for both CTL and Assembly parts."""
    __tablename__ = "parts"

    # Primary Key
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    
    # Core fields
    part_no = Column(Text, unique=True, nullable=False, index=True)
    description = Column(Text, nullable=False)
    part_type = Column(part_type_enum, nullable=False)
    part_weight = Column(Numeric(12, 3), nullable=True)
    
    # CTL-specific fields (nullable for Assembly parts)
    section = Column(Text, nullable=True)
    thickness = Column(Numeric(8, 3), nullable=True)
    cut_length_mm = Column(Integer, nullable=True)
    
    # Audit fields
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), nullable=True)
    version = Column(Integer, default=1, nullable=False)
    
    # Relationships
    # Parts that use this part as a component (this part is a child)
    parent_bom_items = relationship(
        "AssemblyBOMItem",
        foreign_keys="[AssemblyBOMItem.child_part_id]",
        back_populates="child_part",
        cascade="all, delete-orphan"
    )
    
    # Parts that this assembly uses (this part is a parent)
    child_bom_items = relationship(
        "AssemblyBOMItem",
        foreign_keys="[AssemblyBOMItem.parent_part_id]",
        back_populates="parent_part",
        cascade="all, delete-orphan"
    )
    
    # Indexes
    __table_args__ = (
        Index('idx_part_type_part_no', 'part_type', 'part_no'),
        CheckConstraint(
            "part_weight IS NULL OR part_weight > 0",
            name="check_part_weight_positive"
        ),
        CheckConstraint(
            "thickness IS NULL OR thickness > 0",
            name="check_thickness_positive"
        ),
        CheckConstraint(
            "cut_length_mm IS NULL OR cut_length_mm > 0",
            name="check_cut_length_positive"
        ),
    )

    def __repr__(self):
        return f"<Part(part_no='{self.part_no}', type='{self.part_type}')>"


class AssemblyBOMItem(Base):
    """Assembly Bill of Materials item model."""
    __tablename__ = "assembly_bom_items"

    # Primary Key
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    
    # Foreign Keys
    parent_part_id = Column(
        UUID(as_uuid=True),
        ForeignKey("parts.id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )
    child_part_id = Column(
        UUID(as_uuid=True),
        ForeignKey("parts.id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )
    
    # Quantity
    quantity = Column(Numeric(12, 3), nullable=False)
    
    # Audit fields
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), nullable=True)
    
    # Relationships
    parent_part = relationship(
        "Part",
        foreign_keys=[parent_part_id],
        back_populates="child_bom_items"
    )
    child_part = relationship(
        "Part",
        foreign_keys=[child_part_id],
        back_populates="parent_bom_items"
    )
    
    # Constraints and Indexes
    __table_args__ = (
        Index('idx_parent_part_id', 'parent_part_id'),
        Index('idx_child_part_id', 'child_part_id'),
        Index('idx_unique_parent_child', 'parent_part_id', 'child_part_id', unique=True),
        CheckConstraint(
            "quantity > 0",
            name="check_quantity_positive"
        ),
        CheckConstraint(
            "parent_part_id != child_part_id",
            name="check_no_self_reference"
        ),
    )

    def __repr__(self):
        return f"<AssemblyBOMItem(parent_id='{self.parent_part_id}', child_id='{self.child_part_id}', qty={self.quantity})>" 