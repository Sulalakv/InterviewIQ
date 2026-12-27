import json
import math
import hashlib
import re
from collections import OrderedDict
from threading import RLock
from time import monotonic, perf_counter

from urllib.request import (
    Request,
    build_opener,
    ProxyHandler
)
from urllib.error import HTTPError, URLError

from backend.app.services.analysis.ollama_client import OllamaError, log_ai_timing


class EmbeddingClient:

    # In-process only. Store complete validated ordered batches, never
    # resume text, model responses, partial batches or final match scores.
    CACHE_VERSION = "embedding-exact-batch-v1"
    CACHE_TTL_SECONDS = 30 * 60
    CACHE_MAX_BATCHES = 24
    CACHE_MAX_VALUES = 1_000_000
    _cache = OrderedDict()
    _cache_lock = RLock()

    def __init__(
        self,
        model: str = "nomic-embed-text:v1.5",
        timeout: int = 120,
        expected_dimensions: int = 768
    ):
        self.model = model
        self.timeout = timeout
        self.expected_dimensions = expected_dimensions

        self.base_url = "http://127.0.0.1:11434"

        self._opener = build_opener(
            ProxyHandler({})
        )
        self._cache_scope = None
        self._runtime_version = None
        self._model_digests = {}
        self.cache_stats = self._empty_cache_stats()

    @staticmethod
    def _empty_cache_stats():
        return {"document_hits": 0, "query_hits": 0,
                "document_misses": 0, "query_misses": 0,
                "identity_verified": False}

    def begin_match(self, scope):
        """Enable caching only for an authenticated owner/resume/job scope.

        Both metadata endpoints are cheap, local, read-only requests. If
        identity cannot be established, run the original embedding path.
        Scope must be assigned by the backend after checking ownership.
        """
        self._cache_scope = None
        self._runtime_version = None
        self._model_digests = {}
        self.cache_stats = self._empty_cache_stats()
        if (not isinstance(scope, tuple) or len(scope) != 3
                or any(type(value) is not int or value <= 0 for value in scope)):
            return
        try:
            def read_metadata(path):
                with self._opener.open(
                    Request(self.base_url + path, method="GET"), timeout=3
                ) as response:
                    return json.loads(response.read(1024 * 1024).decode("utf-8"))

            version_data = read_metadata("/api/version")
            tags = read_metadata("/api/tags")
            version = version_data.get("version")
            models = tags.get("models")
            if (not isinstance(version, str) or not version
                    or not isinstance(models, list)):
                return
            digests = {}
            for item in models:
                if not isinstance(item, dict):
                    continue
                digest = item.get("digest")
                if not isinstance(digest, str) or not re.fullmatch(
                    r"(?:sha256:)?[a-fA-F0-9]{64}", digest
                ):
                    continue
                for name in (item.get("model"), item.get("name")):
                    if isinstance(name, str) and name:
                        digests[name] = digest.lower().removeprefix("sha256:")
            self._runtime_version = version
            self._model_digests = digests
            self._cache_scope = scope
            self.cache_stats["identity_verified"] = self.model_identity(self.model) is not None
        except (OSError, ValueError, AttributeError, TypeError):
            # Metadata is an optional optimization, not a requirement
            # for making an otherwise valid model request.
            return

    def model_identity(self, model):
        digest = self._model_digests.get(model)
        if self._runtime_version and digest:
            return (self._runtime_version, digest)
        return None

    def _cache_key(self, payload, prefix):
        if not self._cache_scope:
            return None
        identity = self.model_identity(self.model)
        if not identity:
            return None
        owner, resume_id, job_id = self._cache_scope
        resource = ("document", resume_id) if prefix == "search_document: " else ("query", job_id)
        # Hash the exact serialized input batch (including order, all
        # prefixes, model and request parameters). Never reorder or
        # combine partial hits: that could change numerical results.
        fingerprint = hashlib.sha256(json.dumps(
            payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")
        ).encode("utf-8")).hexdigest()
        return (self.CACHE_VERSION, owner, resource, self.base_url,
                identity, self.expected_dimensions, fingerprint)

    @classmethod
    def _prune_cache(cls, now):
        for key, (stored_at, _) in list(cls._cache.items()):
            if now - stored_at >= cls.CACHE_TTL_SECONDS:
                cls._cache.pop(key, None)
        while (len(cls._cache) > cls.CACHE_MAX_BATCHES
               or sum(sum(len(v) for v in batch)
                      for _, batch in cls._cache.values()) > cls.CACHE_MAX_VALUES):
            cls._cache.popitem(last=False)

    def _get_cached(self, key):
        with self._cache_lock:
            self._prune_cache(monotonic())
            value = self._cache.get(key)
            if value is None:
                return None
            self._cache.move_to_end(key)
            # Return a new list; callers cannot modify retained vectors.
            return [list(vector) for vector in value[1]]

    def _put_cached(self, key, vectors):
        immutable = tuple(tuple(vector) for vector in vectors)
        if sum(len(v) for v in immutable) > self.CACHE_MAX_VALUES:
            return
        with self._cache_lock:
            self._cache[key] = (monotonic(), immutable)
            self._cache.move_to_end(key)
            self._prune_cache(monotonic())

    def embed_documents(
        self,
        documents: list[str]
    ) -> list[list[float]]:

        return self._generate_embeddings(
            documents,
            prefix="search_document: "
        )

    def embed_queries(
        self,
        queries: list[str]
    ) -> list[list[float]]:

        return self._generate_embeddings(
            queries,
            prefix="search_query: "
        )

    def embed_query(
        self,
        query: str
    ) -> list[float]:

        return self.embed_queries([query])[0]

    def _generate_embeddings(
        self,
        texts: list[str],
        prefix: str
    ) -> list[list[float]]:

        if not isinstance(texts, list) or not texts:

            raise ValueError(
                "At least one text is required."
            )

        if any(
            not isinstance(text, str) or not text.strip()
            for text in texts
        ):

            raise ValueError(
                "Embedding inputs must be non-empty strings."
            )

        payload = {
            "model": self.model,
            "input": [
                prefix + text.strip()
                for text in texts
            ],
            "truncate": False,
            "keep_alive": "0s"
        }

        cache_key = self._cache_key(payload, prefix)
        role = "document" if prefix == "search_document: " else "query"
        if cache_key is not None:
            cached = self._get_cached(cache_key)
            if cached is not None:
                self.cache_stats[role + "_hits"] += 1
                return cached
        self.cache_stats[role + "_misses"] += 1

        request = Request(
            url=f"{self.base_url}/api/embed",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json"
            },
            method="POST"
        )

        started = perf_counter()
        try:

            with self._opener.open(
                request,
                timeout=self.timeout
            ) as response:

                result = json.loads(
                    response.read().decode("utf-8")
                )

        except HTTPError as error:

            raise OllamaError(
                f"Embedding request failed with HTTP {error.code}."
            ) from error

        except (URLError, TimeoutError, OSError) as error:

            raise OllamaError(
                "Unable to connect to the Ollama embedding service."
            ) from error

        except (json.JSONDecodeError, UnicodeDecodeError) as error:

            raise OllamaError(
                "Invalid embedding response."
            ) from error

        log_ai_timing("embed_" + role, started, result)

        if not isinstance(result, dict):

            raise OllamaError(
                "Unexpected embedding response format."
            )

        vectors = result.get("embeddings")

        if (
            not isinstance(vectors, list)
            or len(vectors) != len(texts)
        ):

            raise OllamaError(
                "Unexpected number of embeddings."
            )

        validated_vectors = []

        for vector in vectors:

            if (
                not isinstance(vector, list)
                or len(vector) != self.expected_dimensions
            ):

                raise OllamaError(
                    "Unexpected embedding dimensions."
                )

            if any(
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
                for value in vector
            ):

                raise OllamaError(
                    "Embedding contains invalid numerical values."
                )

            if not any(vector):

                raise OllamaError(
                    "Embedding contains a zero vector."
                )

            validated_vectors.append(
                [float(value) for value in vector]
            )

        if cache_key is not None:
            self._put_cached(cache_key, validated_vectors)

        return validated_vectors
