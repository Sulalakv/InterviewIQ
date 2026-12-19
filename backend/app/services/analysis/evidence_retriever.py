import math

from backend.app.services.analysis.embedding_client import EmbeddingClient


def cosine_similarity(
    vector_a: list[float],
    vector_b: list[float]
) -> float:

    if not vector_a or len(vector_a) != len(vector_b):

        raise ValueError(
            "Vector dimensions do not match."
        )

    dot_product = math.fsum(
        a * b
        for a, b in zip(vector_a, vector_b)
    )

    norm_a = math.sqrt(
        math.fsum(a * a for a in vector_a)
    )

    norm_b = math.sqrt(
        math.fsum(b * b for b in vector_b)
    )

    if norm_a == 0 or norm_b == 0:

        raise ValueError(
            "Cannot compare zero vectors."
        )

    score = dot_product / (norm_a * norm_b)

    return max(-1.0, min(1.0, score))


class EvidenceRetriever:

    def __init__(
        self,
        embedding_client=None
    ):

        self.embedding_client = (
            embedding_client
            if embedding_client is not None
            else EmbeddingClient()
        )

    def retrieve(
        self,
        evidence: list[dict],
        queries: list[str],
        top_k: int = 3
    ) -> list[dict]:

        if (
            isinstance(top_k, bool)
            or not isinstance(top_k, int)
            or top_k < 1
        ):

            raise ValueError(
                "top_k must be a positive integer."
            )

        if not isinstance(queries, list) or not queries:

            raise ValueError(
                "At least one retrieval query is required."
            )

        if any(
            not isinstance(query, str)
            or not query.strip()
            for query in queries
        ):

            raise ValueError(
                "Queries must be non-empty strings."
            )

        if not isinstance(evidence, list):

            raise ValueError(
                "Evidence must be a list."
            )

        if not evidence:

            return [
                {
                    "query": query,
                    "matches": []
                }
                for query in queries
            ]

        seen_ids = set()
        documents = []

        for item in evidence:

            if not isinstance(item, dict):

                raise ValueError(
                    "Invalid evidence entry."
                )

            for field in ("id", "section", "text"):

                value = item.get(field)

                if (
                    not isinstance(value, str)
                    or not value.strip()
                ):

                    raise ValueError(
                        f"Invalid evidence field: {field}"
                    )

            if item["id"] in seen_ids:

                raise ValueError(
                    "Duplicate evidence ID."
                )

            seen_ids.add(item["id"])

            # Include section information in the
            # embedding without changing the source text.
            documents.append(
                f"{item['section']}: {item['text']}"
            )

        # Generate resume embeddings once per retrieval.
        document_vectors = (
            self.embedding_client.embed_documents(
                documents
            )
        )

        # Embed all requirements in a single batch.
        query_vectors = (
            self.embedding_client.embed_queries(
                queries
            )
        )

        if (
            len(document_vectors) != len(evidence)
            or len(query_vectors) != len(queries)
        ):

            raise ValueError(
                "Embedding count does not match inputs."
            )

        retrieval_results = []

        for query, query_vector in zip(
            queries,
            query_vectors
        ):

            ranked_evidence = []

            for item, document_vector in zip(
                evidence,
                document_vectors
            ):

                similarity = cosine_similarity(
                    query_vector,
                    document_vector
                )

                ranked_evidence.append({
                    "id": item["id"],
                    "section": item["section"],
                    "text": item["text"],
                    "similarity": similarity
                })

            ranked_evidence.sort(
                key=lambda item: item["similarity"],
                reverse=True
            )

            retrieval_results.append({
                "query": query,
                "matches": ranked_evidence[:top_k]
            })

        return retrieval_results