"""Shared plumbing for the workstation hardware suites (WI-3).

Both tiers are deselected by default (pyproject addopts); the human runs
them on the workstation:

    uv run pytest -m hw_smoke tests/hardware/    # session-start gate
    uv run pytest -m hw_full tests/hardware/     # per verification phase

Tests FAIL (never skip) when the hardware they exist to prove is absent.
Modules import without torch so torch-free collection stays clean; heavy
imports live inside tests.
"""

from __future__ import annotations

import gc
import warnings

import pytest

AI_DATA_ROOT = "/mnt/ai-data"


@pytest.fixture()
def torch():
    import torch

    return torch


@pytest.fixture()
def cuda(torch):
    """torch with a CUDA device, failing loudly when absent: an hw test
    running on a GPU-less host is a misconfiguration, not a skip.

    A tier runs every module in one process, so a tensor an earlier test left
    in a reference cycle is still on the card when the next test measures or
    allocates. The fixture collects and empties the cache first, then warns
    with the bytes still live: pytest lists the warning under the test that
    inherited them, which names the test before it as the one holding a
    reference.
    """
    assert torch.cuda.is_available(), (
        "CUDA unavailable; hardware tests run on the workstation (RTX 5090) only"
    )
    gc.collect()
    torch.cuda.empty_cache()
    live = torch.cuda.memory_allocated()
    if live:
        warnings.warn(
            f"{live} bytes of CUDA tensors survive from an earlier test in this "
            "process after a collection; the previous GPU test holds a reference",
            stacklevel=1,
        )
    return torch
