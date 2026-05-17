import pytest

from replay.tracing.tracer import Tracer


@pytest.fixture
def tracer() -> Tracer:
    return Tracer(service_name="test-service")
