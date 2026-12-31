from fastapi import APIRouter, Depends, Request
from pydantic import AwareDatetime, BaseModel, Field

from app.api.logs import check_key

router = APIRouter()

class DeployEntry(BaseModel):
    ts: AwareDatetime                        # must include a time zone
    version: str = Field(min_length=1, max_length=50)
    change: str = Field(min_length=1, max_length=500)

@router.post("/deploys", status_code=201)
async def add_deploy(deploy: DeployEntry, request: Request,
                     service: str = Depends(check_key)) -> dict[str, int]:
    # a service sends the same deploy again when it didn't get our reply, so save it only once
    saved = await request.app.state.db.fetch(
        """
        INSERT INTO deploys (service, version, change, ts)
        SELECT $1::text, $2::text, $3::text, $4::timestamptz
        WHERE NOT EXISTS (
            SELECT 1 FROM deploys WHERE service = $1 AND version = $2 AND change = $3 AND ts = $4
        )
        RETURNING id
        """,
        service, deploy.version, deploy.change, deploy.ts)
    return {"saved": len(saved)}
