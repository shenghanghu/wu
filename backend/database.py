"""SQLite CRUD 操作封装"""

import uuid
import aiosqlite
from models import DB_PATH, exp_to_level_up, get_realm, BASE_ENLIGHTEN_EXP, TYPE_MULTIPLIER, USE_WISDOM_EXP


# ===== Wisdom =====

async def create_wisdom(wisdom: dict) -> dict:
    """创建一条功法"""
    wid = str(uuid.uuid4())
    exp_to_next = exp_to_level_up(1)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO wisdoms (id, name, type, description, thinking_process, source_summary, effect_prompt, exp_to_next) VALUES (?,?,?,?,?,?,?,?)",
            (wid, wisdom["name"], wisdom["type"], wisdom["description"],
             wisdom.get("thinking_process", ""), wisdom.get("source_summary", ""),
             wisdom["effect_prompt"], exp_to_next)
        )
        await db.commit()
    return await get_wisdom(wid)


async def get_wisdom(wid: str) -> dict | None:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM wisdoms WHERE id=?", (wid,)) as cur:
            row = await cur.fetchone()
            return dict(row) if row else None


async def get_wisdom_by_name(name: str) -> dict | None:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM wisdoms WHERE name=?", (name,)) as cur:
            row = await cur.fetchone()
            return dict(row) if row else None


async def list_wisdoms() -> list[dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM wisdoms ORDER BY created_at DESC") as cur:
            rows = await cur.fetchall()
            return [dict(r) for r in rows]


async def delete_wisdom(wid: str) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("DELETE FROM wisdoms WHERE id=?", (wid,))
        await db.commit()
        return cur.rowcount > 0


async def add_wisdom_exp(wid: str, exp: int) -> dict | None:
    """给功法加经验，自动升级"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM wisdoms WHERE id=?", (wid,)) as cur:
            row = await cur.fetchone()
            if not row:
                return None
            w = dict(row)
            new_exp = w["experience"] + exp
            new_level = w["level"]
            exp_needed = w["exp_to_next"]
            leveled = False
            while new_exp >= exp_needed and new_level < 10:
                new_exp -= exp_needed
                new_level += 1
                exp_needed = exp_to_level_up(new_level)
                leveled = True
            await db.execute(
                "UPDATE wisdoms SET experience=?, level=?, exp_to_next=? WHERE id=?",
                (new_exp, new_level, exp_needed, wid)
            )
            await db.commit()
            return {"id": wid, "level": new_level, "experience": new_exp, "leveled": leveled}


# ===== Messages =====

async def add_message(role: str, content: str, wisdom_used: str = None):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO messages (role, content, wisdom_used) VALUES (?,?,?)",
            (role, content, wisdom_used)
        )
        await db.commit()


async def get_recent_messages(limit: int = 20) -> list[dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM (SELECT * FROM messages ORDER BY id DESC LIMIT ?) ORDER BY id ASC",
            (limit,)
        ) as cur:
            rows = await cur.fetchall()
            return [dict(r) for r in rows]


async def clear_messages():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM messages")
        await db.commit()


# ===== Profile =====

async def get_profile() -> dict:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM profile WHERE id=1") as cur:
            row = await cur.fetchone()
            return dict(row)


async def update_profile_name(name: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE profile SET name=? WHERE id=1", (name,))
        await db.commit()


async def add_profile_exp(exp: int) -> dict:
    """给用户加经验，检查升级"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM profile WHERE id=1") as cur:
            row = await cur.fetchone()
            p = dict(row)
        new_exp = p["total_experience"] + exp
        new_level = p["level"]
        leveled = False
        # 简单升级逻辑：每100经验升一级
        while new_exp >= new_level * 100 and new_level < 100:
            new_level += 1
            leveled = True
        realm = get_realm(new_exp)
        await db.execute(
            "UPDATE profile SET total_experience=?, level=?, realm=? WHERE id=1",
            (new_exp, new_level, realm)
        )
        await db.commit()
        return {
            "name": p["name"],
            "level": new_level,
            "total_experience": new_exp,
            "realm": realm,
            "level_up": leveled,
            "exp_gained": exp,
        }


# ===== Config =====

async def set_config(key: str, value: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("INSERT OR REPLACE INTO config (key, value) VALUES (?,?)", (key, value))
        await db.commit()


async def get_config(key: str) -> str | None:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT value FROM config WHERE key=?", (key,)) as cur:
            row = await cur.fetchone()
            return row[0] if row else None


async def get_all_config() -> dict:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT key, value FROM config") as cur:
            rows = await cur.fetchall()
            result = {}
            for r in rows:
                # api_key 脱敏
                if r["key"] == "api_key" and len(r["value"]) > 8:
                    result[r["key"]] = r["value"][:4] + "****" + r["value"][-4:]
                else:
                    result[r["key"]] = r["value"]
            return result
