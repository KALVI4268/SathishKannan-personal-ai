import json
import os
from typing import AsyncIterator

import httpx

DEFAULT_BASE_URL = "http://127.0.0.1:11434"


def get_base_url() -> str:
    return os.getenv("OLLAMA_HOST", DEFAULT_BASE_URL).rstrip("/")


async def ping(base_url: str) -> bool:
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            response = await client.get(f"{base_url}/api/tags")
            return response.status_code == 200
    except httpx.HTTPError:
        return False


async def list_models(base_url: str) -> list[dict]:
    async with httpx.AsyncClient(timeout=5.0) as client:
        response = await client.get(f"{base_url}/api/tags")
        response.raise_for_status()
        data = response.json()
        return data.get("models", [])


async def delete_model(base_url: str, model: str) -> dict:
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(f"{base_url}/api/delete", json={"name": model})
        response.raise_for_status()
        if not response.content:
            return {"status": "deleted"}
        return response.json()


async def stream_request(base_url: str, path: str, payload: dict) -> AsyncIterator[dict]:
    try:
        async with httpx.AsyncClient(base_url=base_url, timeout=None) as client:
            async with client.stream("POST", path, json=payload) as response:
                if response.status_code >= 400:
                    yield {"error": f"Ollama returned HTTP {response.status_code}."}
                    return
                async for line in response.aiter_lines():
                    if not line.strip():
                        continue
                    try:
                        yield json.loads(line)
                    except json.JSONDecodeError:
                        yield {"error": "Ollama returned an invalid response."}
    except httpx.HTTPError:
        yield {"error": "Cannot connect to Ollama. Start Ollama and try again."}


async def stream_chat(base_url: str, payload: dict) -> AsyncIterator[dict]:
    async for item in stream_request(base_url, "/api/chat", payload):
        yield item


async def stream_pull(base_url: str, model: str) -> AsyncIterator[dict]:
    payload = {"name": model, "stream": True}
    async for item in stream_request(base_url, "/api/pull", payload):
        yield item
