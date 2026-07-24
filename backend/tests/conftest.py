"""Test configuration and fixtures."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.config.settings import Environment, Settings
from app.core.bootstrap import create_application


@pytest.fixture
def client() -> Iterator[TestClient]:
    """Create a test client using the testing configuration profile."""
    settings = Settings(environment=Environment.TESTING, _env_file=None)
    with TestClient(create_application(settings)) as test_client:
        yield test_client
