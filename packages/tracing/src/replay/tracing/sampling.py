"""Sampling strategies for the tracing layer."""

from __future__ import annotations

import random
from abc import ABC, abstractmethod


class Sampler(ABC):
    @abstractmethod
    def should_sample(self, trace_id: str, name: str) -> bool:
        """Return True if this trace/span should be sampled."""


class AlwaysOnSampler(Sampler):
    """Sample 100% of traces (default for development)."""

    def should_sample(self, trace_id: str, name: str) -> bool:
        return True


class AlwaysOffSampler(Sampler):
    """Sample 0% of traces (useful for disabling tracing without code changes)."""

    def should_sample(self, trace_id: str, name: str) -> bool:
        return False


class RatioSampler(Sampler):
    """Sample a fixed fraction of traces based on trace_id hash."""

    def __init__(self, ratio: float) -> None:
        if not 0.0 <= ratio <= 1.0:
            raise ValueError(f"ratio must be in [0.0, 1.0], got {ratio}")
        self._ratio = ratio
        self._upper_bound = int(ratio * (2**64 - 1))

    def should_sample(self, trace_id: str, name: str) -> bool:
        # Use first 16 chars of trace_id as a deterministic hash source.
        try:
            value = int(trace_id[:16], 16)
        except ValueError:
            value = int(random.random() * 2**64)
        return value < self._upper_bound
