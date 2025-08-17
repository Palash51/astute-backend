"""Pagination utilities for SQLAlchemy queries."""

from typing import Tuple, TypeVar
from sqlalchemy import func, select
from sqlalchemy.orm import Query
from sqlalchemy.ext.asyncio import AsyncSession

T = TypeVar('T')


def sanitize_pagination_params(page: int, page_size: int) -> Tuple[int, int]:
    """
    Sanitize and validate pagination parameters.
    
    Args:
        page: Page number (1-based)
        page_size: Number of items per page
        
    Returns:
        Tuple of (page, page_size) with validated values
    """
    # Ensure page is at least 1
    page = max(1, page)
    
    # Cap page_size at 100 and ensure it's at least 1
    page_size = max(1, min(100, page_size))
    
    return page, page_size


async def paginate(
    session: AsyncSession,
    query,
    page: int,
    page_size: int
) -> Tuple[list, int]:
    """
    Apply pagination to a SQLAlchemy query and return results with total count.
    
    Args:
        session: AsyncSession instance
        query: SQLAlchemy select query
        page: Page number (1-based)
        page_size: Number of items per page
        
    Returns:
        Tuple of (items, total_count)
    """
    page, page_size = sanitize_pagination_params(page, page_size)
    
    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total_result = await session.execute(count_query)
    total = total_result.scalar()
    
    # Apply pagination
    offset = (page - 1) * page_size
    paginated_query = query.offset(offset).limit(page_size)
    
    # Execute paginated query
    result = await session.execute(paginated_query)
    items = result.scalars().all()
    
    return items, total


def calculate_total_pages(total: int, page_size: int) -> int:
    """Calculate total number of pages."""
    if total == 0:
        return 0
    return (total - 1) // page_size + 1 