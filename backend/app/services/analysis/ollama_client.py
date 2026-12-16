import json

from urllib.request import Request, build_opener, ProxyHandler
from urllib.error import HTTPError, URLError


class OllamaError(RuntimeError):
    """Raised when the local LLM request fails."""
    pass


class OllamaClient:

    def __init__(
        self,
        model: str = "qwen3:4b",
        timeout: int = 180,
        num_ctx: int = 2048
    ):

        self.model = model
        self.timeout = timeout
        self.num_ctx = num_ctx

        self.url = "http://127.0.0.1:11434/api/chat"

        # Connect directly to local Ollama without system proxies
        self._opener = build_opener(
            ProxyHandler({})
        )

    def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: dict,
        num_predict: int = 500
    ) -> dict:

        payload = {
            "model": self.model,
            "stream": False,
            "think": False,
            "format": schema,

            "options": {
                "temperature": 0,
                "num_ctx": self.num_ctx,
                "num_predict": num_predict
            },

            "messages": [
                {
                    "role": "system",
                    "content": system_prompt
                },
                {
                    "role": "user",
                    "content": user_prompt
                }
            ]
        }

        request = Request(
            self.url,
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

                raw_response = response.read()

        except HTTPError as error:

            raise OllamaError(
                f"Ollama returned HTTP {error.code}."
            ) from error

        except (URLError, TimeoutError) as error:

            raise OllamaError(
                "Unable to communicate with local Ollama. "
                "Check whether Ollama is running."
            ) from error

        try:

            result = json.loads(raw_response)

        except (json.JSONDecodeError, UnicodeDecodeError) as error:

            raise OllamaError(
                "Ollama returned an invalid API response."
            ) from error

        if not isinstance(result, dict):

            raise OllamaError(
                "Unexpected Ollama response format."
            )

        if not result.get("done"):

            raise OllamaError(
                "The model response did not complete."
            )

        if result.get("done_reason") == "length":

            raise OllamaError(
                "The model response was truncated."
            )

        message = result.get("message")

        if not isinstance(message, dict):

            raise OllamaError(
                "No valid model message was returned."
            )

        content = message.get("content")

        if not isinstance(content, str) or not content.strip():

            raise OllamaError(
                "The model returned an empty response."
            )

        try:

            parsed_content = json.loads(content)

        except json.JSONDecodeError as error:

            raise OllamaError(
                "The model did not return valid JSON."
            ) from error

        if not isinstance(parsed_content, dict):

            raise OllamaError(
                "Expected a JSON object from the model."
            )

        return parsed_content