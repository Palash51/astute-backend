"""Flatten controller for orchestrating BOM flattening request flow."""

from typing import Optional
from uuid import UUID
from app.schemas.flatten import FlattenOut
from app.handlers import flatten_handler


async def flatten_bom_controller(
    assembly_id: UUID,
    max_depth: int = 50,
    include_tree: bool = False,
    page: Optional[int] = None,
    page_size: Optional[int] = None,
    sort_by: str = "part_no",
    order: str = "asc"
) -> FlattenOut:
    """
    Controller for BOM flattening operations.
    
    Args:
        assembly_id: Assembly UUID to flatten
        max_depth: Maximum traversal depth
        include_tree: Whether to include diagnostic tree
        page: Page number for pagination
        page_size: Items per page for pagination
        sort_by: Field to sort by
        order: Sort order
        
    Returns:
        FlattenOut response
    """
    return await flatten_handler.flatten_bom(
        assembly_id=assembly_id,
        max_depth=max_depth,
        include_tree=include_tree,
        page=page,
        page_size=page_size,
        sort_by=sort_by,
        order=order
    ) 