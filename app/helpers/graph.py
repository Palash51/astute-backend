"""Graph utilities for BOM cycle detection and tree traversal."""

from typing import Dict, Set, List, Tuple, Optional
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.db.models import AssemblyBOMItem, Part, PartType
from app.db.database import get_session_factory
from app.helpers.errors import CycleDetectedError


# Color states for DFS cycle detection
WHITE = 0  # Unvisited
GRAY = 1   # Currently being processed (in recursion stack)
BLACK = 2  # Completely processed


async def load_graph_for_cycle_check() -> Dict[UUID, Set[UUID]]:
    """
    Load the complete BOM graph from database for cycle detection.
    
    Returns:
        Dictionary mapping parent_id -> set of child_ids
    """
    session_factory = get_session_factory()
    async with session_factory() as session:
        query = select(AssemblyBOMItem.parent_part_id, AssemblyBOMItem.child_part_id)
        result = await session.execute(query)
        rows = result.fetchall()
        
        graph = {}
        for parent_id, child_id in rows:
            if parent_id not in graph:
                graph[parent_id] = set()
            graph[parent_id].add(child_id)
        
        return graph


def apply_proposed_changes(
    graph: Dict[UUID, Set[UUID]], 
    parent_id: UUID, 
    new_children: Set[UUID]
) -> Dict[UUID, Set[UUID]]:
    """
    Apply proposed BOM changes to the graph temporarily for cycle checking.
    
    Args:
        graph: Current graph state
        parent_id: Assembly being modified
        new_children: New set of children for this assembly
        
    Returns:
        Modified graph with proposed changes
    """
    modified_graph = graph.copy()
    
    # Deep copy the sets to avoid modifying original
    for k, v in modified_graph.items():
        modified_graph[k] = v.copy()
    
    # Apply the proposed change
    modified_graph[parent_id] = new_children.copy()
    
    return modified_graph


def has_cycle_dfs(graph: Dict[UUID, Set[UUID]], start_node: UUID) -> bool:
    """
    Detect cycles in the graph using DFS with color marking.
    
    Args:
        graph: Adjacency list representation of the graph
        start_node: Node to start DFS from
        
    Returns:
        True if a cycle is detected, False otherwise
    """
    # Get all nodes in the graph
    all_nodes = set(graph.keys())
    for children in graph.values():
        all_nodes.update(children)
    
    # Initialize colors for all nodes
    colors = {node: WHITE for node in all_nodes}
    
    def dfs(node: UUID) -> bool:
        """
        DFS helper function that returns True if cycle is found.
        """
        if colors[node] == GRAY:
            # Back edge found - cycle detected
            return True
        
        if colors[node] == BLACK:
            # Already processed
            return False
        
        # Mark as currently being processed
        colors[node] = GRAY
        
        # Visit all children
        for child in graph.get(node, set()):
            if dfs(child):
                return True
        
        # Mark as completely processed
        colors[node] = BLACK
        return False
    
    # Start DFS from the specified node
    return dfs(start_node)


async def would_introduce_cycle(parent_id: UUID, new_children: Set[UUID]) -> bool:
    """
    Check if the proposed BOM changes would introduce a cycle.
    
    Args:
        parent_id: Assembly being modified
        new_children: Proposed new children
        
    Returns:
        True if cycle would be introduced, False otherwise
        
    Raises:
        CycleDetectedError: If a cycle is detected
    """
    # Load current graph
    current_graph = await load_graph_for_cycle_check()
    
    # Apply proposed changes
    proposed_graph = apply_proposed_changes(current_graph, parent_id, new_children)
    
    # Check for cycles starting from the modified parent
    if has_cycle_dfs(proposed_graph, parent_id):
        return True
    
    # Also check cycles from any new children that are assemblies
    session_factory = get_session_factory()
    async with session_factory() as session:
        # Get assembly children (parts with type ASSEMBLY)
        query = select(Part.id).where(
            Part.id.in_(new_children),
            Part.part_type == PartType.ASSEMBLY
        )
        result = await session.execute(query)
        assembly_children = {row[0] for row in result.fetchall()}
        
        # Check cycles from each assembly child
        for child_id in assembly_children:
            if has_cycle_dfs(proposed_graph, child_id):
                return True
    
    return False


async def get_bom_tree(
    assembly_id: UUID, 
    max_depth: int = 1, 
    current_depth: int = 0
) -> List[Dict]:
    """
    Get BOM tree with nested children up to specified depth.
    
    Args:
        assembly_id: Root assembly ID
        max_depth: Maximum depth to expand (1 = direct children only)
        current_depth: Current recursion depth (used internally)
        
    Returns:
        List of BOM items with nested children
    """
    if current_depth >= max_depth:
        return []
    
    session_factory = get_session_factory()
    async with session_factory() as session:
        # Get direct children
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
        
        items = []
        for child_id, quantity, part_no, part_type in rows:
            item = {
                "child_id": child_id,
                "child_part_no": part_no,
                "child_type": part_type.value,
                "quantity": quantity
            }
            
            # Recursively get children if this is an assembly and we haven't reached max depth
            if part_type == PartType.ASSEMBLY and current_depth + 1 < max_depth:
                children = await get_bom_tree(child_id, max_depth, current_depth + 1)
                if children:
                    item["children"] = children
            
            items.append(item)
        
        return items


def validate_expansion_depth(depth: Optional[int]) -> int:
    """
    Validate and sanitize expansion depth parameter.
    
    Args:
        depth: Requested expansion depth
        
    Returns:
        Sanitized depth value (capped at 5, minimum 1)
    """
    if depth is None:
        return 1
    
    # Cap at maximum depth of 5 to prevent excessive recursion
    return max(1, min(5, depth)) 