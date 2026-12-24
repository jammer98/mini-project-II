import asyncio
from fastapi import FastAPI
from pydantic import BaseModel, HttpUrl, Field
import json
import redis.asyncio as redis
import uuid 

app = FastAPI()


r  = redis.Redis(host="localhost", port=6379, decode_responses=True)

class BriefRequest(BaseModel):
    url: HttpUrl
    max_length: int = Field(default=300, ge=50, le=1000)

class briefResponse(BaseModel):
    url: str
    summary: str
    length: int


async def log_event(request_id: str, **fields) -> None:
    try:
        await r.xadd("events:brief_pipeline", {"request_id": request_id, **{k: str(v) for k, v in fields.items()}})
    except redis.RedisError:
        pass

@app.post("/brief", response_model=briefResponse)
async def create_breif(request: BriefRequest):

    request_id = str(uuid.uuid4())

    try:
        await r.incr("counter:request_count")
    except redis.RedisError:
        pass

    cache_key = f"brief:{request.url}:{request.max_length}"

    cached = None # default value for cached variable

    try: # this block is for redis dies before the get , and we can do the real work and assume nothing is cached
        cached = await r.get(cache_key)
    except redis.RedisError:
        pass

    if cached is not None:
        await log_event(request_id, url=str(request.url), max_length=str(request.max_length), cached="true")
        data = json.loads(cached)
        return briefResponse(**data)
    
    await asyncio.sleep(3)

    fake_summary = f"This is a fake summary of {request.url}"
    token_count = len(fake_summary.split())

    try:
        await r.incr("counter:token_count", amount=token_count)
    except redis.RedisError:
        pass

    await log_event(request_id, url=str(request.url), step="LLM_Call", max_length=str(request.max_length), cached="false")

    response =  briefResponse(
        url=str(request.url),
        summary=fake_summary,
        length=len(fake_summary),
    )

    try: # this block is for redis dies before the set , and we can do the real work and assume nothing is cached
        await r.set(cache_key, response.model_dump_json(), ex=30)
    except redis.RedisError:
        pass

    await log_event(request_id, url=str(request.url), max_length=str(request.max_length), cached="false")

    return response
    