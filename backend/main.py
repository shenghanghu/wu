"""《悟》后端入口 — FastAPI + SQLite"""

import os
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from models import init_db, BASE_ENLIGHTEN_EXP, TYPE_MULTIPLIER, USE_WISDOM_EXP
from database import (
    create_wisdom, get_wisdom, get_wisdom_by_name, list_wisdoms, delete_wisdom,
    add_wisdom_exp, add_message, get_recent_messages, clear_messages,
    get_profile, update_profile_name, add_profile_exp,
    set_config, get_all_config,
)
from ai_client import get_ai_client
from enlightenment import (
    build_enlighten_prompt, parse_enlighten_response, assign_type, build_zouhuo_effect_prompt,
)

BASE_SYSTEM_PROMPT = "你是一个AI助手。请用自然、友好的方式回复用户。"

WISDOM_EFFECT_TEMPLATE = """
【当前正在使用功法：{name}】（类型：{type}）
{effect_prompt}
请严格按照这个功法的效果来回复。保持这个风格，不要跳出角色。
"""


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield

app = FastAPI(title="悟", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ===== 静态文件 =====

FRONTEND_DIR = os.path.join(os.path.dirname(__file__), "..", "frontend")


@app.get("/")
async def serve_index():
    return FileResponse(os.path.join(FRONTEND_DIR, "index.html"))


# ===== 请求模型 =====

class ChatRequest(BaseModel):
    message: str
    wisdom_name: str | None = None

class NameRequest(BaseModel):
    name: str

class ConfigRequest(BaseModel):
    base_url: str
    api_key: str
    model: str


# ===== 对话接口 =====

@app.post("/api/chat")
async def chat(req: ChatRequest):
    client = await get_ai_client()
    if not client:
        raise HTTPException(400, "请先在设置中配置AI（base_url 和 model）")

    # 构建system prompt
    system_prompt = BASE_SYSTEM_PROMPT
    wisdom = None

    if req.wisdom_name:
        wisdom = await get_wisdom_by_name(req.wisdom_name)
        if wisdom:
            system_prompt += WISDOM_EFFECT_TEMPLATE.format(
                name=wisdom["name"],
                type=wisdom["type"],
                effect_prompt=wisdom["effect_prompt"],
            )

    # 构建消息列表
    messages = [{"role": "system", "content": system_prompt}]
    history = await get_recent_messages(20)
    for h in history:
        messages.append({"role": h["role"], "content": h["content"]})
    messages.append({"role": "user", "content": req.message})

    # 调用AI
    try:
        reply = await client.chat(messages)
    except Exception as e:
        raise HTTPException(502, f"AI调用失败: {str(e)}")

    # 存储消息
    await add_message("user", req.message, req.wisdom_name)
    await add_message("assistant", reply, req.wisdom_name)

    # 功法经验
    exp_gained = 0
    if wisdom:
        result = await add_wisdom_exp(wisdom["id"], USE_WISDOM_EXP)
        if result:
            exp_gained = USE_WISDOM_EXP

    return {
        "reply": reply,
        "wisdom_used": req.wisdom_name,
        "wisdom_exp_gained": exp_gained,
    }


# ===== 悟接口 =====

@app.post("/api/enlighten")
async def enlighten():
    client = await get_ai_client()
    if not client:
        raise HTTPException(400, "请先在设置中配置AI（base_url 和 model）")

    history = await get_recent_messages(20)
    if len(history) < 2:
        raise HTTPException(400, "对话太短，至少需要2条消息才能悟")

    # 构建对话文本
    conv_lines = []
    for h in history:
        role = "用户" if h["role"] == "user" else "AI"
        conv_lines.append(f"{role}: {h['content']}")
    conversation = "\n".join(conv_lines)

    prompt = build_enlighten_prompt(conversation)

    try:
        response = await client.chat(
            [{"role": "system", "content": prompt}],
            temperature=0.95
        )
    except Exception as e:
        raise HTTPException(502, f"AI调用失败: {str(e)}")

    # 解析
    wisdom_data = parse_enlighten_response(response)
    if not wisdom_data or "name" not in wisdom_data:
        raise HTTPException(500, "悟失败了，AI返回的内容无法解析，请重试")

    # 类型分配
    wisdom_type = assign_type(wisdom_data.get("type", ""))

    # 走火入魔特殊处理
    effect_prompt = wisdom_data.get("effect_prompt", "")
    if wisdom_type == "走火入魔" and len(effect_prompt) < 20:
        effect_prompt = build_zouhuo_effect_prompt()

    # 存入数据库
    wisdom = await create_wisdom({
        "name": wisdom_data["name"],
        "type": wisdom_type,
        "description": wisdom_data.get("description", ""),
        "thinking_process": wisdom_data.get("thinking_process", ""),
        "source_summary": wisdom_data.get("source_summary", ""),
        "effect_prompt": effect_prompt,
    })

    # 用户经验
    exp = int(BASE_ENLIGHTEN_EXP * TYPE_MULTIPLIER.get(wisdom_type, 1.0))
    profile = await add_profile_exp(exp)

    return {
        "wisdom": wisdom,
        "profile": profile,
    }


# ===== 功法阁 =====

@app.get("/api/wisdoms")
async def get_wisdoms():
    return await list_wisdoms()


@app.get("/api/wisdoms/{wid}")
async def get_wisdom_detail(wid: str):
    w = await get_wisdom(wid)
    if not w:
        raise HTTPException(404, "功法不存在")
    return w


@app.delete("/api/wisdoms/{wid}")
async def delete_wisdom_api(wid: str):
    ok = await delete_wisdom(wid)
    if not ok:
        raise HTTPException(404, "功法不存在")
    return {"ok": True}


# ===== 修行者 =====

@app.get("/api/profile")
async def get_profile_api():
    return await get_profile()


@app.post("/api/profile/name")
async def set_name(req: NameRequest):
    await update_profile_name(req.name)
    return {"ok": True}


# ===== 配置 =====

@app.post("/api/config")
async def set_config_api(req: ConfigRequest):
    await set_config("base_url", req.base_url)
    await set_config("api_key", req.api_key)
    await set_config("model", req.model)
    return {"ok": True}


@app.get("/api/config")
async def get_config_api():
    return await get_all_config()


# ===== 对话历史 =====

@app.delete("/api/messages")
async def clear_messages_api():
    await clear_messages()
    return {"ok": True}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
