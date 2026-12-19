import json
import math

from urllib.request import (
    Request,
    build_opener,
    ProxyHandler
)
from urllib.error import HTTPError, URLError

from backend.app.services.analysis.ollama_client import OllamaError


class EmbeddingClient:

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

        request = Request(
            url=f"{self.base_url}/api/embed",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json"
            },
            method="POST"
        )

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

        return validated_vectors