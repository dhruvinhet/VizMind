"""Provider behavior across synchronous workflow event-loop boundaries."""

import asyncio
from types import TracebackType
from typing import Any, Self

import httpx
import pytest

from app.config.settings import Settings
from app.providers.base import ProviderConfigurationError
from app.providers.nvidia import NVIDIAProvider
from app.providers.ollama import OllamaProvider


class FakeAsyncClient:
    """Minimal request-scoped client used to prove fresh-client behavior."""

    instances = 0

    def __init__(self, *args: object, **kwargs: object) -> None:
        del args, kwargs
        type(self).instances += 1

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        exception_type: type[BaseException] | None,
        exception: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        del exception_type, exception, traceback

    async def post(self, path: str, *, json: dict[str, Any]) -> httpx.Response:
        del json
        request = httpx.Request("POST", f"https://provider.test{path}")
        if path == "/api/chat":
            return httpx.Response(
                200,
                request=request,
                json={"message": {"content": '{"task":"summary"}'}},
            )
        return httpx.Response(
            200,
            request=request,
            json={"choices": [{"message": {"content": '{"task":"summary"}'}}]},
        )

    async def get(self, path: str) -> httpx.Response:
        return httpx.Response(
            200,
            request=httpx.Request("GET", f"https://provider.test{path}"),
            json={},
        )


@pytest.mark.parametrize("provider_name", ["nvidia", "ollama"])
def test_provider_supports_repeated_calls_from_fresh_event_loops(
    provider_name: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(httpx, "AsyncClient", FakeAsyncClient)
    FakeAsyncClient.instances = 0
    settings = Settings(nvidia_api_key="test-key")
    provider = (
        NVIDIAProvider(settings)
        if provider_name == "nvidia"
        else OllamaProvider(settings)
    )

    asyncio.run(provider.initialize())
    first = asyncio.run(provider.generate_structured_response("first"))
    second = asyncio.run(provider.generate_structured_response("second"))

    assert first == second == '{"task":"summary"}'
    assert FakeAsyncClient.instances == 2


def test_closed_provider_rejects_new_requests(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(httpx, "AsyncClient", FakeAsyncClient)
    provider = NVIDIAProvider(Settings(nvidia_api_key="test-key"))

    asyncio.run(provider.initialize())
    asyncio.run(provider.close())

    with pytest.raises(ProviderConfigurationError, match="not initialized"):
        asyncio.run(provider.generate_structured_response("after close"))
