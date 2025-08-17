"""Flatten manager for BOM flattening database operations using SQLAlchemy 2.0."""

from typing import List, Dict, Tuple, Optional, Any
from uuid import UUID
from decimal import Decimal
from sqlalchemy import select, text, and_, func
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.models import Part, AssemblyBOMItem, PartType
from app.db.database import get_session_factory
from app.helpers.errors import InvalidAssemblyError, CycleDetectedError


async def ensure_is_assembly(assembly_id: UUID) -> Part:
    """
    Ensure the given ID references an assembly part.
    
    Args:
        assembly_id: Assembly UUID to validate
        
    Returns:
        Assembly Part instance
        
    Raises:
        InvalidAssemblyError: If not found or not an assembly
    """
    session_factory = get_session_factory()
    async with session_factory() as session:
        query = select(Part).where(
            and_(Part.id == assembly_id, Part.part_type == PartType.ASSEMBLY)
        )
        result = await session.execute(query)
        assembly = result.scalar_one_or_none()
        
        if not assembly:
            raise InvalidAssemblyError(str(assembly_id))
        
        return assembly


async def flatten_bom_db(
    assembly_id: UUID,
    max_depth: int,
    sort_by: str = "part_no",
    order: str = "asc",
    page: Optional[int] = None,
    page_size: Optional[int] = None
) -> Tuple[List[Dict[str, Any]], int]:
    """
    Flatten BOM using recursive CTE to compute aggregated CTL quantities.
    
    Args:
        assembly_id: Root assembly UUID
        max_depth: Maximum traversal depth
        sort_by: Field to sort by (part_no, description, total_qty)
        order: Sort order (asc, desc)
        page: Page number for pagination (optional)
        page_size: Items per page for pagination (optional)
        
    Returns:
        Tuple of (flattened_items, total_count)
    """
    session_factory = get_session_factory()
    async with session_factory() as session:
        # Build recursive CTE query
        cte_query = text("""
            WITH RECURSIVE bom_expansion AS (
                -- Anchor: Direct children of the assembly
                SELECT 
                    bom.child_part_id,
                    bom.quantity::numeric AS multiplier,
                    p.part_type,
                    p.part_no,
                    p.description,
                    1 AS depth,
                    ARRAY[bom.parent_part_id] AS path
                FROM assembly_bom_items bom
                JOIN parts p ON bom.child_part_id = p.id
                WHERE bom.parent_part_id = :assembly_id
                
                UNION ALL
                
                -- Recursive step: Expand assembly children
                SELECT 
                    bom.child_part_id,
                    be.multiplier * bom.quantity::numeric AS multiplier,
                    p.part_type,
                    p.part_no,
                    p.description,
                    be.depth + 1 AS depth,
                    be.path || bom.parent_part_id AS path
                FROM bom_expansion be
                JOIN assembly_bom_items bom ON be.child_part_id = bom.parent_part_id
                JOIN parts p ON bom.child_part_id = p.id
                WHERE be.depth < :max_depth
                  AND be.part_type = 'ASSEMBLY'
                  AND NOT bom.parent_part_id = ANY(be.path)  -- Cycle prevention
            ),
            -- Aggregate CTL parts only
            aggregated_ctl AS (
                SELECT 
                    child_part_id,
                    part_no,
                    description,
                    SUM(multiplier) AS total_qty
                FROM bom_expansion
                WHERE part_type = 'CTL'
                GROUP BY child_part_id, part_no, description
            )
            SELECT 
                child_part_id AS part_id,
                part_no,
                description,
                total_qty
            FROM aggregated_ctl
            ORDER BY 
                CASE WHEN :sort_by = 'part_no' THEN part_no END,
                CASE WHEN :sort_by = 'description' THEN description END,
                CASE WHEN :sort_by = 'total_qty' THEN total_qty::text END
            """ + ("DESC" if order.lower() == "desc" else "ASC"))
        
        # Execute count query first
        count_query = text("""
            WITH RECURSIVE bom_expansion AS (
                SELECT 
                    bom.child_part_id,
                    bom.quantity::numeric AS multiplier,
                    p.part_type,
                    1 AS depth,
                    ARRAY[bom.parent_part_id] AS path
                FROM assembly_bom_items bom
                JOIN parts p ON bom.child_part_id = p.id
                WHERE bom.parent_part_id = :assembly_id
                
                UNION ALL
                
                SELECT 
                    bom.child_part_id,
                    be.multiplier * bom.quantity::numeric AS multiplier,
                    p.part_type,
                    be.depth + 1 AS depth,
                    be.path || bom.parent_part_id AS path
                FROM bom_expansion be
                JOIN assembly_bom_items bom ON be.child_part_id = bom.parent_part_id
                JOIN parts p ON bom.child_part_id = p.id
                WHERE be.depth < :max_depth
                  AND be.part_type = 'ASSEMBLY'
                  AND NOT bom.parent_part_id = ANY(be.path)
            )
            SELECT COUNT(DISTINCT child_part_id)
            FROM bom_expansion
            WHERE part_type = 'CTL'
        """)
        
        count_result = await session.execute(count_query, {
            "assembly_id": str(assembly_id),
            "max_depth": max_depth
        })
        total = count_result.scalar() or 0
        
        # Add pagination if specified
        if page is not None and page_size is not None:
            offset = (page - 1) * page_size
            cte_query = text(str(cte_query) + f" LIMIT {page_size} OFFSET {offset}")
        
        # Execute main query
        result = await session.execute(cte_query, {
            "assembly_id": str(assembly_id),
            "max_depth": max_depth,
            "sort_by": sort_by
        })
        
        rows = []
        for row in result.fetchall():
            # Handle both string UUIDs and asyncpg UUID objects
            part_id = row.part_id
            if hasattr(part_id, 'hex'):
                # asyncpg UUID object - convert to standard UUID
                part_id = UUID(part_id.hex)
            elif isinstance(part_id, str):
                # String UUID
                part_id = UUID(part_id)
            else:
                # Already a UUID object
                part_id = part_id
                
            rows.append({
                "part_id": part_id,
                "part_no": row.part_no,
                "description": row.description,
                "total_qty": Decimal(str(row.total_qty))
            })
        
        return rows, total


async def build_tree_db(assembly_id: UUID, max_depth: int) -> Optional[Dict[str, Any]]:
    """
    Build diagnostic tree structure for BOM traversal.
    
    Args:
        assembly_id: Root assembly UUID
        max_depth: Maximum traversal depth
        
    Returns:
        Tree structure dictionary or None if empty
    """
    session_factory = get_session_factory()
    async with session_factory() as session:
        # Get root assembly info
        root_query = select(Part.id, Part.part_no, Part.part_type).where(Part.id == assembly_id)
        root_result = await session.execute(root_query)
        root = root_result.first()
        
        if not root:
            return None
        
        # Simplified tree query without complex parameter binding
        tree_query = text("""
            WITH RECURSIVE tree_build AS (
                -- Root level
                SELECT 
                    p.id,
                    p.part_no,
                    p.part_type::text AS type,
                    1.0::numeric AS qty,
                    0 AS depth,
                    p.id::text AS path_str
                FROM parts p
                WHERE p.id = :assembly_id
                
                UNION ALL
                
                -- Children levels
                SELECT 
                    bom.child_part_id AS id,
                    p.part_no,
                    p.part_type::text AS type,
                    bom.quantity::numeric AS qty,
                    tb.depth + 1 AS depth,
                    tb.path_str || ',' || bom.child_part_id::text AS path_str
                FROM tree_build tb
                JOIN assembly_bom_items bom ON tb.id = bom.parent_part_id
                JOIN parts p ON bom.child_part_id = p.id
                WHERE tb.depth < :max_depth 
                  AND tb.type = 'ASSEMBLY'
            )
            SELECT id, part_no, type, qty, depth, path_str
            FROM tree_build
            ORDER BY depth, part_no
        """)
        
        result = await session.execute(tree_query, {
            "assembly_id": str(assembly_id),
            "max_depth": max_depth
        })
        
        # Build hierarchical structure
        nodes = {}
        root_node = None
        
        for row in result.fetchall():
            # Handle UUID conversion for tree building
            node_id = row.id
            if hasattr(node_id, 'hex'):
                node_id = UUID(node_id.hex)
            elif isinstance(node_id, str):
                node_id = UUID(node_id)
                
            node = {
                "id": node_id,
                "part_no": row.part_no,
                "type": row.type,
                "qty": Decimal(str(row.qty)),
                "children": [] if row.type == "ASSEMBLY" else None
            }
            nodes[node_id] = node
            
            if row.depth == 0:
                root_node = node
        
        # Build parent-child relationships
        for row in result.fetchall():
            if row.depth > 0:
                path_parts = row.path_str.split(',')
                if len(path_parts) >= 2:
                    parent_id = UUID(path_parts[-2])
                    child_id = row.id
                    if hasattr(child_id, 'hex'):
                        child_id = UUID(child_id.hex)
                    elif isinstance(child_id, str):
                        child_id = UUID(child_id)
                        
                    if parent_id in nodes and nodes[parent_id]["children"] is not None:
                        if child_id in nodes:
                            nodes[parent_id]["children"].append(nodes[child_id])
        
        return root_node


async def detect_cycle_for_assembly(assembly_id: UUID, max_depth: int) -> bool:
    """
    Defensive cycle detection during BOM traversal.
    
    Args:
        assembly_id: Root assembly UUID
        max_depth: Maximum depth to check
        
    Returns:
        True if cycle detected, False otherwise
    """
    session_factory = get_session_factory()
    async with session_factory() as session:
        # Use the same CTE logic but check for path conflicts
        cycle_query = text("""
            WITH RECURSIVE cycle_check AS (
                SELECT 
                    bom.child_part_id,
                    p.part_type,
                    1 AS depth,
                    ARRAY[bom.parent_part_id] AS path,
                    bom.parent_part_id = bom.child_part_id AS has_cycle
                FROM assembly_bom_items bom
                JOIN parts p ON bom.child_part_id = p.id
                WHERE bom.parent_part_id = :assembly_id
                
                UNION ALL
                
                SELECT 
                    bom.child_part_id,
                    p.part_type,
                    cc.depth + 1 AS depth,
                    cc.path || bom.parent_part_id AS path,
                    bom.parent_part_id = ANY(cc.path) AS has_cycle
                FROM cycle_check cc
                JOIN assembly_bom_items bom ON cc.child_part_id = bom.parent_part_id
                JOIN parts p ON bom.child_part_id = p.id
                WHERE cc.depth < :max_depth
                  AND cc.part_type = 'ASSEMBLY'
                  AND NOT cc.has_cycle
            )
            SELECT COUNT(*) FROM cycle_check WHERE has_cycle = true
        """)
        
        result = await session.execute(cycle_query, {
            "assembly_id": str(assembly_id),
            "max_depth": max_depth
        })
        
        cycle_count = result.scalar() or 0
        return cycle_count > 0 