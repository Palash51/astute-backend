"""Assemblies handler containing business logic for BOM operations."""

from typing import List, Dict, Any, Set, Tuple
from uuid import UUID
from app.schemas.assemblies import (
    BomPutIn, BomPatchIn, BomOut, BomTreeOut, BomItemOut, BomTreeItemOut
)
from app.models.assemblies_manager import (
    validate_assembly_exists,
    get_bom_with_assembly_info,
    resolve_parts_by_numbers,
    replace_bom,
    upsert_bom_rows,
    remove_bom_children,
    check_bom_item_exists,
)
from app.helpers.bom_validation import (
    validate_children_exist,
    validate_bom_structure,
    validate_patch_operations,
)
from app.helpers.graph import (
    would_introduce_cycle,
    get_bom_tree,
    validate_expansion_depth,
)
from app.helpers.errors import (
    CycleDetectedError,
    ValidationError,
    UnknownChildError,
)


async def get_bom(assembly_id: UUID, expand_depth: int = 1) -> BomTreeOut:
    """
    Get BOM for an assembly with optional nested expansion.
    
    Args:
        assembly_id: Assembly UUID
        expand_depth: Depth of expansion (1 = direct children only)
        
    Returns:
        BomTreeOut with nested structure
    """
    # Validate assembly exists
    assembly = await validate_assembly_exists(assembly_id)
    
    # Validate and sanitize depth
    depth = validate_expansion_depth(expand_depth)
    
    if depth == 1:
        # Simple case - direct children only
        _, bom_items = await get_bom_with_assembly_info(assembly_id)
        items = [BomTreeItemOut(**item) for item in bom_items]
    else:
        # Nested expansion
        tree_items = await get_bom_tree(assembly_id, depth)
        items = [BomTreeItemOut(**item) for item in tree_items]
    
    return BomTreeOut(
        assembly_id=assembly.id,
        assembly_part_no=assembly.part_no,
        depth=depth,
        items=items
    )


async def put_bom(assembly_id: UUID, payload: BomPutIn) -> BomOut:
    """
    Replace entire BOM for an assembly.
    
    Args:
        assembly_id: Assembly UUID
        payload: New BOM items
        
    Returns:
        Updated BOM
    """
    # Validate assembly exists
    assembly = await validate_assembly_exists(assembly_id)
    
    # Extract part numbers and resolve to parts
    part_nos = [item.child_part_no for item in payload.items]
    resolved_parts = await resolve_parts_by_numbers(part_nos)
    
    # Validate all children exist
    validate_children_exist(resolved_parts, part_nos)
    
    # Build new BOM items with resolved IDs
    new_bom_items = []
    for item in payload.items:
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
    
    # Replace BOM atomically
    new_items_tuples = [(item["child_id"], float(item["quantity"])) for item in new_bom_items]
    await replace_bom(assembly_id, new_items_tuples)
    
    # Return updated BOM
    _, updated_bom_items = await get_bom_with_assembly_info(assembly_id)
    items = [BomItemOut(**item) for item in updated_bom_items]
    
    return BomOut(
        assembly_id=assembly.id,
        assembly_part_no=assembly.part_no,
        items=items
    )


async def patch_bom(assembly_id: UUID, payload: BomPatchIn) -> BomOut:
    """
    Apply incremental updates to BOM.
    
    Args:
        assembly_id: Assembly UUID
        payload: List of operations to apply
        
    Returns:
        Updated BOM
    """
    # Validate assembly exists
    assembly = await validate_assembly_exists(assembly_id)
    
    # Validate operations structure
    ops_data = [op.model_dump() for op in payload.ops]
    validate_patch_operations(ops_data)
    
    # Get current BOM state
    _, current_bom_items = await get_bom_with_assembly_info(assembly_id)
    current_state = {item["child_part_no"]: item for item in current_bom_items}
    
    # Collect all part numbers mentioned in operations
    all_part_nos = list(set(op.child_part_no for op in payload.ops))
    resolved_parts = await resolve_parts_by_numbers(all_part_nos)
    
    # Apply operations to compute final state
    final_state = current_state.copy()
    to_upsert = []
    to_remove = []
    
    for op in payload.ops:
        part_no = op.child_part_no
        
        if op.op == "remove":
            if part_no in final_state:
                del final_state[part_no]
                # Mark for removal from database
                if part_no in current_state:
                    to_remove.append(current_state[part_no]["child_id"])
        
        elif op.op in ["add", "update"]:
            # Validate child part exists
            if part_no not in resolved_parts:
                raise UnknownChildError([part_no])
            
            part = resolved_parts[part_no]
            
            # Update final state
            final_state[part_no] = {
                "child_id": part.id,
                "child_part_no": part_no,
                "child_type": part.part_type.value,
                "quantity": op.quantity
            }
            
            # Mark for upsert
            to_upsert.append((part.id, float(op.quantity)))
    
    # Validate final BOM structure
    final_bom_items = list(final_state.values())
    validate_bom_structure(assembly_id, final_bom_items)
    
    # Check for cycles with final state
    final_child_ids = {item["child_id"] for item in final_bom_items}
    if await would_introduce_cycle(assembly_id, final_child_ids):
        raise CycleDetectedError(
            f"These changes would create a cycle in the BOM hierarchy",
            {"assembly_id": str(assembly_id), "final_child_ids": [str(id) for id in final_child_ids]}
        )
    
    # Apply database changes atomically
    if to_remove:
        await remove_bom_children(assembly_id, to_remove)
    
    if to_upsert:
        await upsert_bom_rows(assembly_id, to_upsert)
    
    # Return updated BOM
    _, updated_bom_items = await get_bom_with_assembly_info(assembly_id)
    items = [BomItemOut(**item) for item in updated_bom_items]
    
    return BomOut(
        assembly_id=assembly.id,
        assembly_part_no=assembly.part_no,
        items=items
    ) 