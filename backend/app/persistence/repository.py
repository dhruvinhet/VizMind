"""Generic repository base implemented only in terms of Storage."""

from pydantic import BaseModel, ValidationError

from app.persistence.exceptions import RecordNotFoundError, SerializationError
from app.persistence.serializers import VersionedSerializer, model_payload
from app.persistence.storage import Storage, StorageEntry


class Repository[ModelT: BaseModel]:
    """Typed model persistence without knowledge of a storage implementation."""

    namespace: str
    kind: str

    def __init__(
        self,
        storage: Storage,
        model_type: type[ModelT],
        *,
        serializer: VersionedSerializer | None = None,
    ) -> None:
        self._storage = storage
        self._model_type = model_type
        self._serializer = serializer or VersionedSerializer()

    def _save(self, key: str, model: ModelT) -> None:
        expires_at = getattr(model, "expires_at", None)
        self._storage.put(
            self.namespace,
            key,
            self._serializer.dumps(self.kind, model_payload(model)),
            expires_at=expires_at,
        )

    def _get(self, key: str) -> ModelT:
        entry = self._storage.get(self.namespace, key)
        if entry is None:
            raise RecordNotFoundError(f"{self.kind} '{key}' was not found")
        return self._decode(entry)

    def _find(self, key: str) -> ModelT | None:
        entry = self._storage.get(self.namespace, key)
        return self._decode(entry) if entry else None

    def _list(self) -> tuple[ModelT, ...]:
        return tuple(
            self._decode(entry) for entry in self._storage.list(self.namespace)
        )

    def delete(self, key: str) -> bool:
        return self._storage.delete(self.namespace, key)

    def _decode(self, entry: StorageEntry) -> ModelT:
        payload = self._serializer.loads(entry.payload, expected_kind=self.kind)
        try:
            return self._model_type.model_validate(payload)
        except ValidationError as error:
            raise SerializationError(
                f"Persisted {self.kind} '{entry.key}' is incompatible"
            ) from error
