import asyncio
from typing import TypedDict


class ProbeResult(TypedDict):
    device_id: str
    reachable: bool
    simulated: bool


async def simulate_device_probe(device_id: str) -> ProbeResult:
    await asyncio.sleep(0.2)
    return {"device_id": device_id, "reachable": True, "simulated": True}
