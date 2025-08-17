"""Parts handler containing business logic and transaction boundaries."""

from typing import Dict, Any
from uuid import UUID
from app.schemas.part import PartCreate, PartUpdate, PartOut, PartsPage, PartCreateAssembly, BomItemCreate
from app.db.models import PartType
from app.models.parts_manager import (
    list_parts as db_list_parts,
    get_part_by_id as db_get_part_by_id,
    create_part as db_create_part,
    update_part as db_update_part,
    delete_part as db_delete_part,
    is_part_referenced as db_is_part_referenced,
)
from app.helpers.errors import NotFoundError, VersionConflictError, ResourceConflictError
from app.helpers.validation import (
    validate_ctl_fields_on_create,
    validate_assembly_fields_on_create,
    validate_update_against_existing,
)
from app.helpers.pagination import sanitize_pagination_params

# Import assemblies functions for BOM handling
from app.models.assemblies_manager import (
    resolve_parts_by_numbers,
    replace_bom,
)
from app.helpers.bom_validation import (
    validate_children_exist,
    validate_bom_structure,
)
from app.helpers.graph import would_introduce_cycle
from app.helpers.errors import CycleDetectedError


async def list_parts(
    q: str = None,
    part_type: str = None,
    page: int = 1,
    page_size: int = 10,
    sort_by: str = "part_no",
    order: str = "asc"
) -> PartsPage:
    """
    List parts with filtering, sorting, and pagination.
    
    Args:
        q: Search query for part_no
        part_type: Filter by part type
        page: Page number
        page_size: Items per page
        sort_by: Sort field
        order: Sort order
        
    Returns:
        PartsPage with paginated results
    """
    # Sanitize pagination parameters
    page, page_size = sanitize_pagination_params(page, page_size)
    
    # Validate sort_by parameter
    allowed_sort_fields = ["part_no", "description", "updated_at"]
    if sort_by not in allowed_sort_fields:
        sort_by = "part_no"
    
    # Validate order parameter
    if order.lower() not in ["asc", "desc"]:
        order = "asc"
    
    # Get parts from database
    parts_list, total = await db_list_parts(
        q=q,
        part_type=part_type,
        page=page,
        page_size=page_size,
        sort_by=sort_by,
        order=order
    )
    
    # Convert to Pydantic models
    items = [PartOut.model_validate(part) for part in parts_list]
    
    return PartsPage(
        items=items,
        page=page,
        page_size=page_size,
        total=total
    )


async def create_part(payload: PartCreate) -> PartOut:
    """
    Create a new part with validation.
    For assembly parts, also creates BOM if bom_items are provided.
    
    Args:
        payload: Part creation data
        
    Returns:
        Created PartOut
        
    Raises:
        ValidationError: If validation fails
        DuplicatePartError: If part_no already exists
        CycleDetectedError: If BOM would create cycles
    """
    # Convert to dict for validation
    data = payload.model_dump()
    
    # Validate based on part type
    validate_ctl_fields_on_create(data)
    validate_assembly_fields_on_create(data)
    
    # Extract BOM items if this is an assembly with BOM
    bom_items = None
    if isinstance(payload, PartCreateAssembly) and payload.bom_items:
        bom_items = payload.bom_items
        # Remove bom_items from data before creating part
        data.pop('bom_items', None)
    
    # Create part in database
    part = await db_create_part(data)
    
    # If this is an assembly with BOM items, create the BOM
    if bom_items and part.part_type == PartType.ASSEMBLY:
        try:
            await _create_assembly_bom(part.id, bom_items)
        except Exception as e:
            # Log the error for debugging
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"Failed to create BOM for assembly {part.id}: {e}", exc_info=True)
            # Re-raise the exception so the client knows about the failure
            raise
    
    return PartOut.model_validate(part)


async def _create_assembly_bom(assembly_id: UUID, bom_items: list[BomItemCreate]) -> None:
    """
    Helper function to create BOM for a newly created assembly.
    
    Args:
        assembly_id: ID of the assembly
        bom_items: List of BOM items to create
        
    Raises:
        NotFoundError: If any child parts don't exist
        CycleDetectedError: If BOM would create cycles
        ValidationError: If BOM validation fails
    """
    # Extract part numbers and resolve to parts
    part_nos = [item.child_part_no for item in bom_items]
    resolved_parts = await resolve_parts_by_numbers(part_nos)
    
    # Validate all children exist
    validate_children_exist(resolved_parts, part_nos)
    
    # Build BOM items with resolved IDs
    new_bom_items = []
    for item in bom_items:
        part = resolved_parts[item.child_part_no]
        new_bom_items.append({
            "child_id": part.id,
            "quantity": item.quantity
        })
    
    # Validate BOM structure (duplicates, self-reference, quantities)
    validate_bom_structure(assembly_id, new_bom_items)
    
    # Check for cycles
    new_child_ids = {item["child_id"] for item in new_bom_items}
    if await would_introduce_cycle(assembly_id, new_child_ids):
        raise CycleDetectedError(
            f"Adding these children would create a cycle in the BOM hierarchy",
            {"assembly_id": str(assembly_id), "child_ids": [str(id) for id in new_child_ids]}
        )
    
    # Create BOM atomically
    new_items_tuples = [(item["child_id"], float(item["quantity"])) for item in new_bom_items]
    await replace_bom(assembly_id, new_items_tuples)


async def get_part(part_id: UUID) -> PartOut:
    """
    Get a part by ID.
    
    Args:
        part_id: Part UUID
        
    Returns:
        PartOut
        
    Raises:
        NotFoundError: If part not found
    """
    part = await db_get_part_by_id(part_id)
    if not part:
        raise NotFoundError(f"Part with ID {part_id} not found")
    
    return PartOut.model_validate(part)


async def update_part(part_id: UUID, payload: PartUpdate) -> PartOut:
    """
    Update a part with validation and optimistic locking.
    For assembly parts, also updates BOM if bom_items are provided.
    
    Args:
        part_id: Part UUID
        payload: Update data
        
    Returns:
        Updated PartOut
        
    Raises:
        NotFoundError: If part not found
        ValidationError: If validation fails
        VersionConflictError: If version mismatch
        CycleDetectedError: If BOM would create cycles
    """
    # First, get the existing part
    existing_part = await db_get_part_by_id(part_id)
    if not existing_part:
        raise NotFoundError(f"Part with ID {part_id} not found")
    
    # Convert payload to dict for validation
    patch_data = payload.model_dump(exclude_unset=True)
    expected_version = patch_data.pop("version")
    
    # Extract BOM items if this is an assembly with BOM updates
    bom_items = None
    if existing_part.part_type == PartType.ASSEMBLY and "bom_items" in patch_data:
        bom_items = payload.bom_items
        # Remove bom_items from patch_data before updating part
        patch_data.pop("bom_items", None)
    
    # Validate update against existing part
    validate_update_against_existing(existing_part, patch_data)
    
    # Update part in database with optimistic locking
    updated_part = await db_update_part(
        part_id=part_id,
        patch=patch_data,
        expected_version=expected_version
    )
    
    if not updated_part:
        raise VersionConflictError(expected_version)
    
    # If this is an assembly with BOM updates, update the BOM
    if bom_items is not None and updated_part.part_type == PartType.ASSEMBLY:
        try:
            # bom_items can be an empty list (to clear BOM) or a list with items
            await _update_assembly_bom(part_id, bom_items)
        except Exception as e:
            # Log the error for debugging
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"Failed to update BOM for assembly {part_id}: {e}", exc_info=True)
            # Re-raise the exception so the client knows about the failure
            raise
    
    return PartOut.model_validate(updated_part)


async def _update_assembly_bom(assembly_id: UUID, bom_items: list[BomItemCreate]) -> None:
    """
    Helper function to update BOM for an assembly during part update.
    This function merges/upserts the provided BOM items with existing ones.
    
    Args:
        assembly_id: ID of the assembly
        bom_items: List of BOM items to merge with existing BOM
        
    Raises:
        NotFoundError: If any child parts don't exist
        CycleDetectedError: If BOM would create cycles
        ValidationError: If BOM validation fails
    """
    if not bom_items:
        # Empty list means clear all BOM items (preserve this behavior for backward compatibility)
        await replace_bom(assembly_id, [])
        return
    
    # Extract part numbers and resolve to parts
    part_nos = [item.child_part_no for item in bom_items]
    resolved_parts = await resolve_parts_by_numbers(part_nos)
    
    # Validate all children exist
    validate_children_exist(resolved_parts, part_nos)
    
    # Build BOM items with resolved IDs for validation
    new_bom_items = []
    for item in bom_items:
        part = resolved_parts[item.child_part_no]
        new_bom_items.append({
            "child_id": part.id,
            "quantity": item.quantity
        })
    
    # Get current BOM to build complete picture for cycle detection
    from app.models.assemblies_manager import get_bom_with_assembly_info
    _, current_bom_items = await get_bom_with_assembly_info(assembly_id)
    
    # Build complete BOM state after merge for validation
    merged_bom_dict = {}
    
    # Start with current BOM items
    for current_item in current_bom_items:
        merged_bom_dict[current_item["child_id"]] = {
            "child_id": current_item["child_id"],
            "quantity": current_item["quantity"]
        }
    
    # Merge in new/updated items
    for new_item in new_bom_items:
        merged_bom_dict[new_item["child_id"]] = new_item
    
    # Convert to list for validation
    final_bom_items = list(merged_bom_dict.values())
    
    # Validate merged BOM structure (duplicates, self-reference, quantities)
    validate_bom_structure(assembly_id, final_bom_items)
    
    # Check for cycles with complete merged state
    final_child_ids = {item["child_id"] for item in final_bom_items}
    if await would_introduce_cycle(assembly_id, final_child_ids):
        raise CycleDetectedError(
            f"Adding these children would create a cycle in the BOM hierarchy",
            {"assembly_id": str(assembly_id), "child_ids": [str(id) for id in final_child_ids]}
        )
    
    # Use upsert to merge items (this updates existing items and adds new ones)
    from app.models.assemblies_manager import upsert_bom_rows
    new_items_tuples = [(item["child_id"], float(item["quantity"])) for item in new_bom_items]
    await upsert_bom_rows(assembly_id, new_items_tuples)


async def delete_part(part_id: UUID) -> None:
    """
    Delete a part if not referenced in any BOM.
    
    Args:
        part_id: Part UUID
        
    Raises:
        NotFoundError: If part not found
        ResourceConflictError: If part is referenced in BOM
    """
    # Check if part exists
    existing_part = await db_get_part_by_id(part_id)
    if not existing_part:
        raise NotFoundError(f"Part with ID {part_id} not found")
    
    # Check if part is referenced in any BOM
    if await db_is_part_referenced(part_id):
        raise ResourceConflictError(
            f"Cannot delete part {existing_part.part_no} as it is referenced in Bill of Materials",
            {"part_no": existing_part.part_no, "part_id": str(part_id)}
        )
    
    # Delete the part
    deleted = await db_delete_part(part_id)
    if not deleted:
        raise NotFoundError(f"Part with ID {part_id} not found") 