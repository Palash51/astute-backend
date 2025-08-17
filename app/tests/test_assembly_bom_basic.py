"""Basic integration tests for Assembly BOM functionality."""

import pytest
import httpx
from uuid import UUID


BASE_URL = "http://localhost:8000"


class TestAssemblyBOM:
    """Test Assembly BOM operations."""
    
    def setup_method(self):
        """Setup test data before each test."""
        self.assembly_id = None
        self.child_parts = []
    
    @pytest.mark.asyncio
    async def test_create_assembly_and_get_empty_bom(self):
        """Test creating assembly and getting empty BOM."""
        async with httpx.AsyncClient() as client:
            # Create assembly
            response = await client.post(f"{BASE_URL}/api/v1/parts", json={
                "part_no": "TEST-ASSEMBLY-001",
                "description": "Test Assembly",
                "part_type": "ASSEMBLY",
                "part_weight": 10.0
            })
            assert response.status_code == 201
            assembly = response.json()
            assembly_id = assembly["id"]
            
            # Get empty BOM
            response = await client.get(f"{BASE_URL}/api/v1/assemblies/{assembly_id}/bom")
            assert response.status_code == 200
            bom = response.json()
            assert bom["assembly_id"] == assembly_id
            assert bom["assembly_part_no"] == "TEST-ASSEMBLY-001"
            assert bom["depth"] == 1
            assert bom["items"] == []
    
    @pytest.mark.asyncio
    async def test_put_bom_complete_replacement(self):
        """Test PUT endpoint for complete BOM replacement."""
        async with httpx.AsyncClient() as client:
            # Create assembly
            response = await client.post(f"{BASE_URL}/api/v1/parts", json={
                "part_no": "TEST-ASSEMBLY-002",
                "description": "Test Assembly 2",
                "part_type": "ASSEMBLY"
            })
            assembly_id = response.json()["id"]
            
            # Create CTL parts
            ctl_parts = []
            for i in range(2):
                response = await client.post(f"{BASE_URL}/api/v1/parts", json={
                    "part_no": f"TEST-CTL-{i+1:03d}",
                    "description": f"Test CTL Part {i+1}",
                    "part_type": "CTL",
                    "section": "50x50",
                    "thickness": 3.0,
                    "cut_length_mm": 100
                })
                ctl_parts.append(response.json()["part_no"])
            
            # Put BOM
            response = await client.put(f"{BASE_URL}/api/v1/assemblies/{assembly_id}/bom", json={
                "items": [
                    {"child_part_no": ctl_parts[0], "quantity": 2.0},
                    {"child_part_no": ctl_parts[1], "quantity": 3.5}
                ]
            })
            assert response.status_code == 200
            bom = response.json()
            assert len(bom["items"]) == 2
            
            # Verify quantities
            quantities = {item["child_part_no"]: float(item["quantity"]) for item in bom["items"]}
            assert quantities[ctl_parts[0]] == 2.0
            assert quantities[ctl_parts[1]] == 3.5
    
    @pytest.mark.asyncio
    async def test_patch_bom_incremental_updates(self):
        """Test PATCH endpoint for incremental BOM updates."""
        async with httpx.AsyncClient() as client:
            # Setup assembly with initial BOM
            response = await client.post(f"{BASE_URL}/api/v1/parts", json={
                "part_no": "TEST-ASSEMBLY-003",
                "description": "Test Assembly 3",
                "part_type": "ASSEMBLY"
            })
            assembly_id = response.json()["id"]
            
            # Create initial BOM
            await client.put(f"{BASE_URL}/api/v1/assemblies/{assembly_id}/bom", json={
                "items": [{"child_part_no": "IU522476", "quantity": 1.0}]
            })
            
            # Patch BOM: update quantity and add new part
            response = await client.patch(f"{BASE_URL}/api/v1/assemblies/{assembly_id}/bom", json={
                "ops": [
                    {"op": "update", "child_part_no": "IU522476", "quantity": 5.0},
                    {"op": "add", "child_part_no": "IU522477", "quantity": 2.0}
                ]
            })
            assert response.status_code == 200
            bom = response.json()
            assert len(bom["items"]) == 2
            
            # Verify changes
            quantities = {item["child_part_no"]: float(item["quantity"]) for item in bom["items"]}
            assert quantities["IU522476"] == 5.0
            assert quantities["IU522477"] == 2.0
    
    @pytest.mark.asyncio
    async def test_nested_bom_expansion(self):
        """Test nested BOM expansion with expandDepth parameter."""
        async with httpx.AsyncClient() as client:
            # Create parent assembly
            response = await client.post(f"{BASE_URL}/api/v1/parts", json={
                "part_no": "PARENT-ASSEMBLY",
                "description": "Parent Assembly",
                "part_type": "ASSEMBLY"
            })
            parent_id = response.json()["id"]
            
            # Create child assembly
            response = await client.post(f"{BASE_URL}/api/v1/parts", json={
                "part_no": "CHILD-ASSEMBLY",
                "description": "Child Assembly",
                "part_type": "ASSEMBLY"
            })
            child_id = response.json()["id"]
            
            # Setup child assembly BOM
            await client.put(f"{BASE_URL}/api/v1/assemblies/{child_id}/bom", json={
                "items": [{"child_part_no": "IU522476", "quantity": 3.0}]
            })
            
            # Setup parent assembly BOM
            await client.put(f"{BASE_URL}/api/v1/assemblies/{parent_id}/bom", json={
                "items": [{"child_part_no": "CHILD-ASSEMBLY", "quantity": 2.0}]
            })
            
            # Test depth=1 (default)
            response = await client.get(f"{BASE_URL}/api/v1/assemblies/{parent_id}/bom")
            bom_depth1 = response.json()
            assert bom_depth1["depth"] == 1
            assert len(bom_depth1["items"]) == 1
            assert bom_depth1["items"][0]["children"] is None
            
            # Test depth=2 (nested)
            response = await client.get(f"{BASE_URL}/api/v1/assemblies/{parent_id}/bom?expandDepth=2")
            bom_depth2 = response.json()
            assert bom_depth2["depth"] == 2
            assert len(bom_depth2["items"]) == 1
            assert bom_depth2["items"][0]["children"] is not None
            assert len(bom_depth2["items"][0]["children"]) == 1
            assert bom_depth2["items"][0]["children"][0]["child_part_no"] == "IU522476"
    
    @pytest.mark.asyncio
    async def test_error_cases(self):
        """Test various error cases and validations."""
        async with httpx.AsyncClient() as client:
            # Test invalid assembly ID
            fake_id = "00000000-0000-0000-0000-000000000000"
            response = await client.get(f"{BASE_URL}/api/v1/assemblies/{fake_id}/bom")
            assert response.status_code == 404
            
            # Test unknown child part
            response = await client.post(f"{BASE_URL}/api/v1/parts", json={
                "part_no": "ERROR-TEST-ASSEMBLY",
                "description": "Error Test Assembly",
                "part_type": "ASSEMBLY"
            })
            assembly_id = response.json()["id"]
            
            response = await client.put(f"{BASE_URL}/api/v1/assemblies/{assembly_id}/bom", json={
                "items": [{"child_part_no": "NONEXISTENT-PART", "quantity": 1.0}]
            })
            assert response.status_code == 400
            assert "UNKNOWN_CHILD" in response.json()["code"]
            
            # Test duplicate children
            response = await client.put(f"{BASE_URL}/api/v1/assemblies/{assembly_id}/bom", json={
                "items": [
                    {"child_part_no": "IU522476", "quantity": 1.0},
                    {"child_part_no": "IU522476", "quantity": 2.0}
                ]
            })
            assert response.status_code == 400
            assert "VALIDATION_ERROR" in response.json()["code"]
            
            # Test self-reference
            response = await client.put(f"{BASE_URL}/api/v1/assemblies/{assembly_id}/bom", json={
                "items": [{"child_part_no": "ERROR-TEST-ASSEMBLY", "quantity": 1.0}]
            })
            assert response.status_code == 400
            assert "VALIDATION_ERROR" in response.json()["code"]


if __name__ == "__main__":
    pytest.main([__file__, "-v"]) 