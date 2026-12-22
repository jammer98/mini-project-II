import asyncio
from fastapi import FastAPI
from pydantic import BaseModel, HttpUrl, Field
import json
import redis.asyncio as redis

app = FastAPI()


r  = redis.Redis(host="localhost", port=6379, decode_responses=True)

class BriefRequest(BaseModel):
    url: HttpUrl
    max_length: int = Field(default=300, ge=50, le=1000)

class briefResponse(BaseModel):
    url: str
    summary: str
    length: int


@app.post("/brief", response_model=briefResponse)
async def create_breif(request: BriefRequest):
    cache_key = f"brief:{request.url}:{request.max_length}"

    cached = await r.get(cache_key)
    if cached is not None:
        data = json.loads(cached)
        return briefResponse(**data)
    
    await asyncio.sleep(3)

    fake_summary = f"This is a fake summary of {request.url}"

    response =  briefResponse(
        url=str(request.url),
        summary=fake_summary,
        length=len(fake_summary),
    )

    await r.set(cache_key, response.model_dump_json(), ex=30)

    return response
    