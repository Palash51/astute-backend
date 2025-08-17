# Part Master API Backend

A FastAPI-based backend for managing CTL (Cut-To-Length) Parts and Assembly Parts in an ERP system.

## Quick Start

### Prerequisites
- Docker and Docker Compose
- Python 3.11+ (for local development)

### Running with Docker Compose

1. **Start all services:**
   ```bash
   docker-compose up --build
   ```

2. **Verify the application is running:**
   - API: http://localhost:8000/health
   - API Documentation: http://localhost:8000/docs
   - pgAdmin: http://localhost:5050 (admin@partmaster.com / admin)

3. **Stop services:**
   ```bash
   docker-compose down
   ```

### Local Development

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Start PostgreSQL:**
   ```bash
   docker-compose up db -d
   ```

3. **Run the application:**
   ```bash
   uvicorn app.main:app --reload
   ```

4. **Run tests:**
   ```bash
   pytest
   ```

## Project Structure

```
backend/
├── app/
│   ├── __init__.py
│   ├── main.py              # FastAPI application
│   ├── api/                 # API routes
│   ├── core/                # Configuration and logging
│   ├── db/                  # Database models and setup
│   ├── schemas/             # Pydantic models
│   ├── services/            # Business logic
│   └── tests/               # Test cases
├── docker-compose.yml       # Docker services
├── requirements.txt         # Python dependencies
├── Dockerfile              # App container
└── .env                    # Environment variables
```

## Environment Variables

Key environment variables in `.env`:

- `DATABASE_URL`: PostgreSQL connection string
- `DEBUG`: Enable debug mode
- `SECRET_KEY`: Secret key for security
- `BACKEND_CORS_ORIGINS`: Allowed CORS origins

## API Endpoints

- `GET /` - Root endpoint with API information
- `GET /health` - Health check endpoint
- `GET /docs` - Interactive API documentation (Swagger)

## Database

- **PostgreSQL 16** running in Docker
- **SQLAlchemy 2.0** with async support
- **Alembic** for database migrations (ready for use)

## Development Notes

- Uses **asyncio** for asynchronous operations
- **Structured logging** with request IDs
- **Automatic API documentation** via FastAPI
- **CORS** configured for frontend integration
- **pytest** for testing with async support 