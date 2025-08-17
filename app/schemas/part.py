from datetime import datetime
from decimal import Decimal
from typing import Optional, Union, Literal, Annotated, List
from uuid import UUID
from pydantic import BaseModel, Field, ConfigDict, constr, condecimal, conint, Discriminator, field_validator
from app.db.models import PartType


class PartBase(BaseModel):
    """Base Part schema with common fields."""
    part_no: constr(strip_whitespace=True, min_length=1) = Field(..., description="Unique part number")
    description: constr(strip_whitespace=True, min_length=1) = Field(..., description="Part description")
    part_type: Literal["CTL", "ASSEMBLY"] = Field(..., description="Type of part")
    part_weight: Optional[condecimal(max_digits=12, decimal_places=3)] = Field(None, description="Part weight")


class PartCreateCTL(PartBase):
    """Schema for creating a CTL part."""
    part_type: Literal["CTL"] = Field(default="CTL", description="Part type - CTL")
    
    # Required CTL-specific fields
    section: str = Field(..., description="Section specification")
    thickness: condecimal(max_digits=8, decimal_places=3) = Field(..., gt=0, description="Material thickness")
    cut_length_mm: conint(ge=0) = Field(..., description="Cut length in millimeters")


class BomItemCreate(BaseModel):
    """Schema for BOM item creation within assembly creation."""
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


class PartCreateAssembly(PartBase):
    """Schema for creating an Assembly part."""
    part_type: Literal["ASSEMBLY"] = Field(default="ASSEMBLY", description="Part type - Assembly")
    
    # Optional BOM items for creating assembly with BOM in single request
    bom_items: Optional[List[BomItemCreate]] = Field(
        None, 
        description="Optional BOM items to create with the assembly"
    )
    
    # Assembly parts should not have CTL-only fields
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "part_no": "ASSY-001",
                    "description": "Main Assembly",
                    "part_type": "ASSEMBLY",
                    "part_weight": 15.500
                },
                {
                    "part_no": "ASSY-002",
                    "description": "Assembly with BOM",
                    "part_type": "ASSEMBLY", 
                    "part_weight": 25.750,
                    "bom_items": [
                        {"child_part_no": "P1001", "quantity": 2.0},
                        {"child_part_no": "P1002", "quantity": 1.5}
                    ]
                }
            ]
        }
    )


def get_part_type(v):
    """Discriminator function for PartCreate union."""
    if isinstance(v, dict):
        return v.get("part_type")
    return getattr(v, "part_type", None)


# Discriminated union for part creation
PartCreate = Annotated[
    Union[PartCreateCTL, PartCreateAssembly],
    Discriminator(get_part_type)
]


class PartUpdate(BaseModel):
    """Schema for updating an existing part."""
    part_no: Optional[constr(strip_whitespace=True, min_length=1)] = Field(None, description="Part number")
    description: Optional[constr(strip_whitespace=True, min_length=1)] = Field(None, description="Description")
    part_weight: Optional[condecimal(max_digits=12, decimal_places=3)] = Field(None, description="Part weight")
    
    # CTL-specific fields (optional for updates)
    section: Optional[str] = Field(None, description="Section specification")
    thickness: Optional[condecimal(max_digits=8, decimal_places=3)] = Field(None, gt=0, description="Thickness")
    cut_length_mm: Optional[conint(ge=0)] = Field(None, description="Cut length in millimeters")
    
    # Assembly-specific fields (optional for updates)
    bom_items: Optional[List[BomItemCreate]] = Field(
        None, 
        description="Optional BOM items to replace existing BOM (only for assembly parts)"
    )
    
    # Required version for optimistic locking
    version: int = Field(..., description="Current version for optimistic locking")
    
    model_config = ConfigDict(
        # Explicitly forbid part_type changes
        json_schema_extra={
            "properties": {
                "part_type": {"not": {}}
            },
            "examples": [
                {
                    "part_no": "IU522476-UPDATED",
                    "description": "Updated Small Bracket",
                    "part_weight": 2.500,
                    "section": "60x60",
                    "thickness": 5.000,
                    "cut_length_mm": 250,
                    "version": 2
                },
                {
                    "part_no": "ASSY-001-UPDATED",
                    "description": "Updated Main Assembly",
                    "part_weight": 20.000,
                    "bom_items": [
                        {"child_part_no": "P1001", "quantity": 3.0},
                        {"child_part_no": "P1002", "quantity": 2.0}
                    ],
                    "version": 3
                }
            ]
        }
    )


class PartOut(BaseModel):
    """Schema for Part response."""
    id: UUID = Field(..., description="Unique part identifier")
    part_no: str = Field(..., description="Part number")
    description: str = Field(..., description="Part description")
    part_type: str = Field(..., description="Part type")
    part_weight: Optional[Decimal] = Field(None, description="Part weight")
    
    # CTL-specific fields (null for Assembly parts)
    section: Optional[str] = Field(None, description="Section specification")
    thickness: Optional[Decimal] = Field(None, description="Material thickness")
    cut_length_mm: Optional[int] = Field(None, description="Cut length in millimeters")
    
    # Audit fields
    created_at: datetime = Field(..., description="Creation timestamp")
    updated_at: Optional[datetime] = Field(None, description="Last update timestamp")
    version: int = Field(..., description="Current version")
    
    @field_validator('part_type', mode='before')
    @classmethod
    def validate_part_type(cls, v):
        """Convert PartType enum to string."""
        if isinstance(v, PartType):
            return v.value
        return v
    
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "examples": [
                {
                    "id": "123e4567-e89b-12d3-a456-426614174000",
                    "part_no": "IU522476",
                    "description": "Small Bracket",
                    "part_type": "CTL",
                    "part_weight": 2.450,
                    "section": "50x50",
                    "thickness": 4.000,
                    "cut_length_mm": 224,
                    "created_at": "2025-08-16T12:00:00Z",
                    "updated_at": "2025-08-16T12:30:00Z",
                    "version": 1
                }
            ]
        }
    )


class PartsPage(BaseModel):
    """Schema for paginated parts response."""
    items: list[PartOut] = Field(..., description="List of parts")
    page: int = Field(..., description="Current page number")
    page_size: int = Field(..., description="Number of items per page")
    total: int = Field(..., description="Total number of items")
    
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "items": [
                        {
                            "id": "123e4567-e89b-12d3-a456-426614174000",
                            "part_no": "IU522476",
                            "description": "Small Bracket",
                            "part_type": "CTL",
                            "part_weight": 2.450,
                            "section": "50x50",
                            "thickness": 4.000,
                            "cut_length_mm": 224,
                            "created_at": "2025-08-16T12:00:00Z",
                            "updated_at": "2025-08-16T12:30:00Z",
                            "version": 1
                        }
                    ],
                    "page": 1,
                    "page_size": 10,
                    "total": 1
                }
            ]
        }
    ) 