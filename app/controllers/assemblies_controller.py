"""Assemblies controller for orchestrating BOM request flow."""

from typing import Optional
from uuid import UUID
from app.schemas.assemblies import BomPutIn, BomPatchIn, BomOut, BomTreeOut
from app.handlers import assemblies_handler


async def get_bom_controller(
    assembly_id: UUID, 
    expand_depth: Optional[int] = None
) -> BomTreeOut:
    """
    Controller for getting assembly BOM with optional expansion.
    
    Args:
        assembly_id: Assembly UUID
        expand_depth: Depth of expansion for nested BOMs
        
    Returns:
        BomTreeOut response
    """
    depth = expand_depth if expand_depth is not None else 1
    return await assemblies_handler.get_bom(assembly_id, depth)


async def put_bom_controller(
    assembly_id: UUID, 
    payload: BomPutIn
) -> BomOut:
    """
    Controller for replacing entire assembly BOM.
    
    Args:
        assembly_id: Assembly UUID
        payload: New BOM data
        
    Returns:
        Updated BomOut
    """
    return await assemblies_handler.put_bom(assembly_id, payload)


async def patch_bom_controller(
    assembly_id: UUID, 
    payload: BomPatchIn
) -> BomOut:
    """
    Controller for incremental BOM updates.
    
    Args:
        assembly_id: Assembly UUID
        payload: List of operations to apply
        
    Returns:
        Updated BomOut
    """
    return await assemblies_handler.patch_bom(assembly_id, payload) 