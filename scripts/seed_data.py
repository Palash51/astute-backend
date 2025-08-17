#!/usr/bin/env python3
"""
Seed script to load sample CTL parts and Assembly parts with BOM relationships.

This script creates realistic manufacturing data for testing the Part Master system.
"""

import asyncio
import sys
import os
from decimal import Decimal
from typing import List, Dict, Any

# Add the project root to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from app.db.database import get_session_factory, init_db
from app.db.models import Part, AssemblyBOMItem, PartType
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError


# Sample CTL Parts Data
CTL_PARTS_DATA = [
    {
        "part_no": "IU522476",
        "description": "Small Bracket",
        "section": "50x50",
        "thickness": Decimal("4.0"),
        "cut_length_mm": 224
    },
    {
        "part_no": "IU522477", 
        "description": "Short Beam",
        "section": "50x50",
        "thickness": Decimal("4.0"),
        "cut_length_mm": 140
    },
    {
        "part_no": "IU522475",
        "description": "Support Plate", 
        "section": "50x50",
        "thickness": Decimal("4.0"),
        "cut_length_mm": 170
    },
    {
        "part_no": "IU541926",
        "description": "Cross Member",
        "section": "50x50", 
        "thickness": Decimal("4.0"),
        "cut_length_mm": 195
    },
    {
        "part_no": "IU522487",
        "description": "Side Panel",
        "section": "20X40",
        "thickness": Decimal("1.6"),
        "cut_length_mm": 2276
    },
    {
        "part_no": "IU522488",
        "description": "Top Support",
        "section": "20X40",
        "thickness": Decimal("1.6"), 
        "cut_length_mm": 1268
    },
    {
        "part_no": "IU522492",
        "description": "Leg Brace",
        "section": "20X40",
        "thickness": Decimal("1.6"),
        "cut_length_mm": 424
    },
    {
        "part_no": "IU522493",
        "description": "Base Mount",
        "section": "30X30",
        "thickness": Decimal("1.8"),
        "cut_length_mm": 1500
    },
    {
        "part_no": "IU522494",
        "description": "Corner Plate",
        "section": "30X30",
        "thickness": Decimal("1.8"),
        "cut_length_mm": 1200
    },
    {
        "part_no": "IU522501",
        "description": "Small Gusset",
        "section": "12X25",
        "thickness": Decimal("1.6"),
        "cut_length_mm": 550
    },
    {
        "part_no": "IU522502",
        "description": "End Cap",
        "section": "12X25",
        "thickness": Decimal("1.6"),
        "cut_length_mm": 480
    },
    {
        "part_no": "IU522503",
        "description": "Mid Brace",
        "section": "12X25",
        "thickness": Decimal("1.6"),
        "cut_length_mm": 150
    },
    {
        "part_no": "IU522504",
        "description": "Vertical Post",
        "section": "20X40",
        "thickness": Decimal("1.6"),
        "cut_length_mm": 3000
    },
    {
        "part_no": "IU522505",
        "description": "Horizontal Post",
        "section": "20X40",
        "thickness": Decimal("1.6"),
        "cut_length_mm": 2500
    },
    {
        "part_no": "IU522506",
        "description": "Brace Rod",
        "section": "20X40",
        "thickness": Decimal("1.6"),
        "cut_length_mm": 1000
    },
    {
        "part_no": "IU522507",
        "description": "Support Pin",
        "section": "50x50",
        "thickness": Decimal("4.0"),
        "cut_length_mm": 80
    },
    {
        "part_no": "IU522508",
        "description": "Mounting Plate",
        "section": "30X30",
        "thickness": Decimal("1.8"),
        "cut_length_mm": 200
    },
    {
        "part_no": "IU522509",
        "description": "Small Connector",
        "section": "30X30",
        "thickness": Decimal("1.8"),
        "cut_length_mm": 100
    },
    {
        "part_no": "IU522510",
        "description": "Frame Section",
        "section": "20X40",
        "thickness": Decimal("1.6"),
        "cut_length_mm": 450
    },
    {
        "part_no": "IU522511",
        "description": "Guide Rail",
        "section": "20X40",
        "thickness": Decimal("1.6"),
        "cut_length_mm": 500
    }
]

# Sample Assembly Parts Data
ASSEMBLY_PARTS_DATA = [
    {
        "part_no": "ASSY-001",
        "description": "Shelf Frame Assembly",
        "part_weight": Decimal("15.5")
    },
    {
        "part_no": "ASSY-002", 
        "description": "Side Support Bracket",
        "part_weight": Decimal("8.2")
    },
    {
        "part_no": "ASSY-003",
        "description": "Display Stand",
        "part_weight": Decimal("25.8")
    },
    {
        "part_no": "ASSY-004",
        "description": "Corner Guard",
        "part_weight": Decimal("3.4")
    }
]

# BOM Relationships Data
BOM_DATA = [
    # ASSY-001: Shelf Frame Assembly
    {
        "parent_part_no": "ASSY-001",
        "child_part_no": "IU522476",
        "quantity": Decimal("2.0")
    },
    {
        "parent_part_no": "ASSY-001",
        "child_part_no": "IU522477", 
        "quantity": Decimal("4.0")
    },
    {
        "parent_part_no": "ASSY-001",
        "child_part_no": "IU522487",
        "quantity": Decimal("1.0")
    },
    
    # ASSY-002: Side Support Bracket
    {
        "parent_part_no": "ASSY-002",
        "child_part_no": "IU522475",
        "quantity": Decimal("2.0")
    },
    {
        "parent_part_no": "ASSY-002",
        "child_part_no": "IU522493",
        "quantity": Decimal("1.0")
    },
    
    # ASSY-003: Display Stand
    {
        "parent_part_no": "ASSY-003",
        "child_part_no": "IU522504",
        "quantity": Decimal("2.0")
    },
    {
        "parent_part_no": "ASSY-003",
        "child_part_no": "IU522505",
        "quantity": Decimal("2.0")
    },
    {
        "parent_part_no": "ASSY-003",
        "child_part_no": "IU522506",
        "quantity": Decimal("4.0")
    },
    
    # ASSY-004: Corner Guard
    {
        "parent_part_no": "ASSY-004",
        "child_part_no": "IU522508",
        "quantity": Decimal("2.0")
    },
    {
        "parent_part_no": "ASSY-004", 
        "child_part_no": "IU522509",
        "quantity": Decimal("4.0")
    }
]


async def create_ctl_parts(session_factory) -> Dict[str, str]:
    """
    Create CTL parts and return mapping of part_no -> part_id.
    
    Args:
        session_factory: Database session factory
        
    Returns:
        Dictionary mapping part_no to part_id (UUID)
    """
    print("🔧 Creating CTL Parts...")
    part_mapping = {}
    
    async with session_factory() as session:
        for i, part_data in enumerate(CTL_PARTS_DATA, 1):
            try:
                # Create CTL part
                part = Part(
                    part_no=part_data["part_no"],
                    description=part_data["description"],
                    part_type=PartType.CTL,
                    section=part_data["section"],
                    thickness=part_data["thickness"],
                    cut_length_mm=part_data["cut_length_mm"],
                    part_weight=None  # CTL parts don't typically have overall weight
                )
                
                session.add(part)
                await session.flush()  # Flush to get the ID
                
                part_mapping[part_data["part_no"]] = str(part.id)
                print(f"  ✅ {i:2d}. {part_data['part_no']} - {part_data['description']}")
                
            except IntegrityError as e:
                await session.rollback()
                print(f"  ⚠️  {i:2d}. {part_data['part_no']} - Already exists (skipping)")
                
                # Get existing part ID
                query = select(Part.id).where(Part.part_no == part_data["part_no"])
                result = await session.execute(query)
                existing_id = result.scalar_one_or_none()
                if existing_id:
                    part_mapping[part_data["part_no"]] = str(existing_id)
                continue
        
        await session.commit()
    
    print(f"✅ Created/Found {len(part_mapping)} CTL parts")
    return part_mapping


async def create_assembly_parts(session_factory) -> Dict[str, str]:
    """
    Create Assembly parts and return mapping of part_no -> part_id.
    
    Args:
        session_factory: Database session factory
        
    Returns:
        Dictionary mapping part_no to part_id (UUID)
    """
    print("\n🏗️  Creating Assembly Parts...")
    assembly_mapping = {}
    
    async with session_factory() as session:
        for i, assembly_data in enumerate(ASSEMBLY_PARTS_DATA, 1):
            try:
                # Create Assembly part
                assembly = Part(
                    part_no=assembly_data["part_no"],
                    description=assembly_data["description"],
                    part_type=PartType.ASSEMBLY,
                    part_weight=assembly_data["part_weight"],
                    # Assembly parts don't have CTL-specific fields
                    section=None,
                    thickness=None,
                    cut_length_mm=None
                )
                
                session.add(assembly)
                await session.flush()  # Flush to get the ID
                
                assembly_mapping[assembly_data["part_no"]] = str(assembly.id)
                print(f"  ✅ {i}. {assembly_data['part_no']} - {assembly_data['description']}")
                
            except IntegrityError as e:
                await session.rollback()
                print(f"  ⚠️  {i}. {assembly_data['part_no']} - Already exists (skipping)")
                
                # Get existing assembly ID
                query = select(Part.id).where(Part.part_no == assembly_data["part_no"])
                result = await session.execute(query)
                existing_id = result.scalar_one_or_none()
                if existing_id:
                    assembly_mapping[assembly_data["part_no"]] = str(existing_id)
                continue
        
        await session.commit()
    
    print(f"✅ Created/Found {len(assembly_mapping)} Assembly parts")
    return assembly_mapping


async def create_bom_relationships(session_factory, part_mapping: Dict[str, str], assembly_mapping: Dict[str, str]):
    """
    Create BOM relationships between Assembly and CTL parts.
    
    Args:
        session_factory: Database session factory
        part_mapping: CTL part_no -> part_id mapping
        assembly_mapping: Assembly part_no -> part_id mapping
    """
    print("\n📋 Creating BOM Relationships...")
    
    # Combine mappings for easier lookup
    all_parts = {**part_mapping, **assembly_mapping}
    
    async with session_factory() as session:
        bom_count = 0
        current_assembly = None
        
        for bom_item in BOM_DATA:
            parent_part_no = bom_item["parent_part_no"]
            child_part_no = bom_item["child_part_no"]
            quantity = bom_item["quantity"]
            
            # Print assembly header when we encounter a new one
            if current_assembly != parent_part_no:
                current_assembly = parent_part_no
                assembly_desc = next(a["description"] for a in ASSEMBLY_PARTS_DATA if a["part_no"] == parent_part_no)
                print(f"\n  🔗 {parent_part_no} ({assembly_desc}):")
            
            # Validate parent and child exist
            if parent_part_no not in all_parts:
                print(f"    ❌ Parent part {parent_part_no} not found!")
                continue
                
            if child_part_no not in all_parts:
                print(f"    ❌ Child part {child_part_no} not found!")
                continue
            
            try:
                # Create BOM item
                bom_item_obj = AssemblyBOMItem(
                    parent_part_id=all_parts[parent_part_no],
                    child_part_id=all_parts[child_part_no],
                    quantity=quantity
                )
                
                session.add(bom_item_obj)
                bom_count += 1
                
                # Get child description for display
                child_desc = None
                for ctl in CTL_PARTS_DATA:
                    if ctl["part_no"] == child_part_no:
                        child_desc = ctl["description"]
                        break
                
                print(f"    ✅ {child_part_no} × {quantity} - {child_desc}")
                
            except IntegrityError as e:
                await session.rollback()
                print(f"    ⚠️  {child_part_no} × {quantity} - Already exists (skipping)")
                continue
        
        await session.commit()
    
    print(f"\n✅ Created {bom_count} BOM relationships")


async def verify_data(session_factory):
    """
    Verify that the seeded data was created correctly.
    
    Args:
        session_factory: Database session factory
    """
    print("\n🔍 Verifying Seeded Data...")
    
    async with session_factory() as session:
        # Count CTL parts
        ctl_query = select(Part).where(Part.part_type == PartType.CTL)
        ctl_result = await session.execute(ctl_query)
        ctl_parts = ctl_result.scalars().all()
        
        # Count Assembly parts
        assembly_query = select(Part).where(Part.part_type == PartType.ASSEMBLY)
        assembly_result = await session.execute(assembly_query)
        assembly_parts = assembly_result.scalars().all()
        
        # Count BOM items
        bom_query = select(AssemblyBOMItem)
        bom_result = await session.execute(bom_query)
        bom_items = bom_result.scalars().all()
        
        print(f"  📊 Total CTL Parts: {len(ctl_parts)}")
        print(f"  📊 Total Assembly Parts: {len(assembly_parts)}")
        print(f"  📊 Total BOM Items: {len(bom_items)}")
        
        # Show sample of each type
        print(f"\n  🔧 Sample CTL Parts:")
        for part in ctl_parts[:5]:
            print(f"    • {part.part_no} - {part.description} ({part.section}, {part.thickness}mm)")
        if len(ctl_parts) > 5:
            print(f"    ... and {len(ctl_parts) - 5} more")
            
        print(f"\n  🏗️  Sample Assembly Parts:")
        for assembly in assembly_parts[:5]:
            print(f"    • {assembly.part_no} - {assembly.description}")
        if len(assembly_parts) > 5:
            print(f"    ... and {len(assembly_parts) - 5} more")


async def main():
    """Main function to run the seed script."""
    print("🌱 Part Master Seed Script")
    print("=" * 50)
    
    try:
        # Initialize database connection
        await init_db()
        session_factory = get_session_factory()
        
        # Create CTL parts
        part_mapping = await create_ctl_parts(session_factory)
        
        # Create Assembly parts
        assembly_mapping = await create_assembly_parts(session_factory)
        
        # Create BOM relationships
        await create_bom_relationships(session_factory, part_mapping, assembly_mapping)
        
        # Verify data
        await verify_data(session_factory)
        
        print("\n🎉 Seed script completed successfully!")
        print("\n💡 Try these commands to test:")
        print("  • List all parts: GET /api/v1/parts")
        print("  • Get ASSY-001 BOM: GET /api/v1/assemblies/{assy-001-id}/bom")
        print("  • Flatten ASSY-003: GET /api/v1/assemblies/{assy-003-id}/bom/flatten")
        
    except Exception as e:
        print(f"\n❌ Error running seed script: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main()) 