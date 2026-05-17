"""Basic tracing example — instrument a function with the @trace decorator."""

import asyncio

from replay.sdk import ReplayClient, trace, trace_async


async def main() -> None:
    async with ReplayClient.configure(
        service_name="basic-example",
        storage_url="sqlite:///basic_example.db",
        console_export=True,
    ) as client:
        await client.initialize()

        @trace
        def add(x: int, y: int) -> int:
            return x + y

        @trace_async
        async def multiply(x: int, y: int) -> int:
            await asyncio.sleep(0.01)  # simulate async work
            return x * y

        result1 = add(3, 4)
        result2 = await multiply(5, 6)
        print(f"add(3, 4) = {result1}")
        print(f"multiply(5, 6) = {result2}")

        await client.tracer.force_flush()
        print("\nTraces stored. Run: uv run replay trace list")


if __name__ == "__main__":
    asyncio.run(main())
