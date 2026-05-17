"""FastAPI integration example — auto-trace all HTTP requests via ASGI middleware."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from replay.sdk import ReplayClient
from replay.sdk.middleware import TraceMiddleware


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    client = ReplayClient.configure(
        service_name="fastapi-example",
        storage_url="sqlite:///fastapi_example.db",
        console_export=True,
    )
    await client.initialize()
    yield
    await client.shutdown()


app = FastAPI(title="FastAPI + Replay Example", lifespan=lifespan)
app.add_middleware(TraceMiddleware)


@app.get("/")
async def root() -> dict:
    return {"message": "Hello from a traced FastAPI app!"}


@app.get("/compute/{n}")
async def compute(n: int) -> dict:
    from replay.sdk.context import add_span_attribute

    add_span_attribute("compute.input", n)
    result = n * n
    add_span_attribute("compute.result", result)
    return {"input": n, "result": result}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
    # After running, try: uv run replay trace list
