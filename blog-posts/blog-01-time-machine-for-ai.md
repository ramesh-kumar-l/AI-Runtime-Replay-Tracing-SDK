# I Built a Time Machine for AI Agents: Deterministic Replay for LLM Systems

*How I built a runtime trace capture and replay engine that lets you re-execute any LLM agent run — frozen in time, without paying the API again.*

---

Every time your LLM agent fails in production, you face the same brutal trade-off: to reproduce the bug, you have to pay the API cost again. You resubmit the prompt. You hope the model returns something similar. You cross your fingers that the external tool calls return the same data. You're not debugging — you're gambling.

I built a system to change that. The **AI Runtime Replay + Tracing SDK** captures every execution as a structured trace, persists it locally, and lets you replay any run deterministically — using the original inputs, the original timestamps, and recorded outputs — without touching the API at all.

This post walks through the architecture.

---

## The Problem with LLM Debugging

Traditional software debugging has a secret weapon: **determinism**. A Python function given the same input returns the same output. You can add a breakpoint, re-run the test, and the world resets to exactly where it was.

LLM agents break all of this:

1. **Non-determinism at the model layer.** Even with `temperature=0`, many models don't guarantee identical outputs across calls.
2. **External state.** Your agent calls a search engine, reads a database, checks the current time. Every re-run may return different data.
3. **Cost.** Debugging a GPT-4o agent at $0.0025 per 1K tokens means every re-run costs money. A long agentic loop can cost dollars per reproduction attempt.
4. **Speed.** LLM calls take 2–30 seconds. Waiting through the full pipeline on every debug iteration is exhausting.

The result: engineers don't reproduce bugs. They write "I can't repro" and move on. This is unacceptable for production systems.

---

## The Solution: Capture Once, Replay Forever

The insight is simple: if you can't replay what happened, record enough that you don't need to re-run anything.

Here's what the SDK captures for every execution:

```
Span: "llm.gpt-4o"
  start_time: 2026-05-17T14:32:01.045Z
  end_time:   2026-05-17T14:32:03.891Z
  status: OK
  attributes:
    llm.model: "gpt-4o"
    llm.provider: "openai"
    llm.prompt_length: 342
    llm.total_tokens: 487
    llm.latency_ms: 2846.1

PromptEvent (raw_events table):
  model: "gpt-4o"
  prompt: "Summarize the following article: ..."
  response: "The article discusses..."
  token_usage: {prompt_tokens: 312, completion_tokens: 175, total_tokens: 487}
  finish_reason: "stop"
  latency_ms: 2846.1
```

Every span, every event, every attribute — persisted to SQLite with a single decorator.

---

## Instrumenting Your Agent: Three Lines of Code

### Option 1: Decorator (zero boilerplate)

```python
from replay.sdk import trace, trace_async, ReplayClient

async with ReplayClient.configure(service_name="my-agent") as client:

    @trace_async
    async def call_tool(name: str, input_data: dict) -> dict:
        return await execute_tool(name, input_data)

    @trace_async
    async def run_agent_loop(task: str) -> str:
        plan = await plan_task(task)
        for step in plan:
            result = await call_tool(step.tool, step.input)
            # ... process result
        return final_answer
```

Every call to `run_agent_loop` and `call_tool` is now a recorded span. The decorator calls `span.record_exception(exc)` on errors and re-raises — you never lose an exception.

### Option 2: LLM-specific context manager

```python
from replay.sdk.llm import trace_prompt

async with trace_prompt(
    model="gpt-4o",
    prompt=user_message,
    provider="openai",
    system_prompt=system_message,
    client=client,
) as ctx:
    response = await openai_client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role": "user", "content": user_message}],
    )
    ctx["response"] = response.choices[0].message.content
    ctx["token_usage"] = {
        "prompt_tokens": response.usage.prompt_tokens,
        "completion_tokens": response.usage.completion_tokens,
        "total_tokens": response.usage.total_tokens,
    }
    ctx["finish_reason"] = response.choices[0].finish_reason
```

The `trace_prompt` context manager captures the full prompt/response pair as a `PromptEvent` stored in the database alongside the span. You can later retrieve and inspect it without re-running the model.

---

## The Replay Architecture

Once you've captured a trace, replay works through four components:

### 1. ReplayTimeline

Loads the stored trace and orders all spans by `start_time`. This gives us the canonical execution sequence.

```python
timeline = ReplayTimeline(original_trace)
# Produces: [span_0, span_1, span_2, ...] ordered chronologically
```

### 2. DeterministicContext

This is the "time machine" — it neutralizes all sources of non-determinism.

```python
@dataclass
class DeterministicContext:
    clock: FrozenClock | None     # returns original timestamps, not wall clock
    interceptor: CallInterceptor | None  # returns recorded outputs, not live calls
    rng_seed: int | None          # seeds any RNG for reproducible randomness
```

`FrozenClock` is the most important component:

```python
class FrozenClock:
    """Returns timestamps from the original trace timeline, not wall-clock time."""

    def __init__(self, timestamps: list[datetime]) -> None:
        self._timestamps = iter(timestamps)
        self._last = datetime.now(UTC)

    def now(self) -> datetime:
        try:
            self._last = next(self._timestamps)
        except StopIteration:
            pass  # Repeat last timestamp for any extra calls
        return self._last
```

When `freeze_time=True`, every call to `utcnow()` inside the replayed execution returns the next timestamp from the original trace — so the replayed spans have exactly the same timing as the originals.

### 3. ReplayExecutor

Steps through the timeline span-by-span, reconstructing the execution:

```python
exec_result = await executor.execute(max_steps=config.max_steps)
```

Each step reconstructs a span using the original span's metadata (name, kind, attributes) and the frozen timestamps. If `capture_checkpoints=True`, it snapshots the full execution state after each step — giving you a "save state" at every point in the run.

### 4. ReplayDiffer

Compares the replayed trace to the original field-by-field:

```python
diffs = differ.diff(original_trace, replayed_trace)
```

A diff looks like:

```python
SpanDiff(
    kind=DiffKind.MODIFIED,
    span_id="a3f2...",
    span_name="llm.gpt-4o",
    field="attributes.llm.total_tokens",
    original_value=487,
    replayed_value=512,
)
```

---

## Running a Replay

```python
from replay.replay_engine import ReplayEngine
from replay.core.replay_models import ReplayConfig
from replay.core.enums import ReplayMode

engine = ReplayEngine(backend)

result = await engine.replay(
    trace_id="3f8a1b2c4d5e6f7a8b9c0d1e2f3a4b5c",
    config=ReplayConfig(
        mode=ReplayMode.FULL,
        freeze_time=True,        # Use original timestamps
        capture_checkpoints=True, # Snapshot state at each step
        rng_seed=42,             # Reproducible randomness
    )
)

print(f"Succeeded: {result.succeeded}")
print(f"Deterministic: {result.deterministic}")
print(f"Steps executed: {result.steps_executed}")
print(f"Duration: {result.duration_ms:.1f}ms")

if result.diffs:
    print("\nDifferences found:")
    for diff in result.diffs:
        print(f"  [{diff.kind}] {diff.span_name}.{diff.field}")
        print(f"    original: {diff.original_value}")
        print(f"    replayed: {diff.replayed_value}")
```

Or from the CLI:

```bash
uv run replay replay run 3f8a1b2c... --checkpoints

# Replaying trace 3f8a1b2c...
# Steps executed: 5
# Deterministic: YES
# Duration: 1.2ms
```

---

## Real-World Use Cases

**1. Regression testing without API calls.**  
Record a set of "golden" agent runs. Before shipping a change, replay them all. If any becomes non-deterministic, your change broke something. Cost: zero API calls.

**2. Root cause analysis.**  
When a user reports "the agent gave a wrong answer," load their trace, replay step-by-step with `max_steps=N`, and inspect the checkpoint at each step. Find the exact moment the execution diverged.

**3. Behavioral testing across model versions.**  
Record traces with GPT-4o. Swap the model in your configuration. Replay the same traces — diffs tell you exactly what changed in the agent's behavior.

**4. Mock-mode integration tests.**  
Set `mock_external_calls=True`. The `CallInterceptor` returns recorded tool outputs instead of making live calls. Your full agent pipeline runs in milliseconds with no external dependencies.

---

## The FAANG Parallel: Canary Testing for AI

Netflix's chaos engineering and canary deployments work by comparing behavior under controlled conditions. Shadow traffic, blue-green deployments, feature flags — all of them test "does the new system behave the same as the old system?"

Deterministic replay is the same idea applied to AI agent execution. Instead of comparing traffic, you're comparing traces. Instead of infrastructure behavior, you're comparing agent reasoning. The primitives are identical: capture a baseline, modify a variable, compare the output.

This pattern becomes critical as agents grow more complex. A 10-step agentic loop with 3 tool calls and a planning step has dozens of decision points where a model change could introduce regressions. Manual QA doesn't scale. Deterministic replay does.

---

## Key Takeaways

- **Traditional debugging assumes determinism — LLM agents break that assumption completely.**
- **Capture once at trace level:** `@trace_async` decorators add zero overhead to the hot path; spans are written asynchronously via `BatchSpanProcessor`.
- **`FrozenClock` is the core primitive:** by replaying timestamps from the original trace, the replayed execution is structurally identical to the original.
- **`SpanDiff` gives you surgical precision:** instead of "something changed," you get exactly which field, on which span, from what value to what value.
- **Mock mode enables free integration testing:** record real executions once, then run your full test suite with zero API calls and millisecond latency.

---

**GitHub:** [AI Runtime Replay + Tracing SDK](https://github.com/ramesh152/ai-runtime-replay-tracing-sdk)

Coming in V2: multi-agent trace correlation, execution graph visualization, and ClickHouse backend for analytics at scale. Follow the repo for updates.
