"""Lets visitors send fake shoppers to the checkout service and break it. The browser only talks to Sage, never to checkout."""
import asyncio
import os

import httpx
from dotenv import load_dotenv
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ValidationError

load_dotenv()
CHECKOUT_URL = os.getenv("CHECKOUT_URL", "").rstrip("/")   # empty turns the demo off
WAKE_UP_SECONDS = 90                                       # a sleeping checkout needs about a minute to start
router = APIRouter(prefix="/demo")

class CheckoutStatus(BaseModel):
    in_use: int
    size: int
    broken: bool

async def call_checkout(method: str, path: str, seconds: float, **options) -> CheckoutStatus:
    """Calls checkout, and keeps trying until the time is up, because it may still be starting."""
    if not CHECKOUT_URL:
        raise HTTPException(404, detail="The checkout demo isn't set up here.")
    try:
        async with asyncio.timeout(seconds), httpx.AsyncClient(timeout=seconds) as client:
            while True:
                try:
                    res = await client.request(method, CHECKOUT_URL + path, **options)
                    if res.status_code == 429:   # Render limits automatic wake-ups, so more tries won't help
                        raise HTTPException(429, detail=f"Checkout is asleep. Open {httpx.URL(CHECKOUT_URL).host} in a new tab to wake it, then try again.")
                    if res.is_client_error:      # such as a wrong key, which fails every time
                        raise HTTPException(502, detail=f"Checkout refused the request ({res.status_code}).")
                    res.raise_for_status()
                    return CheckoutStatus.model_validate_json(res.content)
                except (httpx.HTTPError, ValidationError):
                    await asyncio.sleep(2)
    except TimeoutError:
        raise HTTPException(503, detail="Checkout isn't responding. Please try again in a minute.")

@router.post("/traffic")
async def send_shoppers() -> CheckoutStatus:
    return await call_checkout("POST", "/traffic", WAKE_UP_SECONDS)   # they order for 2 minutes, a repeat starts the 2 minutes again

@router.post("/spike")
async def spike_traffic() -> CheckoutStatus:
    return await call_checkout("POST", "/spike", WAKE_UP_SECONDS)     # more orders than the pool can take

@router.post("/break")
async def break_checkout() -> CheckoutStatus:                         # a bad deploy that shrinks the pool
    return await call_checkout("POST", "/break", WAKE_UP_SECONDS)   # safe to repeat, a second break changes nothing

@router.get("/status")
async def checkout_status() -> CheckoutStatus:
    return await call_checkout("GET", "/status", 10)
