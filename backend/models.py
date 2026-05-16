"""数据库建表和常量定义"""

import aiosqlite

DB_PATH = "data/wu.db"

# 境界对照表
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

# 功法类型概率
TYPE_PROBABILITIES = {
    "功法": 0.4,
    "神兵利器": 0.25,
    "心法": 0.25,
    "走火入魔": 0.1,
}

# 经验值常量
BASE_ENLIGHTEN_EXP = 50
TYPE_MULTIPLIER = {
    "功法": 1.0,
    "神兵利器": 1.2,
    "心法": 1.5,
    "走火入魔": 0.5,
}
USE_WISDOM_EXP = 10


def get_realm(exp: int) -> str:
    """根据经验值返回境界名"""
    realm = REALMS[0][1]
    for threshold, name in REALMS:
        if exp >= threshold:
            realm = name
        else:
            break
    return realm


def exp_to_level_up(level: int) -> int:
    """升级所需经验"""
    return int(100 * (1.5 ** (level - 1)))


async def init_db():
    """初始化数据库，建表"""
    import os
    os.makedirs("data", exist_ok=True)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript("""
            CREATE TABLE IF NOT EXISTS wisdoms (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                type TEXT NOT NULL,
                description TEXT NOT NULL,
                thinking_process TEXT,
                source_summary TEXT,
                level INTEGER DEFAULT 1,
                experience INTEGER DEFAULT 0,
                exp_to_next INTEGER DEFAULT 100,
                effect_prompt TEXT NOT NULL,
                created_at TEXT DEFAULT (datetime('now','localtime'))
            );

            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                wisdom_used TEXT,
                created_at TEXT DEFAULT (datetime('now','localtime'))
            );

            CREATE TABLE IF NOT EXISTS profile (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                name TEXT DEFAULT '无名修士',
                level INTEGER DEFAULT 1,
                total_experience INTEGER DEFAULT 0,
                realm TEXT DEFAULT '练气初期'
            );

            CREATE TABLE IF NOT EXISTS config (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );

            INSERT OR IGNORE INTO profile (id) VALUES (1);
        """)
