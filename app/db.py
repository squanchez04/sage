import os
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path

import asyncpg
from dotenv import load_dotenv

load_dotenv()
SCHEMA = Path(__file__).with_name("schema.sql").read_text()

@asynccontextmanager
async def open_db() -> AsyncGenerator[asyncpg.Pool]:
    async with asyncpg.create_pool(
        os.environ["DATABASE_URL"], min_size=0, max_size=5,
        max_inactive_connection_lifetime=60,   # Neon sleeps when idle
    ) as pool:
        await pool.execute(SCHEMA)
        yield pool                             # what does the caller need?