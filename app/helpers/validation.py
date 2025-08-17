"""Validation helpers for Part domain logic."""

from typing import Dict, Any
from app.db.models import PartType
from app.helpers.errors import ValidationError


def validate_ctl_fields_on_create(data: Dict[str, Any]) -> None:
    """
    Validate that CTL part creation data has all required CTL fields.
    
    Args:
        data: Part creation data dictionary
        
    Raises:
        ValidationError: If required CTL fields are missing or invalid
    """
    if data.get("part_type") != PartType.CTL:
        return
    
    required_ctl_fields = ["section", "thickness", "cut_length_mm"]
    missing_fields = []
    
    for field in required_ctl_fields:
        if field not in data or data[field] is None:
            missing_fields.append(field)
    
    if missing_fields:
        raise ValidationError(
            f"CTL parts require the following fields: {', '.join(missing_fields)}",
            {"missing_fields": missing_fields}
        )
    
    # Validate field types and constraints
    if not isinstance(data.get("section"), str) or not data["section"].strip():
        raise ValidationError("CTL parts require a non-empty section")
    
    thickness = data.get("thickness")
    if thickness is not None and thickness <= 0:
        raise ValidationError("Thickness must be greater than 0")
    
    cut_length = data.get("cut_length_mm")
    if cut_length is not None and cut_length <= 0:
        raise ValidationError("Cut length must be greater than 0")


def validate_assembly_fields_on_create(data: Dict[str, Any]) -> None:
    """
    Validate that Assembly part creation data doesn't have CTL-only fields.
    
    Args:
        data: Part creation data dictionary
        
    Raises:
        ValidationError: If CTL-only fields are present for Assembly parts
    """
    if data.get("part_type") != PartType.ASSEMBLY:
        return
    
    ctl_only_fields = ["section", "thickness", "cut_length_mm"]
    invalid_fields = []
    
    for field in ctl_only_fields:
        if field in data and data[field] is not None:
            invalid_fields.append(field)
    
    if invalid_fields:
        raise ValidationError(
            f"Assembly parts cannot have CTL-only fields: {', '.join(invalid_fields)}",
            {"invalid_fields": invalid_fields}
        )


def validate_update_against_existing(existing_part, patch_data: Dict[str, Any]) -> None:
    """
    Validate update data against existing part constraints.
    
    Args:
        existing_part: Existing Part model instance
        patch_data: Update data dictionary
        
    Raises:
        ValidationError: If update violates part type constraints
    """
    # Prevent part_type changes
    if "part_type" in patch_data:
        raise ValidationError("Cannot change part_type of existing part")
    
    # If updating a CTL part, ensure CTL field consistency
    if existing_part.part_type == PartType.CTL:
        validate_ctl_update_fields(patch_data)
    
    # If updating an Assembly part, ensure no CTL fields are added
    elif existing_part.part_type == PartType.ASSEMBLY:
        validate_assembly_update_fields(patch_data)


def validate_ctl_update_fields(patch_data: Dict[str, Any]) -> None:
    """
    Validate CTL part update fields.
    
    Args:
        patch_data: Update data dictionary
        
    Raises:
        ValidationError: If CTL field values are invalid
    """
    # Validate thickness if provided
    if "thickness" in patch_data:
        thickness = patch_data["thickness"]
        if thickness is not None and thickness <= 0:
            raise ValidationError("Thickness must be greater than 0")
    
    # Validate cut_length_mm if provided
    if "cut_length_mm" in patch_data:
        cut_length = patch_data["cut_length_mm"]
        if cut_length is not None and cut_length <= 0:
            raise ValidationError("Cut length must be greater than 0")
    
    # Validate section if provided
    if "section" in patch_data:
        section = patch_data["section"]
        if section is not None and (not isinstance(section, str) or not section.strip()):
            raise ValidationError("Section must be a non-empty string")


def validate_assembly_update_fields(patch_data: Dict[str, Any]) -> None:
    """
    Validate Assembly part update fields.
    
    Args:
        patch_data: Update data dictionary
        
    Raises:
        ValidationError: If CTL-only fields are being added to Assembly part
    """
    ctl_only_fields = ["section", "thickness", "cut_length_mm"]
    invalid_fields = []
    
    for field in ctl_only_fields:
        if field in patch_data and patch_data[field] is not None:
            invalid_fields.append(field)
    
    if invalid_fields:
        raise ValidationError(
            f"Assembly parts cannot have CTL-only fields: {', '.join(invalid_fields)}",
            {"invalid_fields": invalid_fields}
        ) 