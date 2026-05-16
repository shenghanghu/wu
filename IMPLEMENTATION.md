# 《悟》完整实现方案

## 一、产品定义

### 1.1 核心概念
"悟"是一种修行式AI交互模式。用户和AI对话，主动触发"悟"，从对话中产出武侠/修仙风格的功法、神兵利器、心法或走火入魔。用户在后续对话中用 `/功法名 消息` 主动使用功法，AI按功法效果回复。

这不是工具，是一种新的AI交流体验。

### 1.2 产出物类型

| 类型 | 概率 | 效果机制 | 示例 |
|------|------|----------|------|
| 功法 | 40% | 改变AI回复的气质/风格 | 清心咒→AI回复毫无感情；大荒囚天指→霸气一针见血 |
| 神兵利器 | 25% | 改变AI回复的方式/态度 | 定海神针→安心稳重；debug照妖镜→专注排查 |
| 心法 | 25% | 改变AI的思考角度 | 不争之争→平和淡然；无为而治→放手让你自己来 |
| 走火入魔 | 10% | Debuff，AI输出乱码/烫烫烫 | 过度优化咒→烫烫烫；完美主义毒→代码改100遍还是不满意 |

### 1.3 交互方式

```
普通对话：用户直接输入消息 → AI正常回复
使用功法：用户输入 /大荒囚天指 你觉得这个bug怎么修 → AI按大荒囚天指的效果回复
悟：用户点击"悟"按钮 → AI回顾最近对话 → 产出一条功法
一次只能用一个功法
```

### 1.4 经验值系统

- 悟出功法获得经验值（基础值 × 类型系数）
- 经验够了自动升级（等级1-10）
- 升级后功法效果增强（effect_prompt更强烈）
- 代价系统：删除/升级需要消耗其他功法（本次暂不实现，留接口）

### 1.5 走火入魔机制

- 悟时10%概率产出走火入魔
- 用户可以使用走火入魔（`/走火入魔名 消息`）
- 使用后AI回复变为乱码、烫烫烫、逻辑混乱
- 走火入魔可以删除
- 未来可扩展：连续使用多个功法有概率触发走火入魔

---

## 二、技术架构

### 2.1 技术栈

| 层 | 技术 | 说明 |
|----|------|------|
| 后端框架 | Python + FastAPI | 轻量、异步、自带OpenAPI文档 |
| 数据库 | SQLite | 零配置，文件级数据库 |
| 前端 | 单个 index.html | Tailwind CDN + 原生JS，古风UI |
| AI接入 | 统一OpenAI格式HTTP请求 | 兼容DeepSeek/mimo/通义千问/Ollama等 |

### 2.2 项目结构

```
wu/
├── backend/
│   ├── main.py              # FastAPI入口、路由、静态文件服务
│   ├── models.py            # 数据库建表和数据模型定义
│   ├── database.py          # SQLite CRUD操作封装
│   ├── ai_client.py         # 统一AI调用接口（OpenAI格式）
│   ├── enlightenment.py     # "悟"的核心逻辑：prompt构建、JSON解析、概率分配
│   └── requirements.txt     # fastapi, uvicorn, httpx, aiosqlite
├── frontend/
│   └── index.html           # 完整单页应用
├── data/                    # 运行时自动创建
│   └── wu.db                # SQLite数据库
└── IMPLEMENTATION.md        # 本文件
```

### 2.3 依赖

```
# requirements.txt
fastapi==0.115.0
uvicorn==0.30.0
httpx==0.27.0
aiosqlite==0.20.0
pydantic==2.9.0
```

---

## 三、数据库设计

### 3.1 表结构

```sql
-- 功法表
CREATE TABLE IF NOT EXISTS wisdoms (
    id TEXT PRIMARY KEY,                -- UUID
    name TEXT NOT NULL,                 -- 功法名称，如"大荒囚天指"
    type TEXT NOT NULL,                 -- 功法/神兵利器/心法/走火入魔
    description TEXT NOT NULL,          -- 武侠风格描述
    thinking_process TEXT,              -- 悟出时的思考过程
    source_summary TEXT,                -- 来源对话摘要
    level INTEGER DEFAULT 1,            -- 等级 1-10
    experience INTEGER DEFAULT 0,       -- 当前经验值
    exp_to_next INTEGER DEFAULT 100,    -- 升级所需经验
    effect_prompt TEXT NOT NULL,        -- 使用时注入的system prompt片段
    created_at TEXT DEFAULT (datetime('now'))
);

-- 对话历史表
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    role TEXT NOT NULL,                 -- user / assistant / system
    content TEXT NOT NULL,
    wisdom_used TEXT,                   -- 使用的功法名（null表示普通对话）
    created_at TEXT DEFAULT (datetime('now'))
);

-- 用户修行信息（单用户，只有一行）
CREATE TABLE IF NOT EXISTS profile (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    name TEXT DEFAULT '无名修士',
    level INTEGER DEFAULT 1,
    total_experience INTEGER DEFAULT 0,
    realm TEXT DEFAULT '练气初期'        -- 境界名
);

-- AI配置（键值对）
CREATE TABLE IF NOT EXISTS config (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
```

### 3.2 经验值与境界对照表

```python
REALMS = [
    (0, "练气初期"),
    (100, "练气中期"),
    (300, "练气后期"),
    (600, "筑基初期"),
    (1000, "筑基中期"),
    (1500, "筑基后期"),
    (2200, "金丹初期"),
    (3000, "金丹中期"),
    (4000, "金丹后期"),
    (5500, "元婴"),
    (8000, "化神"),
    (12000, "合体"),
    (20000, "大乘"),
    (50000, "渡劫"),
    (100000, "大罗金仙"),
]
```

---

## 四、API设计

### 4.1 接口列表

```
POST   /api/chat                  # 对话
POST   /api/enlighten             # 触发"悟"
GET    /api/wisdoms               # 获取所有功法
GET    /api/wisdoms/{id}          # 获取单个功法详情
DELETE /api/wisdoms/{id}          # 删除功法
GET    /api/profile               # 获取修行者信息
POST   /api/profile/name          # 设置修行者名号
POST   /api/config                # 配置AI
GET    /api/config                # 获取配置（脱敏）
DELETE /api/messages              # 清空对话历史
```

### 4.2 接口详细定义

#### POST /api/chat

请求：
```json
{
    "message": "你觉得这个bug怎么修",
    "wisdom_name": null  // 或 "大荒囚天指"
}
```

处理流程：
1. 如果 wisdom_name 不为空，从数据库查找该功法的 effect_prompt
2. 构建 messages 数组：
   - system: 基础人设 + effect_prompt（如果有功法）
   - 最近N条对话历史
   - 当前用户消息
3. 调用AI API
4. 存储用户消息和AI回复到数据库
5. 如果使用了功法，增加该功法的经验值

响应：
```json
{
    "reply": "AI的回复内容",
    "wisdom_used": "大荒囚天指",  // null if no wisdom
    "wisdom_exp_gained": 10       // 0 if no wisdom
}
```

#### POST /api/enlighten

请求：无参数（自动取最近N条对话）

处理流程：
1. 从数据库取最近20条对话
2. 构建"悟"的prompt，要求AI输出JSON
3. 调用AI API
4. 解析JSON响应
5. 根据概率分配类型（功法40%/神兵利器25%/心法25%/走火入魔10%）
6. 存入 wisdoms 表
7. 增加用户经验值
8. 检查是否升级

响应：
```json
{
    "wisdom": {
        "id": "uuid",
        "name": "大荒囚天指",
        "type": "功法",
        "description": "一指破万法，天地为之色变...",
        "thinking_process": "你在对话中展现了...",
        "source_summary": "讨论bug修复时悟出",
        "effect_prompt": "你正在使用大荒囚天指...",
        "level": 1,
        "experience": 0
    },
    "profile": {
        "name": "无名修士",
        "level": 2,
        "total_experience": 120,
        "realm": "练气中期",
        "level_up": true
    }
}
```

---

## 五、核心逻辑实现

### 5.1 ai_client.py — 统一AI调用

```python
import httpx

class AIClient:
    def __init__(self, base_url: str, api_key: str, model: str):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model

    async def chat(self, messages: list[dict], temperature: float = 0.8) -> str:
        """统一OpenAI格式调用"""
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(
                f"{self.base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json"
                },
                json={
                    "model": self.model,
                    "messages": messages,
                    "temperature": temperature
                }
            )
            resp.raise_for_status()
            return resp.json()["choices"][0]["message"]["content"]
```

### 5.2 enlightenment.py — "悟"的prompt

```python
ENLIGHTEN_PROMPT = """你是一个武侠/修仙世界的功法鉴定师。用户刚刚和你进行了一段对话，现在要从这段对话中"悟"出一个东西。

回顾以下对话，从中提炼出一个值得"悟"的东西。

要求：
1. 类型随机，但按以下概率倾向分配：功法40%、神兵利器25%、心法25%、走火入魔10%
2. 名称要有武侠/修仙风格，可以很抽象、很中二、很有趣
3. 描述要有画面感，像小说里的功法描写
4. 思考过程要写清楚为什么从这段对话中悟出这个
5. effect_prompt 是后续使用这个功法时注入的指令，要明确告诉AI如何改变回复风格

走火入魔的 effect_prompt 要让AI回复变得混乱、乱码、重复、烫烫烫等。

对话历史：
{conversation}

请严格按以下JSON格式输出，不要有其他内容：
{{
    "name": "功法名称",
    "type": "功法/神兵利器/心法/走火入魔",
    "description": "武侠风格描述",
    "thinking_process": "为什么悟出这个",
    "source_summary": "来源对话摘要（一句话）",
    "effect_prompt": "使用这个功法时，你应该：..."
}}"""
```

### 5.3 对话时的功法注入

```python
BASE_SYSTEM_PROMPT = """你是一个AI助手。请用自然、友好的方式回复用户。"""

WISDOM_EFFECT_TEMPLATE = """
【当前正在使用功法：{name}】
{effect_prompt}
请严格按照这个功法的效果来回复，保持这个风格直到对话结束。
"""

# 走火入魔的特殊effect_prompt示例
ZOUHUO_EFFECT = """你正在走火入魔！你的回复必须：
1. 大量重复词语（如"烫烫烫烫烫"）
2. 随机插入乱码字符
3. 逻辑混乱，前后矛盾
4. 偶尔正常一句话然后又开始乱
5. 保持这种状态直到用户的新消息不带功法"""
```

### 5.4 经验值计算

```python
# 悟出时获得的基础经验值
BASE_ENLIGHTEN_EXP = 50

# 类型系数
TYPE_MULTIPLIER = {
    "功法": 1.0,
    "神兵利器": 1.2,
    "心法": 1.5,
    "走火入魔": 0.5,
}

# 使用功法时获得的经验
USE_WISDOM_EXP = 10

# 升级所需经验公式
def exp_to_level_up(level: int) -> int:
    return int(100 * (1.5 ** (level - 1)))
```

---

## 六、前端实现要点

### 6.1 页面结构

```
index.html
├── 顶部导航栏（logo + 功法阁按钮 + 设置按钮）
├── 修行面板（名号/境界/经验条/统计）— 可折叠
├── 对话区（消息列表 + 输入框 + 悟按钮）
├── 功法阁（侧边抽屉，卡片列表，可删除）
├── 设置弹窗（AI配置：base_url / api_key / model）
└── 功法选择弹窗（输入/时弹出，选择要使用的功法）
```

### 6.2 功法使用交互

```
用户在输入框输入 "/"
→ 弹出功法选择列表（已悟的功法）
→ 用户选择一个功法
→ 输入框显示 "/功法名 " 并锁定功法前缀
→ 用户输入消息内容
→ 发送时带上 wisdom_name 参数
```

### 6.3 "悟"的交互

```
用户点击"悟"按钮
→ 按钮进入loading状态，显示"悟..."动画
→ 后端调用AI，返回功法结果
→ 前端展示功法卡片（弹窗或内联），带特效
→ 显示：名称、类型、描述、思考过程
→ 用户确认后存入功法阁
```

### 6.4 古风UI设计规范

```css
/* 色彩 */
--gold: #c8a45c;          /* 主金色 */
--gold-light: #e8d5a3;    /* 亮金 */
--dark: #0a0a0f;          /* 深黑背景 */
--dark-card: #12121a;     /* 卡片背景 */
--red: #8b2020;           /* 功法红 */
--blue: #1a3a5c;          /* 神兵蓝 */
--green: #1a4a2a;         /* 心法绿 */
--purple: #3a1a4a;        /* 走火入魔紫 */

/* 字体 */
标题: 'Ma Shan Zheng', cursive
正文: 'Noto Serif SC', serif

/* 动画 */
- 功法涌现：scale(0.5) → scale(1.1) → scale(1)，带blur过渡
- 走火入魔：glitch抖动动画
- 经验条：渐变填充动画
- 悟按钮：脉冲发光
```

---

## 七、完整实现步骤

### Step 1: 后端骨架
文件：`backend/main.py`, `backend/requirements.txt`
- FastAPI app 初始化
- CORS 配置
- SQLite 初始化（建表）
- 静态文件服务（serve frontend/index.html）
- 健康检查接口 GET /api/health

### Step 2: AI调用层
文件：`backend/ai_client.py`
- AIClient 类
- 从config表读取配置
- 统一OpenAI格式HTTP调用
- 错误处理

### Step 3: 数据库操作
文件：`backend/database.py`, `backend/models.py`
- Wisdom CRUD
- Message CRUD
- Profile CRUD
- Config CRUD
- 经验值和升级逻辑

### Step 4: 对话接口
文件：`backend/main.py`
- POST /api/chat
- 解析 wisdom_name 参数
- 构建 system prompt（基础 + 功法effect）
- 调用AI
- 存储消息
- 增加功法经验

### Step 5: "悟"接口
文件：`backend/enlightenment.py`, `backend/main.py`
- POST /api/enlighten
- 取最近20条对话
- 构建悟的prompt
- 调用AI
- 解析JSON响应
- 概率调整类型
- 存入数据库
- 更新用户经验/等级

### Step 6: 功法阁和配置接口
文件：`backend/main.py`
- GET /api/wisdoms
- DELETE /api/wisdoms/{id}
- GET /api/profile
- POST /api/profile/name
- POST /api/config
- GET /api/config
- DELETE /api/messages

### Step 7: 前端完整实现
文件：`frontend/index.html`
- 古风UI完整布局
- 对话区（消息列表+输入框）
- 功法选择（/触发）
- 悟按钮和动画
- 功法阁侧边栏
- 修行面板
- 设置弹窗
- 所有API调用对接

---

## 八、关键注意事项

### 8.1 AI接入兼容性
- 所有请求统一用 `/chat/completions` 端点
- headers 统一用 `Authorization: Bearer {api_key}`
- Ollama本地模型：base_url = `http://localhost:11434/v1`，api_key 可以填任意值
- 如果某个AI服务不兼容OpenAI格式，后续可以加adapter

### 8.2 "悟"的prompt调优
- 温度设高一些（0.9-1.0），让产出更有趣更抽象
- 如果AI返回的JSON格式不对，做容错解析（提取JSON部分）
- 走火入魔的 effect_prompt 要足够"混乱"，让AI真的会乱码

### 8.3 功法效果的持久性
- 功法只在当次消息中生效（不是全局生效）
- 用户下一条消息如果不带 `/功法名`，就恢复正常
- 这样用户可以自由控制什么时候"出招"

### 8.4 数据库路径
- SQLite 文件放在 `data/wu.db`
- 首次运行自动创建
- 不需要迁移工具，直接 CREATE TABLE IF NOT EXISTS

### 8.5 前后端通信
- 前端用 fetch API 调用后端
- 后端 CORS 允许所有来源（开发阶段）
- 错误统一返回 `{error: "message"}`

---

## 九、未来扩展（暂不实现）

1. **代价系统**：删除功法需要消耗其他功法或修为点
2. **功法升级**：消耗同类型功法来升级
3. **走火入魔触发**：连续使用多个功法有概率自动触发走火入魔
4. **多人论道**：用户之间交换功法（需要服务器）
5. **功法融合**：两个功法合成一个更强的功法
6. **修行日志**：记录每次悟的时间线
7. **功法图谱**：可视化功法之间的关系
8. **语音对话**：语音输入输出
