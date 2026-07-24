"""Workflow identity helpers."""

from pathlib import Path
from secrets import token_hex

from app.rendering.adapter import RendererName


def create_workflow_id(
    dataset_path: str | Path,
    user_query: str,
    renderer_name: RendererName,
    framework_version: str,
) -> str:
    """Create an opaque unique execution identity for one workflow attempt."""
    del dataset_path, user_query, renderer_name, framework_version
    return f"wf_{token_hex(12)}"
