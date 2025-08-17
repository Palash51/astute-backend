"""Parts controller for orchestrating request flow."""

from typing import Optional
from uuid import UUID
from app.schemas.part import PartCreate, PartUpdate, PartOut, PartsPage
from app.handlers import parts_handler


async def list_parts_controller(
    q: Optional[str] = None,
    part_type: Optional[str] = None,
    page: int = 1,
    page_size: int = 10,
    sort_by: str = "part_no",
    order: str = "asc"
) -> PartsPage:
    """
    Controller for listing parts with filters and pagination.
    
    Args:
        q: Search query
        part_type: Part type filter
        page: Page number
        page_size: Items per page
        sort_by: Sort field
        order: Sort order
        
    Returns:
        PartsPage response
    """
    return await parts_handler.list_parts(
        q=q,
        part_type=part_type,
        page=page,
        page_size=page_size,
        sort_by=sort_by,
        order=order
    )


async def create_part_controller(body: PartCreate) -> PartOut:
    """
    Controller for creating a new part.
    
    Args:
        body: Part creation data
        
    Returns:
        Created PartOut
    """
    return await parts_handler.create_part(body)


async def get_part_controller(part_id: UUID) -> PartOut:
    """
    Controller for getting a part by ID.
    
    Args:
        part_id: Part UUID
        
    Returns:
        PartOut
    """
    return await parts_handler.get_part(part_id)


async def update_part_controller(
    part_id: UUID,
    body: PartUpdate
) -> PartOut:
    """
    Controller for updating a part.
    
    Args:
        part_id: Part UUID
        body: Update data
        
    Returns:
        Updated PartOut
    """
    return await parts_handler.update_part(part_id, body)


async def delete_part_controller(part_id: UUID) -> None:
    """
    Controller for deleting a part.
    
    Args:
        part_id: Part UUID
    """
    await parts_handler.delete_part(part_id) 