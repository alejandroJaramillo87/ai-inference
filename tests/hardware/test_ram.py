"""Host-RAM hardware suite (WI-3): huge pages and pinned buffers at the
smoke tier.
"""

from __future__ import annotations

import os

import pytest

pytestmark = [pytest.mark.ram, pytest.mark.platform]


def meminfo() -> dict[str, int]:
    values = {}
    with open("/proc/meminfo") as f:
        for line in f:
            key, rest = line.split(":", 1)
            values[key] = int(rest.split()[0])  # kB units except HugePages_*
    return values


@pytest.mark.hw_smoke
class TestRamSmoke:
    @pytest.mark.skipif(
        os.environ.get("HW_HUGEPAGES") != "1",
        reason="optional huge-page pool check; opt in with HW_HUGEPAGES=1",
    )
    def test_huge_pages_available(self):
        """The validated 26% CPU-inference optimization depends on a
        non-zero huge-page pool (docs/optimizations/system-optimizations.md).
        Optional: the pool serves only the llama-cpu service's HUGEPAGES=on
        arm, and that service also runs with HUGEPAGES=off, so the check only
        runs when HW_HUGEPAGES=1 is set."""
        info = meminfo()
        assert info.get("HugePages_Total", 0) > 0, (
            "no huge pages configured; expected the workstation's 2MB pool "
            "(see docs/optimizations and docker/llama-cpu/hugepages/)"
        )

    def test_small_pinned_buffer_allocates(self, cuda):
        buffer = cuda.empty(64 << 20, dtype=cuda.uint8, pin_memory=True)
        assert buffer.is_pinned()
