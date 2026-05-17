# Engineering Standards

## Code Quality
- Python 3.11+ only
- ruff for linting + formatting (replaces black/isort/flake8)
- mypy strict mode
- pytest + pytest-asyncio for all tests
- No circular imports (enforced by dependency graph)

## Package Conventions
- All packages use `src/` layout
- All packages include `py.typed` (PEP 561)
- All public APIs documented with type annotations
- Tests in `tests/` directory per package

## Versioning
- Semantic versioning (MAJOR.MINOR.PATCH)
- Breaking changes increment MAJOR
- All packages version-bumped together for V1

## Git
- Main branch is protected
- PR required for all changes
- CI must pass before merge
