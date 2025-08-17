"""FastAPI router for Assembly BOM endpoints."""

from typing import Optional, Literal
from uuid import UUID
from fastapi import APIRouter, Query, status
from app.schemas.assemblies import BomPutIn, BomPatchIn, BomOut, BomTreeOut
from app.schemas.flatten import FlattenOut
from app.controllers.assemblies_controller import (
    get_bom_controller,
    put_bom_controller,
    patch_bom_controller,
)
from app.controllers.flatten_controller import flatten_bom_controller
from app.core.logging import LoggingRoute


router = APIRouter(route_class=LoggingRoute, prefix="/assemblies", tags=["Assemblies", "BOM"])


@router.get(
    "/{assembly_id}/bom",
    response_model=BomTreeOut,
    summary="Get assembly BOM",
    description="Get Bill of Materials for an assembly with optional nested expansion"
)
async def get_assembly_bom(
    assembly_id: UUID,
    expandDepth: Optional[int] = Query(
        None,
        ge=1,
        le=5,
        description="Depth of BOM expansion (1=direct children, >1=nested). Max depth is 5.",
        example=1
    )
) -> BomTreeOut:
    """Get assembly BOM with optional nested expansion."""
    return await get_bom_controller(assembly_id, expandDepth)


@router.put(
    "/{assembly_id}/bom",
    response_model=BomOut,
    summary="Replace assembly BOM",
    description="Replace the entire Bill of Materials for an assembly atomically"
)
async def replace_assembly_bom(
    assembly_id: UUID,
    bom_data: BomPutIn
) -> BomOut:
    """Replace entire assembly BOM."""
    return await put_bom_controller(assembly_id, bom_data)


@router.patch(
    "/{assembly_id}/bom",
    response_model=BomOut,
    summary="Update assembly BOM",
    description="Apply incremental updates to assembly BOM (add/update/remove operations)"
)
async def update_assembly_bom(
    assembly_id: UUID,
    operations: BomPatchIn
) -> BomOut:
    """Apply incremental updates to assembly BOM."""
    return await patch_bom_controller(assembly_id, operations)


@router.get(
    "/{assembly_id}/bom/flatten",
    response_model=FlattenOut,
    summary="Flatten assembly BOM",
    description="Compute flattened list of CTL parts with aggregated quantities from all BOM paths"
)
async def flatten_assembly_bom(
    assembly_id: UUID,
    maxDepth: int = Query(
        50,
        ge=1,
        le=1000,
        description="Maximum traversal depth (safety cap). Default is 50, max is 1000.",
        example=50
    ),
    includeTree: bool = Query(
        False,
        description="Include diagnostic traversal tree in response for debugging purposes."
    ),
    page: Optional[int] = Query(
        None,
        ge=1,
        description="Page number for pagination (requires page_size)."
    ),
    page_size: Optional[int] = Query(
        None,
        ge=1,
        le=100,
        description="Items per page for pagination (requires page). Max 100 items per page."
    ),
    sort_by: Literal["part_no", "description", "total_qty"] = Query(
        "part_no",
        description="Field to sort by."
    ),
    order: Literal["asc", "desc"] = Query(
        "asc",
        description="Sort order."
    )
) -> FlattenOut:
    """
    Flatten assembly BOM to compute aggregated CTL part quantities.
    
    This endpoint traverses the entire BOM hierarchy starting from the specified assembly,
    multiplies quantities along each path, and aggregates totals for each unique CTL part.
    
    **Features:**
    - **Deep Traversal**: Follows assembly chains to any depth (up to maxDepth)
    - **Quantity Multiplication**: Multiplies quantities along each path (A→B×2, B→C×3 = C×6)
    - **CTL Aggregation**: Only returns CTL (Cut-To-Length) parts with summed quantities
    - **Cycle Detection**: Defensive validation prevents infinite loops
    - **High Precision**: Uses Decimal arithmetic for accurate quantity calculations
    - **Optional Tree**: Diagnostic tree shows actual traversal paths when includeTree=true
    
    **Example BOM Structure:**
    ```
    Assembly A2001
    ├── CTL P1001 × 2.0
    ├── Assembly A2002 × 1.0
    │   ├── CTL P1001 × 3.0  (adds 1×3=3 more to P1001)
    │   └── CTL P1003 × 1.5
    └── CTL P1002 × 4.0
    
    Flattened Result:
    - P1001: 2.0 + 3.0 = 5.0 total
    - P1002: 4.0 total  
    - P1003: 1.5 total
    ```
    """
    return await flatten_bom_controller(
        assembly_id=assembly_id,
        max_depth=maxDepth,
        include_tree=includeTree,
        page=page,
        page_size=page_size,
        sort_by=sort_by,
        order=order
    ) 