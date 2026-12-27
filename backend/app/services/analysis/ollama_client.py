import json
import logging
from time import perf_counter

from urllib.request import Request, build_opener, ProxyHandler
from urllib.error import HTTPError, URLError


def log_ai_timing(endpoint, started, result):
    """Log numeric timings only; never include prompts or resume contents."""
    timings = {"wall_seconds": round(perf_counter() - started, 3)}
    if isinstance(result, dict):
        for key in ("total_duration", "load_duration", "prompt_eval_duration",
                    "eval_duration"):
            value = result.get(key)
            if type(value) is int and 0 <= value <= 10**16:
                timings[key + "_seconds"] = round(value / 1_000_000_000, 3)
        for key in ("prompt_eval_count", "eval_count"):
            value = result.get(key)
            if type(value) is int and 0 <= value <= 10**9:
                timings[key] = value
    logging.getLogger("uvicorn.error").info(
        "InterviewIQ Ollama timing endpoint=%s %s",
        endpoint, json.dumps(timings, sort_keys=True)
    )
    return timings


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

        started = perf_counter()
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

        log_ai_timing("chat", started, result)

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
