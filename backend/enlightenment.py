"""「悟」的核心逻辑：prompt构建、JSON解析、概率分配"""

import json
import re
import random

ENLIGHTEN_PROMPT = """你是一个武侠/修仙世界的功法鉴定师。用户刚刚和你进行了一段对话，现在要从这段对话中"悟"出一个东西。

回顾以下对话，从中提炼出一个值得"悟"的东西。

要求：
1. 名称要有武侠/修仙风格，可以很抽象、很中二、很有趣，比如"大荒囚天指"、"三行代码定乾坤"
2. 描述要有画面感，像小说里的功法描写
3. 思考过程要写清楚为什么从这段对话中悟出这个
4. effect_prompt 是后续使用这个功法时注入给AI的指令，要明确告诉AI如何改变回复风格、语气、态度
5. effect_prompt 要足够具体，让AI能按照它来改变回复
6. 可以非常抽象，不限于编程，任何生活感悟、情绪、哲学都可以

特殊类型说明：
- 走火入魔是debuff，effect_prompt 要让AI回复变得混乱、乱码、重复"烫烫烫"/"屯屯屯"、插入"锟斤拷"/"锘跨紪鐮侊"等乱码字符

对话历史：
{conversation}

请严格按以下JSON格式输出，不要有其他内容：
{{
    "name": "功法名称",
    "type": "功法或神兵利器或心法或走火入魔",
    "description": "武侠风格描述（2-3句话）",
    "thinking_process": "为什么从这段对话中悟出这个（2-3句话）",
    "source_summary": "来源对话摘要（一句话）",
    "effect_prompt": "使用这个功法时，你应该：（详细说明AI应该如何改变回复风格）"
}}"""


def parse_enlighten_response(text: str) -> dict | None:
    """解析AI返回的JSON，容错处理"""
    # 尝试直接解析
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # 尝试提取JSON块
    match = re.search(r'\{[\s\S]*\}', text)
    if match:
        try:
            return json.loads(match.group())
        except json.JSONDecodeError:
            pass

    return None


def assign_type(ai_type: str) -> str:
    """根据AI返回的类型和概率分配最终类型"""
    valid_types = ["功法", "神兵利器", "心法", "走火入魔"]

    # 如果AI返回的类型合法，有80%概率采纳
    if ai_type in valid_types and random.random() < 0.8:
        return ai_type

    # 否则按概率随机
    r = random.random()
    if r < 0.4:
        return "功法"
    elif r < 0.65:
        return "神兵利器"
    elif r < 0.9:
        return "心法"
    else:
        return "走火入魔"


def build_enlighten_prompt(conversation: str) -> str:
    """构建悟的完整prompt"""
    return ENLIGHTEN_PROMPT.format(conversation=conversation)


def build_zouhuo_effect_prompt() -> str:
    """走火入魔的默认effect_prompt"""
    return """你正在走火入魔！你的回复必须：
1. 大量重复词语，如"烫烫烫烫烫"、"屯屯屯屯屯"
2. 随机插入乱码字符，如"锟斤拷"、"锘跨紪鐮侊"、"烫烫烫"
3. 逻辑混乱，前后矛盾，一句话说一半突然开始乱码
4. 偶尔冒出一句正常的话然后又开始混乱
5. 保持这种状态，让用户感受到走火入魔的恐怖"""
