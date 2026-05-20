# Python Monorepo Done Right: 10 Packages, One Workspace, Zero Import Hell

*How I structured a production Python monorepo using uv workspaces, PEP 420 namespace packages, and hatchling — and the specific mistakes I had to fix along the way.*

---

Every Python monorepo I'd seen before building this one was held together with duct tape. `sys.path` mutations in conftest files. Relative imports that only worked when you ran pytest from a specific directory. Circular imports discovered at midnight because the CI matrix used a different working directory than local dev. mypy complaining about source files found twice.

I built a 10-package monorepo using modern Python tooling and hit every one of these problems. This post is the guide I wish I had.

---

## Why a Monorepo?

The **AI Runtime Replay + Tracing SDK** has a clean dependency graph:

```
replay.core          ← zero heavy deps, pure types
  ├── replay.storage
  └── replay.tracing
        └── replay.replay_engine
              └── replay.sdk
                    └── replay.cli
```

Each layer depends only on layers below it. This structure makes sense as separate packages because:

1. **Consumers can install only what they need.** A user who only wants to inspect stored traces doesn't need `replay.sdk` or `replay.replay_engine`.
2. **Type boundaries are enforced at import time.** If `replay.core` accidentally imports from `replay.tracing`, uv install will fail.
3. **Each package has its own tests, version, and changelog.**

But they also need to develop together. When I change a model in `replay.core`, I want to test the ripple effect in `replay.sdk` without publishing a new version. That's the monorepo use case.

---

## The Stack

| Tool | Role |
|---|---|
| **uv** | Package manager + workspace orchestrator |
| **hatchling** | Build backend for each package |
| **PEP 420** | Namespace packages — `replay.*` shared across 10 packages |
| **ruff** | Lint + format |
| **mypy** | Type checking (strict mode) |
| **pytest** | Tests with `--import-mode=importlib` |

---

## Root `pyproject.toml` — The Keystone

The root `pyproject.toml` is not itself a Python package. It's the workspace orchestrator.

```toml
[tool.uv.workspace]
members = [
    "packages/core",
    "packages/storage",
    "packages/tracing",
    "packages/sdk",
    "packages/replay-engine",
    "packages/cli",
    "packages/otel",
    "packages/security",
    "packages/testing",
    "packages/memory-bank",
    "apps/api-server",
]

[tool.uv]
dev-dependencies = [
    "pytest>=8.0",
    "pytest-asyncio>=0.23",
    "mypy>=1.10",
    "ruff>=0.4",
    "httpx>=0.27",
    "freezegun>=1.5",
]
```

`uv sync` reads this, creates a single shared virtual environment, and installs all 10 packages in editable mode. One command, one virtualenv, all packages linked.

---

## Each Package's `pyproject.toml`

Every package follows the same template:

```toml
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "replay-storage"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = [
    "replay-core",     # workspace-local dep
    "aiosqlite>=0.20",
]

[tool.hatch.build.targets.wheel]
packages = ["src/replay"]   # ← points to the namespace root
```

The critical line is `packages = ["src/replay"]`. This tells hatchling to include the `replay/` directory from `src/` when building the wheel. It does **not** mean this package owns the entire `replay` namespace — it just provides its slice of it.

---

## PEP 420 Namespace Packages: The Secret Ingredient

This is the most important architectural decision, and the most commonly misunderstood.

The `replay.*` namespace is **shared** across all 10 packages. `replay.core`, `replay.storage`, `replay.tracing` — they all live under `replay.*`. But they are separate packages installed from separate directories.

Python achieves this via **PEP 420 implicit namespace packages**: a directory without `__init__.py` can span multiple filesystem locations. Python's import system finds all of them and stitches them together.

The layout for two packages looks like:

```
packages/core/src/
    replay/             ← NO __init__.py here
        core/
            __init__.py ← package has __init__.py
            models.py
            utils.py

packages/storage/src/
    replay/             ← NO __init__.py here
        storage/
            __init__.py ← package has __init__.py
            sqlite.py
```

After `uv sync`, Python sees:

```python
import replay.core     # works — from packages/core/src/replay/core/
import replay.storage  # works — from packages/storage/src/replay/storage/
```

**The rule:** Never put `__init__.py` at the namespace root (`src/replay/__init__.py`). If any package does this, it "claims" the `replay` namespace for itself and all other packages' slices become invisible.

I verified this by looking at what happens when you accidentally add it:

```
ImportError: cannot import name 'storage' from 'replay'
    (E:\...\packages\core\src\replay\__init__.py)
```

Python finds `core`'s `__init__.py` first, thinks it owns the entire `replay` namespace, and never looks at `storage`.

---

## mypy and the "Source File Found Twice" Error

Once the packages work at runtime, mypy needs its own configuration. Without it, you get:

```
error: Source file found twice under different module names:
    "replay.core.models" and "packages.core.src.replay.core.models"
```

mypy is finding the file twice: once because you passed `packages/` as the search path, and once because Python's import system resolved `replay.core` through `packages/core/src/`. Both point to the same file with different module names.

The fix is `mypy_path` — tell mypy exactly where each package's `src/` directory is:

```toml
[tool.mypy]
python_version = "3.11"
strict = true
namespace_packages = true
explicit_package_bases = true
mypy_path = [
    "packages/core/src",
    "packages/storage/src",
    "packages/tracing/src",
    "packages/sdk/src",
    "packages/replay-engine/src",
    "packages/cli/src",
    "packages/otel/src",
    "packages/security/src",
    "packages/testing/src",
    "packages/memory-bank/src",
    "apps/api-server/src",
]
exclude = ["examples/", "benchmarks/", "infra/", ".*/tests/.*"]
```

With `namespace_packages = true` and `explicit_package_bases = true`, mypy knows that `packages/core/src/` is a base directory and `replay/core/models.py` underneath it has the module name `replay.core.models` — matching the runtime import name.

**Add every new package's `src/` to this list.** Forgetting this is the most common cause of mypy failures when adding packages to the workspace.

---

## pytest and the Conftest Collision

The second major pain point: multiple `conftest.py` files.

Every package has `packages/<name>/tests/conftest.py` with its own fixtures. Without the right configuration, pytest loads them all and resolves each one as `tests.conftest` — the same module name. The second one fails:

```
ValueError: Plugin already registered: conftest=tests.conftest
(from /packages/storage/tests/conftest.py)
```

The fix has two parts:

**Part 1: Remove `__init__.py` from all `tests/` directories.**  

With `__init__.py` present, pytest uses the package name (`tests.conftest`) as the module identity. Multiple packages all claim `tests.conftest`. Without `__init__.py`, pytest uses the file system path as the identity. Each `conftest.py` becomes uniquely identified by its path.

**Part 2: Use `--import-mode=importlib` in pytest config.**

```toml
[tool.pytest.ini_options]
asyncio_mode = "auto"
addopts = "--tb=short -q --import-mode=importlib"
```

`importlib` mode is the modern, path-based import mode. It treats each test file as a unique module based on its file path, not its name. This is the correct behavior for monorepos where you have many `test_models.py`, `test_utils.py`, etc. across packages.

The combination — no `__init__.py` + `importlib` mode — makes the test suite fully correct.

---

## Linting and Formatting Across the Workspace

ruff operates at the workspace root — one config, all packages:

```toml
[tool.ruff]
target-version = "py311"

[tool.ruff.lint]
select = ["E", "W", "F", "I", "UP", "B", "C4", "RUF"]
ignore = ["E501"]

[tool.ruff.lint.per-file-ignores]
"**/__init__.py" = ["F401"]  # re-exports are intentional
```

Some rules I had to handle explicitly:

- **UP042:** Use `StrEnum` (Python 3.11+) instead of `class Foo(str, Enum)`. Ruff auto-fixes this but only if you understand the pattern.
- **B027:** Empty methods in ABCs flagged as "not abstract." For intentional no-op defaults, use `# noqa: B027`.
- **RUF006:** Fire-and-forget `asyncio.create_task()` without tracking the result. Use `# noqa: RUF006` only when you genuinely intend fire-and-forget; otherwise track the task.

---

## CI Matrix

```yaml
# .github/workflows/ci.yml
jobs:
  lint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v5
      - run: uv sync
      - run: uv run ruff check . && uv run ruff format --check .

  typecheck:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v5
      - run: uv sync
      - run: uv run mypy packages/ apps/

  test:
    runs-on: ubuntu-latest
    strategy:
      matrix:
        python-version: ["3.11", "3.12"]
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v5
        with:
          python-version: ${{ matrix.python-version }}
      - run: uv sync
      - run: uv run pytest packages/ apps/ tests/ -v --cov
```

Three jobs: lint, typecheck, test matrix. All three must pass. The test matrix covers 3.11 and 3.12 to catch version-specific issues.

---

## vs. Bazel, Pants, and Buck

The heavy monorepo tools (Bazel, Pants, Buck) are built for polyglot repos at massive scale. They give you hermetic builds, remote caching, fine-grained incremental builds, and cross-language dependency management.

For a pure Python repo with fewer than ~50 packages, uv workspaces is the right call:

| Dimension | uv workspaces | Bazel/Pants |
|---|---|---|
| Setup time | 1 hour | Days to weeks |
| Learning curve | Shallow (familiar pyproject.toml) | Steep (BUILD files, Starlark) |
| Remote caching | No (local only) | Yes |
| Cross-language | No | Yes |
| CI integration | Trivial | Complex |
| Python ecosystem compatibility | Native | Wrapper layer |

The tipping point is when you need hermetic builds for reproducibility audits, cross-language dependencies (Rust extensions, Go services), or remote build caching at scale. Below that threshold, uv workspaces gives you 80% of the benefit at 5% of the complexity.

---

## Key Takeaways

- **uv workspaces = one `uv sync`, all packages in editable mode** — the simplest Python monorepo setup that works correctly.
- **PEP 420 namespace packages require zero `__init__.py` at the namespace root** — any package claiming the root breaks all others.
- **`mypy_path` must explicitly list every `packages/*/src/` directory** — without it, mypy finds files twice and fails.
- **Remove `__init__.py` from all `tests/` directories and use `--import-mode=importlib`** — this eliminates the conftest collision problem.
- **One ruff config at the repo root covers all packages** — no per-package linting config needed.

---

**GitHub:** [AI Runtime Replay + Tracing SDK](https://github.com/ramesh152/ai-runtime-replay-tracing-sdk)

V2 will add cross-package dependency graph visualization and automated compatibility checks. Follow the repo for updates.
