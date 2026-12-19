"""Persistent SQLite memory & baseline store with privacy guardrails.

Stores de-identified elder profile, routine baseline, episodic/feedback memories,
and per-module consent settings. Automatically scrubs sensitive financial/auth fields
(bank card numbers, verification codes, passwords) before persisting.
"""
from __future__ import annotations

import re
import sqlite3
import unicodedata
from contextlib import closing, contextmanager
from datetime import datetime
from pathlib import Path
from typing import Iterator, Optional
from uuid import uuid4

from baijiaan.schemas.models import ConsentConfig, ElderProfile, MemoryItem

_SENSITIVE_PATTERNS = [
    (re.compile(r"(?<!\d)(?:\d[ -]?){15,18}\d(?!\d)"), "[已脱敏银行卡号]"),
    (re.compile(r"(验证码|校验码|密码|动态码|口令|OTP)(?:是|为)?[:：\s]*[0-9A-Za-z_.@#%+-]{4,}", re.I), r"\1[已脱敏禁止存储]"),
]


def scrub_forbidden_fields(text: str) -> str:
    """Enforce forbidden_variables privacy rule before writing any memory."""
    cleaned = unicodedata.normalize("NFKC", text).replace("\u200b","")
    cleaned = re.sub(r"(?<!\d)1[3-9]\d[ -]?\d{4}[ -]?\d{4}(?!\d)", "[已脱敏手机号]", cleaned)
    cleaned = re.sub(r"(?<!\d)\d{17}[xX](?!\w)", "[已脱敏证件号]", cleaned)
    cleaned = re.sub(r"(?:验证码|校验码|动态码|OTP)(?:是|为)?[:\s]*(?:\d[ -]?){4,8}", "[已脱敏校验信息]", cleaned, flags=re.I)
    for pattern, repl in _SENSITIVE_PATTERNS:
        cleaned = pattern.sub(repl, cleaned)
    return cleaned


class BaiJiaAnMemoryStore:
    """Local SQLite store for user-isolated long-term memory and consent."""

    def __init__(self, db_path: Path | None) -> None:
        self.db_path = db_path
        self._volatile = None
        if db_path is None:
            # The demo API uses one event loop and synchronous transactions, no await inside.
            self._volatile = sqlite3.connect(":memory:", check_same_thread=False)
            self._volatile.row_factory = sqlite3.Row
        else:
            db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()
        self._seed_default_elder("elder_001")

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        if self._volatile is not None:
            with self._volatile as conn:
                yield conn
            return
        with closing(sqlite3.connect(self.db_path)) as conn:
            conn.row_factory = sqlite3.Row
            with conn:
                yield conn

    def close(self):
        if self._volatile is not None:
            self._volatile.close()

    def expire_demo(self, uid):
        if self._volatile is None:
            raise RuntimeError("Only volatile demo data can expire")
        with self._connect() as conn:
            for table in ("case_history","guard_state","guard_check_day","morning_activity","memories","consents","elder_profiles"):
                conn.execute(f"DELETE FROM {table} WHERE user_id=?", (uid,))

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS case_history (
                    user_id TEXT, alert_id TEXT, category TEXT, status TEXT, resolved INTEGER,
                    outcome TEXT, handling TEXT, visit TEXT, updated INTEGER,
                    PRIMARY KEY(user_id,alert_id)
                );
                CREATE TABLE IF NOT EXISTS guard_state (
                    user_id TEXT PRIMARY KEY, alert TEXT NOT NULL, deadline REAL
                );
                CREATE TABLE IF NOT EXISTS guard_check_day (
                    user_id TEXT PRIMARY KEY, day TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS morning_activity (
                    user_id TEXT, day TEXT, first_min INTEGER, last_ts REAL,
                    PRIMARY KEY(user_id, day)
                );
                CREATE TABLE IF NOT EXISTS elder_profiles (
                    user_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    age INTEGER NOT NULL,
                    dialect TEXT NOT NULL,
                    living_mode TEXT NOT NULL,
                    baseline_kettle_time TEXT NOT NULL,
                    baseline_summary TEXT NOT NULL,
                    child_name TEXT NOT NULL,
                    neighbor_name TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS memories (
                    mem_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    category TEXT NOT NULL,
                    content TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS consents (
                    user_id TEXT PRIMARY KEY,
                    basic_guard INTEGER NOT NULL,
                    money_guard INTEGER NOT NULL,
                    ai_greeting INTEGER NOT NULL,
                    child_share_summary_only INTEGER NOT NULL
                );
                """
            )

    def _seed_default_elder(self, user_id: str) -> None:
        with self._connect() as conn:
            row = conn.execute("SELECT user_id FROM elder_profiles WHERE user_id = ?", (user_id,)).fetchone()
            if row is not None:
                return
            profile = ElderProfile(user_id=user_id)
            conn.execute(
                """
                INSERT INTO elder_profiles
                (user_id, name, age, dialect, living_mode, baseline_kettle_time, baseline_summary, child_name, neighbor_name)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    profile.user_id,
                    profile.name,
                    profile.age,
                    profile.dialect,
                    profile.living_mode,
                    profile.baseline_kettle_time,
                    profile.baseline_summary,
                    profile.child_name,
                    profile.neighbor_name,
                ),
            )
            conn.execute(
                """
                INSERT OR IGNORE INTO consents
                (user_id, basic_guard, money_guard, ai_greeting, child_share_summary_only)
                VALUES (?, 1, 1, 1, 1)
                """,
                (user_id,),
            )
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            seed_memories = [
                ("profile", "称呼偏好：喜欢被叫“王奶奶”，不喜欢被叫“老人家”；习惯听河南话，语速稍慢、音量清晰。"),
                ("baseline", "作息基线：平时 06:50 左右在厨房烧水，07:30 前后开大门，21:40 左右关闭客厅电视休息。"),
                ("baseline", "消费基线：平时买菜日用单笔约 20–150 元，极少在陌生渠道大额转账。"),
                ("health", "健康备注：有轻微高血压，早上饭后服降压药；偏好体面温和的提醒方式。"),
            ]
            for cat, content in seed_memories:
                conn.execute(
                    "INSERT INTO memories (mem_id, user_id, category, content, updated_at) VALUES (?, ?, ?, ?, ?)",
                    (f"mem_{uuid4().hex[:8]}", user_id, cat, content, now),
                )

    def get_profile(self, user_id: str = "elder_001") -> ElderProfile:
        self._seed_default_elder(user_id)
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM elder_profiles WHERE user_id = ?", (user_id,)).fetchone()
        return ElderProfile(**dict(row))

    def list_memories(self, user_id: str = "elder_001") -> list[MemoryItem]:
        self._seed_default_elder(user_id)
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT mem_id, user_id, category, content, updated_at FROM memories WHERE user_id = ? ORDER BY updated_at DESC",
                (user_id,),
            ).fetchall()
        return [MemoryItem(**{**dict(r), "content": scrub_forbidden_fields(r["content"])}) for r in rows]

    def add_memory(self, user_id: str, category: str, content: str) -> MemoryItem:
        safe_content = scrub_forbidden_fields(content.strip())
        item = MemoryItem(
            mem_id=f"mem_{uuid4().hex[:8]}",
            user_id=user_id,
            category=category,  # type: ignore[arg-type]
            content=safe_content,
            updated_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        )
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO memories (mem_id, user_id, category, content, updated_at) VALUES (?, ?, ?, ?, ?)",
                (item.mem_id, item.user_id, item.category, item.content, item.updated_at),
            )
        return item

    def delete_memory(self, user_id: str, mem_id: str) -> bool:
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM memories WHERE user_id = ? AND mem_id = ?",
                (user_id, mem_id),
            )
            return cur.rowcount > 0

    def get_consent(self, user_id: str = "elder_001") -> ConsentConfig:
        self._seed_default_elder(user_id)
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM consents WHERE user_id = ?", (user_id,)).fetchone()
        return ConsentConfig(
            user_id=row["user_id"],
            basic_guard=bool(row["basic_guard"]),
            money_guard=bool(row["money_guard"]),
            ai_greeting=bool(row["ai_greeting"]),
            child_share_summary_only=bool(row["child_share_summary_only"]),
        )

    def update_consent(
        self,
        user_id: str,
        basic_guard: Optional[bool] = None,
        money_guard: Optional[bool] = None,
        ai_greeting: Optional[bool] = None,
        child_share_summary_only: Optional[bool] = None,
    ) -> ConsentConfig:
        current = self.get_consent(user_id)
        updated = ConsentConfig(
            user_id=user_id,
            basic_guard=current.basic_guard if basic_guard is None else basic_guard,
            money_guard=current.money_guard if money_guard is None else money_guard,
            ai_greeting=current.ai_greeting if ai_greeting is None else ai_greeting,
            child_share_summary_only=(
                current.child_share_summary_only
                if child_share_summary_only is None
                else child_share_summary_only
            ),
        )
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE consents
                SET basic_guard = ?, money_guard = ?, ai_greeting = ?, child_share_summary_only = ?
                WHERE user_id = ?
                """,
                (
                    int(updated.basic_guard),
                    int(updated.money_guard),
                    int(updated.ai_greeting),
                    int(updated.child_share_summary_only),
                    user_id,
                ),
            )
        return updated

    def memory_context_text(self, user_id: str = "elder_001", limit: int = 8) -> str:
        # Only use profile and routine baselines. Health and free-form family notes stay local.
        items = [m for m in self.list_memories(user_id) if m.category in ("profile", "baseline")][:limit]
        return "\n".join(f"- [{m.category}] {m.content}" for m in items)

    @property
    def is_demo(self):
        return self._volatile is not None

    def case_history(self, uid):
        with self._connect() as conn:
            rows = conn.execute("""SELECT alert_id,category,status,resolved,outcome,handling,visit,updated
                FROM case_history WHERE user_id=? AND updated>=unixepoch()-604800
                ORDER BY updated DESC,rowid DESC""", (uid,))
            return [dict(row) for row in rows]

    def clear_cases(self, uid):
        if self._volatile is None:
            raise RuntimeError("Only demo history may be reset")
        with self._connect() as conn:
            conn.execute("DELETE FROM case_history WHERE user_id=?", (uid,))

    def save_guard(self, user_id, alert):
        with self._connect() as conn:
            if alert is not None and (not alert.simulated or self._volatile is not None):
                # A household has one active alert. Replacing it is not a safety confirmation.
                conn.execute("""UPDATE case_history SET resolved=1, status='SUPERSEDED', outcome='superseded'
                    WHERE user_id=? AND resolved=0 AND alert_id<>?""", (user_id, alert.alert_id))
                conn.execute("""INSERT OR REPLACE INTO case_history VALUES(?,?,?,?,?,?,?,?,unixepoch())""",
                             (user_id, alert.alert_id, alert.category, alert.status, int(alert.resolved),
                              alert.outcome, alert.handling, alert.visit))
                conn.execute("DELETE FROM case_history WHERE updated < unixepoch()-604800")
                conn.execute("""DELETE FROM case_history WHERE user_id=? AND rowid NOT IN
                    (SELECT rowid FROM case_history WHERE user_id=? ORDER BY rowid DESC LIMIT 100)""",
                             (user_id, user_id))
            if alert is None or alert.resolved or alert.simulated:
                conn.execute("DELETE FROM guard_state WHERE user_id=?", (user_id,))
            else:
                conn.execute("INSERT OR REPLACE INTO guard_state VALUES(?,?,?)",
                             (user_id, alert.model_dump_json(), alert.deadline))

    def pending_guards(self):
        from baijiaan.schemas.models import ActiveAlert
        with self._connect() as conn:
            return [ActiveAlert.model_validate_json(row[0]) for row in conn.execute("SELECT alert FROM guard_state")]

    def record_activity(self, uid, at):
        minute = at.hour * 60 + at.minute
        if not 240 <= minute < 720:
            return
        with self._connect() as conn:
            conn.execute("""INSERT INTO morning_activity VALUES(?,?,?,?)
                ON CONFLICT(user_id,day) DO UPDATE SET
                first_min=min(first_min,excluded.first_min),last_ts=max(last_ts,excluded.last_ts)""",
                (uid, at.date().isoformat(), minute, at.timestamp()))
            conn.execute("DELETE FROM morning_activity WHERE user_id=? AND day<date(?, '-14 days')",
                         (uid, at.date().isoformat()))

    def release_daily_check(self, uid):
        with self._connect() as conn:
            conn.execute("DELETE FROM guard_check_day WHERE user_id=?", (uid,))

    def begin_daily_check(self, uid, day):
        with self._connect() as conn:
            return conn.execute("""INSERT INTO guard_check_day VALUES(?,?)
                ON CONFLICT(user_id) DO UPDATE SET day=excluded.day
                WHERE guard_check_day.day < excluded.day""", (uid, day)).rowcount == 1

    def morning_history(self, uid, at):
        day = at.date().isoformat()
        with self._connect() as conn:
            return [dict(row) for row in conn.execute("""SELECT day,first_min,last_ts FROM morning_activity
                WHERE user_id=? AND day BETWEEN date(?, '-14 days') AND ? ORDER BY day DESC""",
                (uid, day, day))]
