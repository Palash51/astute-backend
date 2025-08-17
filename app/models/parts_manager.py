"""Parts manager for database operations using SQLAlchemy 2.0."""

from typing import Optional, Tuple, Dict, Any
from uuid import UUID
from sqlalchemy import select, func, or_, and_, update, delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import IntegrityError
from app.db.models import Part, AssemblyBOMItem, PartType
from app.db.database import get_session_factory
from app.helpers.errors import DuplicatePartError


async def list_parts(
    q: Optional[str] = None,
    part_type: Optional[str] = None,
    page: int = 1,
    page_size: int = 10,
    sort_by: str = "part_no",
    order: str = "asc"
) -> Tuple[list[Part], int]:
    """
    List parts with filtering, sorting, and pagination.
    
    Args:
        q: Search query for part_no (ILIKE contains)
        part_type: Filter by part type (CTL or ASSEMBLY)
        page: Page number (1-based)
        page_size: Number of items per page
        sort_by: Field to sort by
        order: Sort order (asc or desc)
        
    Returns:
        Tuple of (parts_list, total_count)
    """
    session_factory = get_session_factory()
    async with session_factory() as session:
        # Build base query
        query = select(Part)
        
        # Apply filters
        conditions = []
        
        if q:
            # Search in part_no with ILIKE for contains matching
            conditions.append(Part.part_no.ilike(f"%{q}%"))
        
        if part_type:
            conditions.append(Part.part_type == part_type)
        
        if conditions:
            query = query.where(and_(*conditions))
        
        # Apply sorting
        sort_column = getattr(Part, sort_by, Part.part_no)
        if order.lower() == "desc":
            query = query.order_by(sort_column.desc())
        else:
            query = query.order_by(sort_column.asc())
        
        # Get total count
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await session.execute(count_query)
        total = total_result.scalar()
        
        # Apply pagination
        offset = (page - 1) * page_size
        query = query.offset(offset).limit(page_size)
        
        # Execute query
        result = await session.execute(query)
        parts = result.scalars().all()
        
        return parts, total


async def get_part_by_id(part_id: UUID) -> Optional[Part]:
    """
    Get a part by its ID.
    
    Args:
        part_id: Part UUID
        
    Returns:
        Part instance or None if not found
    """
    session_factory = get_session_factory()
    async with session_factory() as session:
        query = select(Part).where(Part.id == part_id)
        result = await session.execute(query)
        return result.scalar_one_or_none()


async def get_part_by_part_no(part_no: str) -> Optional[Part]:
    """
    Get a part by its part number.
    
    Args:
        part_no: Part number
        
    Returns:
        Part instance or None if not found
    """
    session_factory = get_session_factory()
    async with session_factory() as session:
        query = select(Part).where(Part.part_no == part_no)
        result = await session.execute(query)
        return result.scalar_one_or_none()


async def create_part(data: Dict[str, Any]) -> Part:
    """
    Create a new part.
    
    Args:
        data: Part data dictionary
        
    Returns:
        Created Part instance
        
    Raises:
        DuplicatePartError: If part_no already exists
    """
    session_factory = get_session_factory()
    async with session_factory() as session:
        try:
            part = Part(**data)
            session.add(part)
            await session.commit()
            await session.refresh(part)
            return part
        except IntegrityError as e:
            await session.rollback()
            # Check if it's a unique constraint violation on part_no
            if "part_no" in str(e.orig):
                raise DuplicatePartError(data.get("part_no", ""))
            raise


async def update_part(
    part_id: UUID,
    patch: Dict[str, Any],
    expected_version: int
) -> Optional[Part]:
    """
    Update a part with optimistic locking.
    
    Args:
        part_id: Part UUID
        patch: Update data dictionary
        expected_version: Expected current version for optimistic locking
        
    Returns:
        Updated Part instance or None if version mismatch or not found
    """
    session_factory = get_session_factory()
    async with session_factory() as session:
        # Remove version from patch data and increment it
        patch = patch.copy()
        patch.pop("version", None)  # Remove version from update data
        patch["version"] = expected_version + 1  # Increment version
        
        # Update with WHERE clause including version check
        stmt = (
            update(Part)
            .where(and_(Part.id == part_id, Part.version == expected_version))
            .values(**patch)
            .returning(Part)
        )
        
        result = await session.execute(stmt)
        updated_part = result.scalar_one_or_none()
        
        if updated_part:
            await session.commit()
            await session.refresh(updated_part)
        else:
            await session.rollback()
        
        return updated_part


async def delete_part(part_id: UUID) -> bool:
    """
    Delete a part.
    
    Args:
        part_id: Part UUID
        
    Returns:
        True if part was deleted, False if not found
    """
    session_factory = get_session_factory()
    async with session_factory() as session:
        stmt = delete(Part).where(Part.id == part_id)
        result = await session.execute(stmt)
        if result.rowcount > 0:
            await session.commit()
            return True
        return False


async def is_part_referenced(part_id: UUID) -> bool:
    """
    Check if a part is referenced in any BOM.
    
    Args:
        part_id: Part UUID
        
    Returns:
        True if part is referenced in any BOM, False otherwise
    """
    session_factory = get_session_factory()
    async with session_factory() as session:
        query = select(func.count()).where(
            or_(
                AssemblyBOMItem.parent_part_id == part_id,
                AssemblyBOMItem.child_part_id == part_id
            )
        )
        result = await session.execute(query)
        count = result.scalar()
        return count > 0 