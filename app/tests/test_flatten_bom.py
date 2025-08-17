"""Integration tests for BOM flattening functionality."""

import pytest
import httpx
from uuid import UUID
from decimal import Decimal


BASE_URL = "http://localhost:8000"


class TestFlattenBOM:
    """Test BOM flattening operations."""
    
    @pytest.mark.asyncio
    async def test_flatten_simple_assembly(self):
        """Test flattening simple assembly with direct CTL children."""
        async with httpx.AsyncClient() as client:
            # Create assembly
            response = await client.post(f"{BASE_URL}/api/v1/parts", json={
                "part_no": "FLATTEN-TEST-001",
                "description": "Flatten Test Assembly",
                "part_type": "ASSEMBLY"
            })
            assembly_id = response.json()["id"]
            
            # Create CTL parts
            ctl_parts = []
            for i in range(2):
                response = await client.post(f"{BASE_URL}/api/v1/parts", json={
                    "part_no": f"FLATTEN-CTL-{i+1:03d}",
                    "description": f"Flatten CTL Part {i+1}",
                    "part_type": "CTL",
                    "section": "50x50",
                    "thickness": 3.0,
                    "cut_length_mm": 100
                })
                ctl_parts.append(response.json()["part_no"])
            
            # Set up BOM
            await client.put(f"{BASE_URL}/api/v1/assemblies/{assembly_id}/bom", json={
                "items": [
                    {"child_part_no": ctl_parts[0], "quantity": 2.0},
                    {"child_part_no": ctl_parts[1], "quantity": 3.5}
                ]
            })
            
            # Test flatten
            response = await client.get(f"{BASE_URL}/api/v1/assemblies/{assembly_id}/bom/flatten")
            assert response.status_code == 200
            
            data = response.json()
            assert data["assembly_id"] == assembly_id
            assert data["assembly_part_no"] == "FLATTEN-TEST-001"
            assert len(data["items"]) == 2
            assert data["total"] == 2
            assert data["meta"]["max_depth"] == 50
            assert data["meta"]["include_tree"] == False
            
            # Verify quantities
            quantities = {item["part_no"]: float(item["total_qty"]) for item in data["items"]}
            assert quantities[ctl_parts[0]] == 2.0
            assert quantities[ctl_parts[1]] == 3.5
    
    @pytest.mark.asyncio
    async def test_flatten_nested_assemblies_with_multiplication(self):
        """Test flattening with nested assemblies and quantity multiplication."""
        async with httpx.AsyncClient() as client:
            # Create parent assembly
            response = await client.post(f"{BASE_URL}/api/v1/parts", json={
                "part_no": "PARENT-FLATTEN",
                "description": "Parent Assembly for Flatten Test",
                "part_type": "ASSEMBLY"
            })
            parent_id = response.json()["id"]
            
            # Create child assembly
            response = await client.post(f"{BASE_URL}/api/v1/parts", json={
                "part_no": "CHILD-FLATTEN",
                "description": "Child Assembly for Flatten Test",
                "part_type": "ASSEMBLY"
            })
            child_id = response.json()["id"]
            
            # Create CTL part
            response = await client.post(f"{BASE_URL}/api/v1/parts", json={
                "part_no": "NESTED-CTL-001",
                "description": "Nested CTL Part",
                "part_type": "CTL",
                "section": "30x30",
                "thickness": 2.0,
                "cut_length_mm": 150
            })
            ctl_part_no = response.json()["part_no"]
            
            # Set up child assembly BOM
            await client.put(f"{BASE_URL}/api/v1/assemblies/{child_id}/bom", json={
                "items": [{"child_part_no": ctl_part_no, "quantity": 4.0}]
            })
            
            # Set up parent assembly BOM
            await client.put(f"{BASE_URL}/api/v1/assemblies/{parent_id}/bom", json={
                "items": [{"child_part_no": "CHILD-FLATTEN", "quantity": 2.5}]
            })
            
            # Test flatten
            response = await client.get(f"{BASE_URL}/api/v1/assemblies/{parent_id}/bom/flatten")
            assert response.status_code == 200
            
            data = response.json()
            assert len(data["items"]) == 1
            assert data["total"] == 1
            
            # Verify quantity multiplication: 2.5 * 4.0 = 10.0
            item = data["items"][0]
            assert item["part_no"] == ctl_part_no
            assert float(item["total_qty"]) == 10.0
    
    @pytest.mark.asyncio
    async def test_flatten_aggregate_multiple_paths(self):
        """Test flattening where same CTL part appears in multiple paths."""
        async with httpx.AsyncClient() as client:
            # Create main assembly
            response = await client.post(f"{BASE_URL}/api/v1/parts", json={
                "part_no": "MULTI-PATH-MAIN",
                "description": "Multi Path Main Assembly",
                "part_type": "ASSEMBLY"
            })
            main_id = response.json()["id"]
            
            # Create two sub-assemblies
            sub1_response = await client.post(f"{BASE_URL}/api/v1/parts", json={
                "part_no": "MULTI-PATH-SUB1",
                "description": "Multi Path Sub Assembly 1",
                "part_type": "ASSEMBLY"
            })
            sub1_id = sub1_response.json()["id"]
            
            sub2_response = await client.post(f"{BASE_URL}/api/v1/parts", json={
                "part_no": "MULTI-PATH-SUB2",
                "description": "Multi Path Sub Assembly 2", 
                "part_type": "ASSEMBLY"
            })
            sub2_id = sub2_response.json()["id"]
            
            # Create shared CTL part
            response = await client.post(f"{BASE_URL}/api/v1/parts", json={
                "part_no": "SHARED-CTL-001",
                "description": "Shared CTL Part",
                "part_type": "CTL",
                "section": "40x40",
                "thickness": 5.0,
                "cut_length_mm": 200
            })
            shared_ctl = response.json()["part_no"]
            
            # Set up sub-assembly BOMs (both reference same CTL)
            await client.put(f"{BASE_URL}/api/v1/assemblies/{sub1_id}/bom", json={
                "items": [{"child_part_no": shared_ctl, "quantity": 3.0}]
            })
            
            await client.put(f"{BASE_URL}/api/v1/assemblies/{sub2_id}/bom", json={
                "items": [{"child_part_no": shared_ctl, "quantity": 5.0}]
            })
            
            # Set up main assembly BOM
            await client.put(f"{BASE_URL}/api/v1/assemblies/{main_id}/bom", json={
                "items": [
                    {"child_part_no": "MULTI-PATH-SUB1", "quantity": 2.0},
                    {"child_part_no": "MULTI-PATH-SUB2", "quantity": 1.0}
                ]
            })
            
            # Test flatten
            response = await client.get(f"{BASE_URL}/api/v1/assemblies/{main_id}/bom/flatten")
            assert response.status_code == 200
            
            data = response.json()
            assert len(data["items"]) == 1
            assert data["total"] == 1
            
            # Verify aggregation: (2.0 * 3.0) + (1.0 * 5.0) = 6.0 + 5.0 = 11.0
            item = data["items"][0]
            assert item["part_no"] == shared_ctl
            assert float(item["total_qty"]) == 11.0
    
    @pytest.mark.asyncio
    async def test_flatten_sorting_and_pagination(self):
        """Test flatten with sorting and pagination options."""
        async with httpx.AsyncClient() as client:
            # Create assembly
            response = await client.post(f"{BASE_URL}/api/v1/parts", json={
                "part_no": "SORT-TEST-ASSEMBLY",
                "description": "Sort Test Assembly",
                "part_type": "ASSEMBLY"
            })
            assembly_id = response.json()["id"]
            
            # Create multiple CTL parts with different quantities
            await client.put(f"{BASE_URL}/api/v1/assemblies/{assembly_id}/bom", json={
                "items": [
                    {"child_part_no": "IU522476", "quantity": 1.0},  # Small Bracket
                    {"child_part_no": "IU522477", "quantity": 5.0}   # Updated Short Beam
                ]
            })
            
            # Test sorting by quantity desc
            response = await client.get(f"{BASE_URL}/api/v1/assemblies/{assembly_id}/bom/flatten?sort_by=total_qty&order=desc")
            assert response.status_code == 200
            
            data = response.json()
            assert len(data["items"]) == 2
            assert float(data["items"][0]["total_qty"]) >= float(data["items"][1]["total_qty"])
            
            # Test pagination
            response = await client.get(f"{BASE_URL}/api/v1/assemblies/{assembly_id}/bom/flatten?page=1&page_size=1")
            assert response.status_code == 200
            
            data = response.json()
            assert len(data["items"]) == 1
            assert data["page"] == 1
            assert data["page_size"] == 1
            assert data["total"] == 2
    
    @pytest.mark.asyncio
    async def test_flatten_include_tree(self):
        """Test flatten with diagnostic tree included."""
        async with httpx.AsyncClient() as client:
            # Use existing assembly with nested structure
            response = await client.get(f"{BASE_URL}/api/v1/assemblies/76f1a7ba-3f05-448b-9a0d-f3fb29f0d0f8/bom/flatten?includeTree=true")
            assert response.status_code == 200
            
            data = response.json()
            assert data["meta"]["include_tree"] == True
            assert data["tree"] is not None
            assert data["tree"]["id"] == "76f1a7ba-3f05-448b-9a0d-f3fb29f0d0f8"
            assert data["tree"]["part_no"] == "A2001"
            assert data["tree"]["type"] == "ASSEMBLY"
    
    @pytest.mark.asyncio
    async def test_flatten_error_cases(self):
        """Test various error cases for flatten operations."""
        async with httpx.AsyncClient() as client:
            # Test invalid assembly ID
            fake_id = "00000000-0000-0000-0000-000000000000"
            response = await client.get(f"{BASE_URL}/api/v1/assemblies/{fake_id}/bom/flatten")
            assert response.status_code == 404
            assert "INVALID_ASSEMBLY" in response.json()["code"]
            
            # Test CTL part instead of assembly
            response = await client.get(f"{BASE_URL}/api/v1/assemblies/800db5ab-94ac-4c6a-a975-80b5ac2477c0/bom/flatten")
            assert response.status_code == 404
            assert "INVALID_ASSEMBLY" in response.json()["code"]
            
            # Test max depth validation (handled by FastAPI validation)
            response = await client.get(f"{BASE_URL}/api/v1/assemblies/76f1a7ba-3f05-448b-9a0d-f3fb29f0d0f8/bom/flatten?maxDepth=1001")
            assert response.status_code == 422  # Validation error
    
    @pytest.mark.asyncio
    async def test_flatten_empty_assembly(self):
        """Test flattening assembly with no BOM items."""
        async with httpx.AsyncClient() as client:
            # Create empty assembly
            response = await client.post(f"{BASE_URL}/api/v1/parts", json={
                "part_no": "EMPTY-ASSEMBLY",
                "description": "Empty Assembly",
                "part_type": "ASSEMBLY"
            })
            assembly_id = response.json()["id"]
            
            # Test flatten (should return empty results)
            response = await client.get(f"{BASE_URL}/api/v1/assemblies/{assembly_id}/bom/flatten")
            assert response.status_code == 200
            
            data = response.json()
            assert data["assembly_id"] == assembly_id
            assert data["items"] == []
            assert data["total"] == 0
    
    @pytest.mark.asyncio
    async def test_flatten_precision_handling(self):
        """Test that decimal precision is handled correctly in calculations."""
        async with httpx.AsyncClient() as client:
            # Create assembly for precision test
            response = await client.post(f"{BASE_URL}/api/v1/parts", json={
                "part_no": "PRECISION-TEST",
                "description": "Precision Test Assembly",
                "part_type": "ASSEMBLY"
            })
            assembly_id = response.json()["id"]
            
            # Use existing CTL part with precise quantities
            await client.put(f"{BASE_URL}/api/v1/assemblies/{assembly_id}/bom", json={
                "items": [{"child_part_no": "IU522476", "quantity": 3.333333}]
            })
            
            # Test flatten
            response = await client.get(f"{BASE_URL}/api/v1/assemblies/{assembly_id}/bom/flatten")
            assert response.status_code == 200
            
            data = response.json()
            assert len(data["items"]) == 1
            
            # Verify precision is maintained
            item = data["items"][0]
            assert item["part_no"] == "IU522476"
            # Should maintain decimal precision
            assert "3.333333" in str(item["total_qty"])


if __name__ == "__main__":
    pytest.main([__file__, "-v"]) 