"""统一AI调用接口（OpenAI格式）"""

import httpx
from database import get_config


class AIClient:
    """统一OpenAI格式的AI调用客户端"""

    def __init__(self, base_url: str, api_key: str, model: str):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model

    async def chat(self, messages: list[dict], temperature: float = 0.8) -> str:
        """调用AI，返回回复文本"""
        async with httpx.AsyncClient(timeout=120) as client:
            resp = await client.post(
                f"{self.base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.model,
                    "messages": messages,
                    "temperature": temperature,
                },
            )
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"]


async def get_ai_client() -> AIClient | None:
    """从数据库读取配置，返回AI客户端。未配置则返回None。"""
    base_url = await get_config("base_url")
    api_key = await get_config("api_key")
    model = await get_config("model")
    if not base_url or not model:
        return None
    return AIClient(base_url, api_key or "", model)
