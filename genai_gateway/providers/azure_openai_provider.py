"""Azure OpenAI chat completions over REST, same ModelProvider interface.

Set AZURE_OPENAI_ENDPOINT, AZURE_OPENAI_API_KEY and AZURE_OPENAI_DEPLOYMENT.
Tests run against a local transport; no Azure call is made in CI.
"""

import os

import httpx

from genai_gateway.providers.base import ProviderResponse, approximate_token_count

API_VERSION = "2024-10-21"


class AzureOpenAIProvider:
    name = "azure_openai"

    def __init__(
        self,
        endpoint: str | None = None,
        api_key: str | None = None,
        deployment: str | None = None,
        api_version: str = API_VERSION,
        client: httpx.Client | None = None,
        timeout: float = 30.0,
    ):
        self.endpoint = (endpoint or os.environ.get("AZURE_OPENAI_ENDPOINT", "")).rstrip("/")
        self.api_key = api_key or os.environ.get("AZURE_OPENAI_API_KEY")
        self.deployment = deployment or os.environ.get("AZURE_OPENAI_DEPLOYMENT")
        missing = [n for n, v in (("AZURE_OPENAI_ENDPOINT", self.endpoint), ("AZURE_OPENAI_API_KEY", self.api_key), ("AZURE_OPENAI_DEPLOYMENT", self.deployment)) if not v]
        if missing:
            raise RuntimeError("missing " + ", ".join(missing))
        self.api_version = api_version
        self._client = client or httpx.Client(timeout=timeout)

    def generate(self, prompt: str, context: str | None) -> ProviderResponse:
        content = f"Context:\n{context}\n\nQuestion:\n{prompt}" if context else prompt
        url = f"{self.endpoint}/openai/deployments/{self.deployment}/chat/completions"
        resp = self._client.post(
            url,
            params={"api-version": self.api_version},
            headers={"api-key": self.api_key},
            json={"messages": [{"role": "user", "content": content}], "temperature": 0},
        )
        resp.raise_for_status()
        body = resp.json()
        text = body["choices"][0]["message"]["content"] or ""
        usage = body.get("usage", {})
        return ProviderResponse(
            text=text,
            provider_name=self.name,
            prompt_tokens=usage.get("prompt_tokens", approximate_token_count(content)),
            completion_tokens=usage.get("completion_tokens", approximate_token_count(text)),
        )
