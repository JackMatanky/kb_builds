#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.13"
# dependencies = []
# [tool.ruff]
# line-length = 80
# [tool.ruff.lint]
# select = ["E", "F", "W", "I", "D"]
# ignore = ["D203", "D213", "D400", "D415"]
# [tool.ruff.lint.isort]
# combine-as-imports = true
# [tool.ruff.format]
# quote-style = "double"
# indent-style = "space"
# ///
"""Podman preflight checks and isolated Freerouting container execution."""

from __future__ import annotations

from collections.abc import Callable
import json
from pathlib import Path
import subprocess
import time
from typing import Any
import uuid

from common import require_file  # ty: ignore[import-not-found]
from toolchain import TIMEOUT, command  # ty: ignore[import-not-found]

ROUTER_ARGS = [
    "java",
    "-jar",
    "/app/freerouting-executable.jar",
    "-de",
    "/input/board.dsn",
    "-do",
    "/output/board.ses",
    "--gui.enabled=false",
    "-da",
    "-mp",
    "100",
    "--user_data_path=/output/state",
]
PINNED_IMAGE = (
    "ghcr.io/freerouting/freerouting"
    "@sha256:6c195891c9b1d62620c140784ab91285b9350d12d905693defe0162eb128cf8e"
)
FREEROUTING_VERSION = "2.5.0"


def check_podman(
    image: str, run_command: Callable[..., str] = command
) -> dict[str, Any]:
    """Verify Podman availability and the pinned Freerouting image digest."""
    if image != PINNED_IMAGE:
        raise ValueError(
            "KB_ROUTE_IMAGE does not match the supported pinned "
            f"Freerouting release: {PINNED_IMAGE}"
        )
    version = run_command(["podman", "--version"])
    try:
        run_command(["podman", "info", "--format", "json"])
    except (ValueError, subprocess.SubprocessError) as exc:
        raise ValueError(
            f"Podman unavailable: {exc}. "
            "Start the existing VM with podman machine start."
        ) from exc
    try:
        inspected = json.loads(
            run_command(["podman", "image", "inspect", image])
        )
    except (ValueError, subprocess.SubprocessError) as exc:
        raise ValueError(
            f"Pinned image unavailable. Run: podman pull {image}"
        ) from exc
    if (
        not isinstance(inspected, list)
        or len(inspected) != 1
        or not isinstance(inspected[0], dict)
        or inspected[0].get("Digest") != image.split("@", 1)[1]
    ):
        raise ValueError(
            "Podman image identity does not match the pinned manifest digest"
        )
    return {"version": version, "image": image, "inspect": inspected}


def route_container(
    image: str,
    dsn_dir: Path,
    output: Path,
    log_dir: Path,
    summary: dict[str, Any],
    run_command: Callable[..., str] = command,
) -> None:
    """Run Freerouting inside a network-isolated Podman container."""
    output.mkdir()
    # Only this new isolated directory is writable by the image's UID 10001.
    output.chmod(0o777)
    mounts = ["-v", f"{dsn_dir}:/input:ro", "-v", f"{output}:/output:rw"]
    common = ["podman", "run", "--rm", "--network", "none", "--pull", "never"]
    check_cmd = (
        "id && java -version && test -r /input/board.dsn && test -w /output"
    )
    run_command(
        common + mounts + ["--entrypoint", "/bin/sh", image, "-c", check_cmd],
        log_dir / "mount-check.log",
    )
    name = f"kb-route-{uuid.uuid4().hex}"
    router_info: dict[str, Any] = {
        "image": image,
        "arguments": ROUTER_ARGS,
        "timeout_seconds": TIMEOUT,
        "container": name,
    }
    summary["router"] = router_info
    start = time.monotonic()
    try:
        run_command(
            common + ["--name", name] + mounts + [image] + ROUTER_ARGS,
            log_dir / "freerouting.log",
            timeout=TIMEOUT,
        )
        router_info["exit_status"] = 0
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        router_info["exit_status"] = getattr(exc, "returncode", None)
        router_info["timed_out"] = getattr(exc, "timed_out", False)
        # Killing the client does not guarantee its VM-side container stopped.
        run_command(
            ["podman", "rm", "-f", "--ignore", name],
            log_dir / "container-cleanup.log",
        )
        raise
    finally:
        router_info["runtime_seconds"] = time.monotonic() - start
    require_file(output / "board.ses")
