"""LLM tracing example — record prompt/response with trace_prompt()."""

import asyncio

from replay.sdk import ReplayClient
from replay.sdk.llm import trace_prompt


async def fake_llm_call(prompt: str) -> dict:
    """Simulates an LLM API call."""
    await asyncio.sleep(0.05)
    return {
        "content": f"Echo: {prompt}",
        "usage": {
            "prompt_tokens": len(prompt.split()),
            "completion_tokens": 10,
            "total_tokens": len(prompt.split()) + 10,
        },
        "finish_reason": "stop",
    }


async def main() -> None:
    async with ReplayClient.configure(
        service_name="llm-example",
        storage_url="sqlite:///llm_example.db",
        console_export=True,
    ) as client:
        await client.initialize()

        prompt = "What is the capital of France?"

        async with trace_prompt("fake-gpt-4", prompt, provider="fake") as ctx:
            response = await fake_llm_call(prompt)
            ctx["response"] = response["content"]
            ctx["token_usage"] = response["usage"]
            ctx["finish_reason"] = response["finish_reason"]

        print(f"Response: {ctx['response']}")
        await client.tracer.force_flush()
        print("\nPrompt event stored. Run: uv run replay trace list")


if __name__ == "__main__":
    asyncio.run(main())
