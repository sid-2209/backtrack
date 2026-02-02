# Backtrack Storage

PostgreSQL + pgvector storage layer for VLM memories.

## Features

- SQLAlchemy async ORM
- pgvector similarity search
- Multi-tenant support
- Video frame storage

## Usage

```python
from backtrack_storage import Database, MemoryRepository

db = Database()
await db.connect()

async with db.session() as session:
    repo = MemoryRepository(session)
    memory = await repo.create(user_id="user1", tenant_id="default")
```
