"""Extraction and validation of IntentTensor provider responses."""

import json
from collections.abc import Mapping
from typing import Any

from pydantic import ValidationError

from app.models.intent import IntentTensor
from app.services.exceptions import IntentParsingError


class IntentTensorParser:
    """Parse an LLM response into a validated IntentTensor."""

    def parse(self, raw_response: str, original_query: str) -> IntentTensor:
        """Extract the first JSON object and validate it as an IntentTensor."""
        payload = self._extract_json_object(raw_response)
        payload["original_query"] = original_query

        try:
            return IntentTensor.model_validate(payload)
        except ValidationError as error:
            summary = self._summarize_validation_errors(error)
            raise IntentParsingError(
                f"Provider response failed IntentTensor validation: {summary}"
            ) from error

    @staticmethod
    def _extract_json_object(raw_response: str) -> dict[str, Any]:
        response = raw_response.strip()
        if not response:
            raise IntentParsingError("Provider returned an empty response")

        decoder = json.JSONDecoder()
        for index, character in enumerate(response):
            if character != "{":
                continue
            try:
                decoded, _ = decoder.raw_decode(response[index:])
            except json.JSONDecodeError:
                continue
            if isinstance(decoded, Mapping):
                return dict(decoded)

        raise IntentParsingError(
            "Provider response does not contain a valid JSON object"
        )

    @staticmethod
    def _summarize_validation_errors(error: ValidationError) -> str:
        summaries = []
        for detail in error.errors(include_input=False, include_url=False):
            location = ".".join(str(item) for item in detail["loc"])
            summaries.append(f"{location}: {detail['msg']}")
        return "; ".join(summaries)
