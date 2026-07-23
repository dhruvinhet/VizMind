"""Workflow identity helpers."""

import hashlib
from pathlib import Path

from app.rendering.adapter import RendererName


def create_workflow_id(
    dataset_path: str | Path,
    user_query: str,
    renderer_name: RendererName,
    framework_version: str,
) -> str:
    """Create a stable invocation ID without influencing domain outputs."""
    material = "\x1f".join(
        (
            str(Path(dataset_path).resolve()).casefold(),
            user_query.strip(),
            renderer_name.value,
            framework_version,
        )
    ).encode("utf-8")
    return f"wf_{hashlib.sha256(material).hexdigest()[:24]}"
