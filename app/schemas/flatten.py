"""BOM flattening schemas for request/response models."""

from typing import Optional, List, Literal, Dict, Any
from uuid import UUID
from decimal import Decimal
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict, condecimal


class FlattenItemOut(BaseModel):
    """Single flattened CTL part with aggregated quantity."""
    part_id: UUID = Field(..., description="CTL part UUID")
    part_no: str = Field(..., description="CTL part number")
    description: str = Field(..., description="CTL part description")
    total_qty: condecimal(max_digits=18, decimal_places=6) = Field(
        ..., 
        description="Aggregated total quantity across all paths"
    )
    
    model_config = ConfigDict(from_attributes=True)


class FlattenTreeNodeOut(BaseModel):
    """Tree node for diagnostic traversal visualization."""
    id: UUID = Field(..., description="Part UUID")
    part_no: str = Field(..., description="Part number")
    type: Literal["CTL", "ASSEMBLY"] = Field(..., description="Part type")
    qty: condecimal(max_digits=18, decimal_places=6) = Field(
        ..., 
        description="Quantity at this level"
    )
    children: Optional[List["FlattenTreeNodeOut"]] = Field(
        None, 
        description="Child nodes (None for CTL parts)"
    )
    
    model_config = ConfigDict(from_attributes=True)


class FlattenMetaOut(BaseModel):
    """Metadata about the flattening operation."""
    computed_at: datetime = Field(..., description="When the computation was performed")
    max_depth: int = Field(..., description="Maximum depth used for traversal")
    include_tree: bool = Field(..., description="Whether diagnostic tree was included")
    
    model_config = ConfigDict(from_attributes=True)


class FlattenOut(BaseModel):
    """Response model for BOM flattening operation."""
    assembly_id: UUID = Field(..., description="Assembly part UUID")
    assembly_part_no: str = Field(..., description="Assembly part number")
    items: List[FlattenItemOut] = Field(..., description="Flattened CTL parts with totals")
    page: Optional[int] = Field(None, description="Current page (if paginated)")
    page_size: Optional[int] = Field(None, description="Items per page (if paginated)")
    total: int = Field(..., description="Total number of unique CTL parts")
    meta: FlattenMetaOut = Field(..., description="Computation metadata")
    tree: Optional[FlattenTreeNodeOut] = Field(
        None, 
        description="Diagnostic traversal tree (only if includeTree=true)"
    )
    
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "assembly_id": "uuid",
                "assembly_part_no": "A2001",
                "items": [
                    {
                        "part_id": "uuid1",
                        "part_no": "P1001",
                        "description": "Steel Section A",
                        "total_qty": 10.0
                    },
                    {
                        "part_id": "uuid2", 
                        "part_no": "P1002",
                        "description": "Plate B",
                        "total_qty": 4.0
                    }
                ],
                "page": 1,
                "page_size": 10,
                "total": 2,
                "meta": {
                    "computed_at": "2025-08-16T12:00:00Z",
                    "max_depth": 50,
                    "include_tree": False
                },
                "tree": None
            }
        }
    )


# Update forward references
FlattenTreeNodeOut.model_rebuild() 