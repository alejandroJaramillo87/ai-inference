"""GPU/VRAM hardware suite (WI-3): sm_120 presence and bf16 compute at the
smoke tier; near-capacity allocation at the full tier.
"""

from __future__ import annotations

import pytest

pytestmark = [pytest.mark.gpu, pytest.mark.platform]

REQUIRED_CAPABILITY = (12, 0)  # RTX 5090, Blackwell sm_120


@pytest.mark.hw_smoke
class TestGpuSmoke:
    def test_cuda_device_present(self, cuda):
        assert cuda.cuda.device_count() >= 1

    def test_compute_capability_sm120(self, cuda):
        assert cuda.cuda.get_device_capability(0) == REQUIRED_CAPABILITY

    def test_bf16_matmul_executes(self, cuda):
        a = cuda.randn(256, 256, dtype=cuda.bfloat16, device="cuda")
        out = a @ a
        cuda.cuda.synchronize()
        assert out.dtype == cuda.bfloat16
        assert cuda.isfinite(out.float()).all()


@pytest.mark.hw_full
class TestGpuFull:
    def test_near_capacity_vram_allocation_graceful_oom(self, cuda):
        """Allocate 1GB blocks until OOM: the failure must be a catchable
        torch OOM, most of the 32GB must be reachable, and a small
        allocation must succeed again after cleanup."""
        blocks = []
        one_gb = 1 << 30
        try:
            for _ in range(64):
                blocks.append(cuda.empty(one_gb, dtype=cuda.uint8, device="cuda"))
        except cuda.cuda.OutOfMemoryError:
            pass
        reached = len(blocks)
        del blocks
        cuda.cuda.empty_cache()
        assert reached >= 24, f"only {reached}GB of 32GB VRAM was allocatable"
        probe = cuda.empty(one_gb, dtype=cuda.uint8, device="cuda")
        del probe
        cuda.cuda.empty_cache()
