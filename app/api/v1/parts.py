"""FastAPI router for Parts endpoints."""

from typing import Optional, Literal
from uuid import UUID
from fastapi import APIRouter, Query, status
from app.schemas.part import PartCreate, PartUpdate, PartOut, PartsPage
from app.controllers.parts_controller import (
    list_parts_controller,
    create_part_controller,
    get_part_controller,
    update_part_controller,
    delete_part_controller,
)
from app.core.logging import LoggingRoute


router = APIRouter(route_class=LoggingRoute, prefix="/parts", tags=["Parts"])


@router.get(
    "",
    response_model=PartsPage,
    summary="List parts",
    description="Get a paginated list of parts with optional filtering and sorting"
)
async def list_parts(
    search: Optional[str] = Query(
        None,
        description="Search query for part_no (contains matching)",
        example="IU522"
    ),
    type: Optional[Literal["CTL", "ASSEMBLY"]] = Query(
        None,
        alias="type",
        description="Filter by part type"
    ),
    page: int = Query(
        1,
        ge=1,
        description="Page number (1-based)"
    ),
    page_size: int = Query(
        10,
        ge=1,
        le=100,
        description="Number of items per page (max 100)"
    ),
    sort_by: Literal["part_no", "description", "updated_at"] = Query(
        "part_no",
        description="Field to sort by"
    ),
    order: Literal["asc", "desc"] = Query(
        "asc",
        description="Sort order"
    ),
) -> PartsPage:
    """List parts with filtering, sorting, and pagination."""
    return await list_parts_controller(
        q=search,  # Pass search as q parameter to maintain internal consistency
        part_type=type,
        page=page,
        page_size=page_size,
        sort_by=sort_by,
        order=order
    )


@router.post(
    "",
    response_model=PartOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create part",
    description="Create a new CTL or Assembly part"
)
async def create_part(part_data: PartCreate) -> PartOut:
    """Create a new part."""
    return await create_part_controller(part_data)


@router.get(
    "/{id}",
    response_model=PartOut,
    summary="Get part",
    description="Get a part by its ID"
)
async def get_part(id: UUID) -> PartOut:
    """Get a part by ID."""
    return await get_part_controller(id)


@router.patch(
    "/{id}",
    response_model=PartOut,
    summary="Update part",
    description="Update a part with optimistic locking"
)
async def update_part(
    id: UUID,
    part_data: PartUpdate
) -> PartOut:
    """Update a part."""
    return await update_part_controller(id, part_data)


@router.delete(
    "/{id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete part",
    description="Delete a part if not referenced in any BOM"
)
async def delete_part(id: UUID) -> None:
    """Delete a part."""
    await delete_part_controller(id) 