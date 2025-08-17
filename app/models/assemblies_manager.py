"""Assemblies manager for database operations using SQLAlchemy 2.0."""

from typing import Optional, List, Dict, Tuple, Set, Any
from uuid import UUID
from sqlalchemy import select, delete, and_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from app.db.models import Part, AssemblyBOMItem, PartType
from app.db.database import get_session_factory
from app.helpers.errors import InvalidAssemblyError


async def get_assembly_by_id(assembly_id: UUID) -> Optional[Part]:
    """
    Get an assembly part by ID, ensuring it's of type ASSEMBLY.
    
    Args:
        assembly_id: Assembly UUID
        
    Returns:
        Part instance if found and is assembly, None otherwise
    """
    session_factory = get_session_factory()
    async with session_factory() as session:
        query = select(Part).where(
            and_(Part.id == assembly_id, Part.part_type == PartType.ASSEMBLY)
        )
        result = await session.execute(query)
        return result.scalar_one_or_none()


async def get_current_bom(assembly_id: UUID) -> List[Dict[str, Any]]:
    """
    Get current BOM items for an assembly.
    
    Args:
        assembly_id: Assembly UUID
        
    Returns:
        List of BOM items with child details
    """
    session_factory = get_session_factory()
    async with session_factory() as session:
        query = select(
            AssemblyBOMItem.child_part_id,
            AssemblyBOMItem.quantity,
            Part.part_no,
            Part.part_type
        ).join(
            Part, AssemblyBOMItem.child_part_id == Part.id
        ).where(
            AssemblyBOMItem.parent_part_id == assembly_id
        ).order_by(Part.part_no)
        
        result = await session.execute(query)
        rows = result.fetchall()
        
        return [
            {
                "child_id": child_id,
                "child_part_no": part_no,
                "child_type": part_type.value,
                "quantity": quantity
            }
            for child_id, quantity, part_no, part_type in rows
        ]


async def resolve_parts_by_numbers(part_nos: List[str]) -> Dict[str, Part]:
    """
    Resolve part numbers to Part instances.
    
    Args:
        part_nos: List of part numbers to resolve
        
    Returns:
        Dictionary mapping part_no -> Part instance
    """
    if not part_nos:
        return {}
    
    session_factory = get_session_factory()
    async with session_factory() as session:
        query = select(Part).where(Part.part_no.in_(part_nos))
        result = await session.execute(query)
        parts = result.scalars().all()
        
        return {part.part_no: part for part in parts}


async def replace_bom(parent_id: UUID, new_items: List[Tuple[UUID, float]]) -> None:
    """
    Replace entire BOM for an assembly atomically.
    
    Args:
        parent_id: Assembly UUID
        new_items: List of (child_id, quantity) tuples
    """
    session_factory = get_session_factory()
    async with session_factory() as session:
        try:
            # Delete existing BOM items
            delete_stmt = delete(AssemblyBOMItem).where(
                AssemblyBOMItem.parent_part_id == parent_id
            )
            await session.execute(delete_stmt)
            
            # Insert new BOM items if any
            if new_items:
                bom_rows = [
                    {
                        "parent_part_id": parent_id,
                        "child_part_id": child_id,
                        "quantity": quantity
                    }
                    for child_id, quantity in new_items
                ]
                
                insert_stmt = insert(AssemblyBOMItem).values(bom_rows)
                await session.execute(insert_stmt)
            
            await session.commit()
            
        except IntegrityError:
            await session.rollback()
            raise


async def upsert_bom_rows(parent_id: UUID, items: List[Tuple[UUID, float]]) -> None:
    """
    Upsert BOM rows (insert or update if exists).
    
    Args:
        parent_id: Assembly UUID
        items: List of (child_id, quantity) tuples
    """
    if not items:
        return
    
    session_factory = get_session_factory()
    async with session_factory() as session:
        try:
            for child_id, quantity in items:
                # Use PostgreSQL ON CONFLICT for upsert
                stmt = insert(AssemblyBOMItem).values(
                    parent_part_id=parent_id,
                    child_part_id=child_id,
                    quantity=quantity
                )
                stmt = stmt.on_conflict_do_update(
                    index_elements=['parent_part_id', 'child_part_id'],
                    set_=dict(
                        quantity=stmt.excluded.quantity,
                        updated_at=stmt.excluded.updated_at
                    )
                )
                await session.execute(stmt)
            
            await session.commit()
            
        except IntegrityError:
            await session.rollback()
            raise


async def remove_bom_children(parent_id: UUID, child_ids: List[UUID]) -> None:
    """
    Remove specific children from BOM.
    
    Args:
        parent_id: Assembly UUID
        child_ids: List of child IDs to remove
    """
    if not child_ids:
        return
    
    session_factory = get_session_factory()
    async with session_factory() as session:
        try:
            delete_stmt = delete(AssemblyBOMItem).where(
                and_(
                    AssemblyBOMItem.parent_part_id == parent_id,
                    AssemblyBOMItem.child_part_id.in_(child_ids)
                )
            )
            await session.execute(delete_stmt)
            await session.commit()
            
        except IntegrityError:
            await session.rollback()
            raise


async def check_bom_item_exists(parent_id: UUID, child_id: UUID) -> bool:
    """
    Check if a BOM item exists.
    
    Args:
        parent_id: Assembly UUID
        child_id: Child part UUID
        
    Returns:
        True if BOM item exists, False otherwise
    """
    session_factory = get_session_factory()
    async with session_factory() as session:
        query = select(AssemblyBOMItem.id).where(
            and_(
                AssemblyBOMItem.parent_part_id == parent_id,
                AssemblyBOMItem.child_part_id == child_id
            )
        )
        result = await session.execute(query)
        return result.scalar_one_or_none() is not None


async def get_bom_with_assembly_info(assembly_id: UUID) -> Tuple[Optional[Part], List[Dict[str, Any]]]:
    """
    Get assembly info and its BOM items in one operation.
    
    Args:
        assembly_id: Assembly UUID
        
    Returns:
        Tuple of (assembly_part, bom_items)
    """
    session_factory = get_session_factory()
    async with session_factory() as session:
        # Get assembly part
        assembly_query = select(Part).where(
            and_(Part.id == assembly_id, Part.part_type == PartType.ASSEMBLY)
        )
        assembly_result = await session.execute(assembly_query)
        assembly = assembly_result.scalar_one_or_none()
        
        if not assembly:
            return None, []
        
        # Get BOM items
        bom_query = select(
            AssemblyBOMItem.child_part_id,
            AssemblyBOMItem.quantity,
            Part.part_no,
            Part.part_type
        ).join(
            Part, AssemblyBOMItem.child_part_id == Part.id
        ).where(
            AssemblyBOMItem.parent_part_id == assembly_id
        ).order_by(Part.part_no)
        
        bom_result = await session.execute(bom_query)
        bom_rows = bom_result.fetchall()
        
        bom_items = [
            {
                "child_id": child_id,
                "child_part_no": part_no,
                "child_type": part_type.value,
                "quantity": quantity
            }
            for child_id, quantity, part_no, part_type in bom_rows
        ]
        
        return assembly, bom_items


async def validate_assembly_exists(assembly_id: UUID) -> Part:
    """
    Validate that assembly exists and is of type ASSEMBLY.
    
    Args:
        assembly_id: Assembly UUID
        
    Returns:
        Assembly Part instance
        
    Raises:
        InvalidAssemblyError: If assembly not found or not of type ASSEMBLY
    """
    assembly = await get_assembly_by_id(assembly_id)
    if not assembly:
        raise InvalidAssemblyError(str(assembly_id))
    return assembly 