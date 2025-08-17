from datetime import datetime
from decimal import Decimal
from typing import Optional, TYPE_CHECKING
from uuid import UUID
from pydantic import BaseModel, Field, ConfigDict, condecimal

if TYPE_CHECKING:
    from app.schemas.part import PartOut


class AssemblyBOMItemBase(BaseModel):
    """Base AssemblyBOMItem schema with common fields."""
    parent_part_id: UUID
    child_part_id: UUID
    quantity: condecimal(max_digits=12, decimal_places=3) = Field(..., gt=0)


class AssemblyBOMItemCreate(AssemblyBOMItemBase):
    """Schema for creating a new BOM item."""
    pass


class AssemblyBOMItemUpdate(BaseModel):
    """Schema for updating an existing BOM item."""
    quantity: Optional[condecimal(max_digits=12, decimal_places=3)] = Field(None, gt=0)


class AssemblyBOMItemResponse(AssemblyBOMItemBase):
    """Schema for AssemblyBOMItem response."""
    id: UUID
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    model_config = ConfigDict(from_attributes=True)


class AssemblyBOMItemWithPartsResponse(AssemblyBOMItemResponse):
    """Schema for BOM item response with nested part information."""
    parent_part: "PartOut"
    child_part: "PartOut"
    
    model_config = ConfigDict(from_attributes=True)


class AssemblyBOMListResponse(BaseModel):
    """Schema for paginated BOM list response."""
    bom_items: list[AssemblyBOMItemResponse]
    total: int
    page: int
    page_size: int
    
    model_config = ConfigDict(from_attributes=True) 