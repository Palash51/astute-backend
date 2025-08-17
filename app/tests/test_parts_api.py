"""Tests for Parts API endpoints."""

import pytest
from httpx import AsyncClient
from app.main import app


@pytest.mark.asyncio
async def test_create_ctl_part():
    """Test creating a CTL part."""
    async with AsyncClient(app=app, base_url="http://test") as ac:
        response = await ac.post("/api/v1/parts", json={
            "part_no": "TEST-CTL-001",
            "description": "Test CTL Part",
            "part_type": "CTL",
            "part_weight": 1.500,
            "section": "25x25",
            "thickness": 2.000,
            "cut_length_mm": 100
        })
    
    assert response.status_code == 201
    data = response.json()
    assert data["part_no"] == "TEST-CTL-001"
    assert data["part_type"] == "CTL"
    assert data["version"] == 1


@pytest.mark.asyncio
async def test_create_assembly_part():
    """Test creating an Assembly part."""
    async with AsyncClient(app=app, base_url="http://test") as ac:
        response = await ac.post("/api/v1/parts", json={
            "part_no": "TEST-ASSY-001",
            "description": "Test Assembly Part",
            "part_type": "ASSEMBLY",
            "part_weight": 5.000
        })
    
    assert response.status_code == 201
    data = response.json()
    assert data["part_no"] == "TEST-ASSY-001"
    assert data["part_type"] == "ASSEMBLY"
    assert data["section"] is None


@pytest.mark.asyncio
async def test_create_duplicate_part():
    """Test creating a duplicate part returns 409."""
    async with AsyncClient(app=app, base_url="http://test") as ac:
        # Create first part
        await ac.post("/api/v1/parts", json={
            "part_no": "TEST-DUP-001",
            "description": "Test Duplicate",
            "part_type": "CTL",
            "section": "25x25",
            "thickness": 2.000,
            "cut_length_mm": 100
        })
        
        # Try to create duplicate
        response = await ac.post("/api/v1/parts", json={
            "part_no": "TEST-DUP-001",
            "description": "Another Test",
            "part_type": "CTL",
            "section": "30x30",
            "thickness": 3.000,
            "cut_length_mm": 200
        })
    
    assert response.status_code == 409
    data = response.json()
    assert data["code"] == "DUPLICATE_RESOURCE"


@pytest.mark.asyncio
async def test_list_parts_with_filtering():
    """Test listing parts with filters."""
    async with AsyncClient(app=app, base_url="http://test") as ac:
        # Create test parts
        await ac.post("/api/v1/parts", json={
            "part_no": "FILTER-CTL-001",
            "description": "Filter Test CTL",
            "part_type": "CTL",
            "section": "25x25",
            "thickness": 2.000,
            "cut_length_mm": 100
        })
        
        await ac.post("/api/v1/parts", json={
            "part_no": "FILTER-ASSY-001",
            "description": "Filter Test Assembly",
            "part_type": "ASSEMBLY"
        })
        
        # Test type filter
        response = await ac.get("/api/v1/parts?type=CTL")
        data = response.json()
        assert all(item["part_type"] == "CTL" for item in data["items"])
        
        # Test search filter
        response = await ac.get("/api/v1/parts?q=FILTER")
        data = response.json()
        assert len(data["items"]) >= 2


@pytest.mark.asyncio
async def test_version_conflict_on_update():
    """Test version conflict during update."""
    async with AsyncClient(app=app, base_url="http://test") as ac:
        # Create part
        create_response = await ac.post("/api/v1/parts", json={
            "part_no": "VERSION-TEST-001",
            "description": "Version Test",
            "part_type": "CTL",
            "section": "25x25",
            "thickness": 2.000,
            "cut_length_mm": 100
        })
        part_id = create_response.json()["id"]
        
        # Try to update with wrong version
        response = await ac.patch(f"/api/v1/parts/{part_id}", json={
            "description": "Updated Description",
            "version": 999
        })
        
        assert response.status_code == 412
        data = response.json()
        assert data["code"] == "PRECONDITION_FAILED"


@pytest.mark.asyncio
async def test_get_nonexistent_part():
    """Test getting a non-existent part returns 404."""
    async with AsyncClient(app=app, base_url="http://test") as ac:
        response = await ac.get("/api/v1/parts/550e8400-e29b-41d4-a716-446655440000")
    
    assert response.status_code == 404
    data = response.json()
    assert data["code"] == "NOT_FOUND" 