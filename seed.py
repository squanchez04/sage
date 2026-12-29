import asyncio
from pathlib import Path

from db import open_db

async def main() -> None:
    async with open_db() as db:
        await db.execute(Path(__file__).with_name("seed.sql").read_text())
        print("logs:", await db.fetchval("SELECT count(*) FROM logs"))
        print("deploys:", await db.fetchval("SELECT count(*) FROM deploys"))

if __name__ == "__main__":
    asyncio.run(main())