"""Assembly BOM schemas for request/response models."""

from typing import Optional, List, Literal
from uuid import UUID
from decimal import Decimal
from pydantic import BaseModel, Field, ConfigDict, condecimal


class BomPutItemIn(BaseModel):
    """Single BOM item for PUT request."""
    child_part_no: str = Field(..., description="Child part number")
    quantity: condecimal(gt=0, max_digits=12, decimal_places=3) = Field(
        ..., 
        description="Quantity required"
    )
    
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "child_part_no": "P1001",
                "quantity": 2.5
            }
        }
    )


class BomPutIn(BaseModel):
    """Request model for replacing entire BOM."""
    items: List[BomPutItemIn] = Field(..., description="List of BOM items")
    
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "items": [
                    {"child_part_no": "P1001", "quantity": 2.0},
                    {"child_part_no": "P1002", "quantity": 4.0},
                    {"child_part_no": "A2002", "quantity": 1.0}
                ]
            }
        }
    )


class BomPatchOpIn(BaseModel):
    """Single operation for PATCH request."""
    op: Literal["add", "update", "remove"] = Field(..., description="Operation type")
    child_part_no: str = Field(..., description="Child part number")
    quantity: Optional[condecimal(gt=0, max_digits=12, decimal_places=3)] = Field(
        None, 
        description="Quantity (required for add/update, ignored for remove)"
    )
    
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {"op": "add", "child_part_no": "P1003", "quantity": 3.0},
                {"op": "update", "child_part_no": "P1002", "quantity": 6.0},
                {"op": "remove", "child_part_no": "P1001"}
            ]
        }
    )


class BomPatchIn(BaseModel):
    """Request model for incremental BOM updates."""
    ops: List[BomPatchOpIn] = Field(..., description="List of operations to apply")
    
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "ops": [
                    {"op": "add", "child_part_no": "P1003", "quantity": 3.0},
                    {"op": "update", "child_part_no": "P1002", "quantity": 6.0},
                    {"op": "remove", "child_part_no": "P1001"}
                ]
            }
        }
    )


class BomItemOut(BaseModel):
    """Single BOM item in response."""
    child_id: UUID = Field(..., description="Child part UUID")
    child_part_no: str = Field(..., description="Child part number")
    child_type: Literal["CTL", "ASSEMBLY"] = Field(..., description="Child part type")
    quantity: Decimal = Field(..., description="Quantity required")
    
    model_config = ConfigDict(from_attributes=True)


class BomOut(BaseModel):
    """Response model for BOM operations."""
    assembly_id: UUID = Field(..., description="Assembly part UUID")
    assembly_part_no: str = Field(..., description="Assembly part number")
    items: List[BomItemOut] = Field(..., description="List of BOM items")
    
    model_config = ConfigDict(from_attributes=True)


class BomTreeItemOut(BomItemOut):
    """BOM item with optional nested children for tree view."""
    children: Optional[List["BomTreeItemOut"]] = Field(
        None, 
        description="Nested children (only if expandDepth > 1)"
    )
    
    model_config = ConfigDict(from_attributes=True)


class BomTreeOut(BaseModel):
    """Response model for nested BOM tree."""
    assembly_id: UUID = Field(..., description="Assembly part UUID")
    assembly_part_no: str = Field(..., description="Assembly part number")
    depth: int = Field(..., description="Expansion depth used")
    items: List[BomTreeItemOut] = Field(..., description="List of BOM items with nesting")
    
    model_config = ConfigDict(from_attributes=True)


# Update forward references
BomTreeItemOut.model_rebuild() 