"""Flatten handler containing business logic for BOM flattening operations."""

from typing import Optional, List
from uuid import UUID
from datetime import datetime, timezone
from app.schemas.flatten import FlattenOut, FlattenItemOut, FlattenTreeNodeOut, FlattenMetaOut
from app.models.flatten_manager import (
    ensure_is_assembly,
    flatten_bom_db,
    build_tree_db,
    detect_cycle_for_assembly
)
from app.helpers.errors import DepthExceededError, CycleDetectedError


def validate_depth(max_depth: int) -> int:
    """
    Validate and sanitize max depth parameter.
    
    Args:
        max_depth: Requested maximum depth
        
    Returns:
        Validated depth
        
    Raises:
        DepthExceededError: If depth is out of valid range
    """
    if max_depth < 1:
        raise DepthExceededError(max_depth, 1000, {"min_allowed": 1})
    
    if max_depth > 1000:
        raise DepthExceededError(max_depth, 1000)
    
    return max_depth


def validate_sort_params(sort_by: str, order: str) -> tuple[str, str]:
    """
    Validate and sanitize sorting parameters.
    
    Args:
        sort_by: Field to sort by
        order: Sort order
        
    Returns:
        Tuple of (validated_sort_by, validated_order)
    """
    allowed_sort_fields = ["part_no", "description", "total_qty"]
    if sort_by not in allowed_sort_fields:
        sort_by = "part_no"
    
    if order.lower() not in ["asc", "desc"]:
        order = "asc"
    
    return sort_by, order.lower()


def validate_pagination(page: Optional[int], page_size: Optional[int]) -> tuple[Optional[int], Optional[int]]:
    """
    Validate and sanitize pagination parameters.
    
    Args:
        page: Page number
        page_size: Items per page
        
    Returns:
        Tuple of (validated_page, validated_page_size)
    """
    if page is not None and page_size is not None:
        # Both must be specified for pagination
        page = max(1, page)
        page_size = max(1, min(100, page_size))  # Cap at 100
        return page, page_size
    
    # If only one is specified, disable pagination
    return None, None


async def flatten_bom(
    assembly_id: UUID,
    max_depth: int = 50,
    include_tree: bool = False,
    page: Optional[int] = None,
    page_size: Optional[int] = None,
    sort_by: str = "part_no",
    order: str = "asc"
) -> FlattenOut:
    """
    Flatten BOM for an assembly with optional tree and pagination.
    
    Args:
        assembly_id: Assembly UUID to flatten
        max_depth: Maximum traversal depth
        include_tree: Whether to include diagnostic tree
        page: Page number for pagination
        page_size: Items per page for pagination
        sort_by: Field to sort by
        order: Sort order
        
    Returns:
        FlattenOut with flattened CTL parts and metadata
    """
    # Validate assembly exists and is of type ASSEMBLY
    assembly = await ensure_is_assembly(assembly_id)
    
    # Validate parameters
    max_depth = validate_depth(max_depth)
    sort_by, order = validate_sort_params(sort_by, order)
    page, page_size = validate_pagination(page, page_size)
    
    # Defensive cycle detection
    if await detect_cycle_for_assembly(assembly_id, max_depth):
        raise CycleDetectedError(
            "Cycle detected in BOM hierarchy during flattening",
            {"assembly_id": str(assembly_id), "max_depth": max_depth}
        )
    
    # Flatten BOM using database CTE
    flattened_rows, total = await flatten_bom_db(
        assembly_id=assembly_id,
        max_depth=max_depth,
        sort_by=sort_by,
        order=order,
        page=page,
        page_size=page_size
    )
    
    # Convert to response items
    items = [FlattenItemOut(**row) for row in flattened_rows]
    
    # Build diagnostic tree if requested
    tree = None
    if include_tree:
        tree_data = await build_tree_db(assembly_id, max_depth)
        if tree_data:
            tree = FlattenTreeNodeOut(**tree_data)
    
    # Create metadata
    meta = FlattenMetaOut(
        computed_at=datetime.now(timezone.utc),
        max_depth=max_depth,
        include_tree=include_tree
    )
    
    return FlattenOut(
        assembly_id=assembly.id,
        assembly_part_no=assembly.part_no,
        items=items,
        page=page,
        page_size=page_size,
        total=total,
        meta=meta,
        tree=tree
    ) 