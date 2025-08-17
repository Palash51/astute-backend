from fastapi import APIRouter
from app.core.logging import LoggingRoute

router = APIRouter(route_class=LoggingRoute)


@router.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "ok"} 