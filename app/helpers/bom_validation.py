"""BOM validation helpers for Assembly BOM operations."""

from typing import List, Dict, Any, Set
from uuid import UUID
from decimal import Decimal
from app.helpers.errors import ValidationError, UnknownChildError


def validate_no_duplicates(child_ids: List[UUID]) -> None:
    """
    Validate that there are no duplicate child IDs in the BOM.
    
    Args:
        child_ids: List of child part IDs
        
    Raises:
        ValidationError: If duplicates are found
    """
    seen = set()
    duplicates = set()
    
    for child_id in child_ids:
        if child_id in seen:
            duplicates.add(child_id)
        seen.add(child_id)
    
    if duplicates:
        raise ValidationError(
            f"Duplicate child parts found in BOM",
            {"duplicate_ids": [str(d) for d in duplicates]}
        )


def validate_no_self_reference(parent_id: UUID, child_ids: List[UUID]) -> None:
    """
    Validate that the parent doesn't reference itself as a child.
    
    Args:
        parent_id: Parent part ID
        child_ids: List of child part IDs
        
    Raises:
        ValidationError: If self-reference is found
    """
    if parent_id in child_ids:
        raise ValidationError(
            "Self-reference detected: assembly cannot contain itself as a child",
            {"parent_id": str(parent_id)}
        )


def validate_quantities(rows: List[Dict[str, Any]]) -> None:
    """
    Validate that all quantities are positive.
    
    Args:
        rows: List of BOM rows with quantity field
        
    Raises:
        ValidationError: If invalid quantities are found
    """
    invalid_quantities = []
    
    for i, row in enumerate(rows):
        quantity = row.get("quantity")
        if quantity is None or quantity <= 0:
            invalid_quantities.append({
                "index": i,
                "quantity": str(quantity) if quantity is not None else "null"
            })
    
    if invalid_quantities:
        raise ValidationError(
            "Invalid quantities found: all quantities must be positive",
            {"invalid_quantities": invalid_quantities}
        )


def validate_children_exist(resolved_map: Dict[str, Any], requested_part_nos: List[str]) -> None:
    """
    Validate that all requested child parts exist.
    
    Args:
        resolved_map: Map of part_no -> Part from database lookup
        requested_part_nos: List of part numbers that were requested
        
    Raises:
        UnknownChildError: If any child parts don't exist
    """
    missing_parts = []
    
    for part_no in requested_part_nos:
        if part_no not in resolved_map:
            missing_parts.append(part_no)
    
    if missing_parts:
        raise UnknownChildError(
            missing_parts,
            {"missing_part_nos": missing_parts}
        )


def validate_patch_operations(ops: List[Dict[str, Any]]) -> None:
    """
    Validate PATCH operations structure and requirements.
    
    Args:
        ops: List of patch operations
        
    Raises:
        ValidationError: If operations are invalid
    """
    errors = []
    
    for i, op in enumerate(ops):
        op_type = op.get("op")
        child_part_no = op.get("child_part_no")
        quantity = op.get("quantity")
        
        # Validate operation type
        if op_type not in ["add", "update", "remove"]:
            errors.append({
                "index": i,
                "field": "op",
                "error": f"Invalid operation '{op_type}'. Must be 'add', 'update', or 'remove'"
            })
        
        # Validate child_part_no is present
        if not child_part_no:
            errors.append({
                "index": i,
                "field": "child_part_no",
                "error": "child_part_no is required"
            })
        
        # Validate quantity for add/update operations
        if op_type in ["add", "update"]:
            if quantity is None:
                errors.append({
                    "index": i,
                    "field": "quantity",
                    "error": f"quantity is required for '{op_type}' operation"
                })
            elif quantity <= 0:
                errors.append({
                    "index": i,
                    "field": "quantity",
                    "error": "quantity must be positive"
                })
    
    if errors:
        raise ValidationError(
            "Invalid PATCH operations",
            {"operation_errors": errors}
        )


def validate_bom_structure(parent_id: UUID, bom_items: List[Dict[str, Any]]) -> None:
    """
    Comprehensive validation of BOM structure.
    
    Args:
        parent_id: Parent assembly ID
        bom_items: List of BOM items with child_id and quantity
        
    Raises:
        ValidationError: If validation fails
    """
    if not bom_items:
        return  # Empty BOM is valid
    
    # Extract child IDs
    child_ids = [item["child_id"] for item in bom_items]
    
    # Run all validations
    validate_no_duplicates(child_ids)
    validate_no_self_reference(parent_id, child_ids)
    validate_quantities(bom_items) 