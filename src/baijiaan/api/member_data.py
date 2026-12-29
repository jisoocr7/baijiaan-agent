"""RC9 paired demo rooms. All writes run synchronously on the app loop."""

import json
import sqlite3
import time
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import HTTPException

CONTACTS = {
    "li": ("李阿姨", "同楼层邻居"),
    "zhang": ("张叔叔", "楼下邻居"),
    "wang": ("王小梅", "住在附近的侄女"),
    "chen": ("陈女士", "社区工作人员"),
}
FAMILY = "family"


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def new(prefix):
    return prefix + "_" + uuid4().hex


def ensure(condition, code=409, message="状态已更新，请刷新后重新确认"):
    if not condition:
        raise HTTPException(code, message)


def allowed(a, role):
    state = a["status"]
    if state == "closed":
        return []
    if role == "child":
        return ["cancel_assist", "report_emergency", "handoff"]
    return {
        "requested": ["neighbor_accepted", "neighbor_unavailable"],
        "accepted": ["neighbor_arrived", "neighbor_unavailable"],
        "arrived": ["submit_feedback"],
        "feedback_received": [],
    }[state] + ["report_emergency"]


def view(a, role):
    if not a:
        return None
    return dict(a, allowed_actions=allowed(a, role))


class MemberData:
    """Separate demo database. No home data or bearer credentials."""

    def __init__(self, path):
        self.db = sqlite3.connect(path, check_same_thread=False, timeout=1)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
            PRAGMA foreign_keys=ON;
            CREATE TABLE IF NOT EXISTS rooms(uid TEXT PRIMARY KEY, expires INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS messages(
                uid TEXT REFERENCES rooms ON DELETE CASCADE, cid TEXT, seq INTEGER,
                aid TEXT, body TEXT, PRIMARY KEY(uid,cid,seq));
            CREATE TABLE IF NOT EXISTS assists(
                uid TEXT REFERENCES rooms ON DELETE CASCADE, aid TEXT PRIMARY KEY,
                alert TEXT, cid TEXT, active INTEGER, body TEXT);
            CREATE UNIQUE INDEX IF NOT EXISTS single_active ON assists(uid,alert) WHERE active=1;
            CREATE INDEX IF NOT EXISTS by_contact ON assists(uid,cid);
            CREATE TABLE IF NOT EXISTS cases(
                uid TEXT REFERENCES rooms ON DELETE CASCADE, alert TEXT, body TEXT, PRIMARY KEY(uid,alert));
            CREATE TABLE IF NOT EXISTS clears(
                uid TEXT REFERENCES rooms ON DELETE CASCADE, who TEXT, seq INTEGER, PRIMARY KEY(uid,who));
            CREATE TABLE IF NOT EXISTS retries(
                uid TEXT REFERENCES rooms ON DELETE CASCADE, who TEXT, op TEXT, key TEXT,
                signature TEXT, body TEXT, PRIMARY KEY(uid,who,op,key));
            CREATE TABLE IF NOT EXISTS clips(
                uid TEXT REFERENCES rooms ON DELETE CASCADE, media TEXT PRIMARY KEY,
                who TEXT, upload TEXT, signature TEXT, meta TEXT, seq INTEGER, audio BLOB,
                created INTEGER DEFAULT (unixepoch()), UNIQUE(uid,who,upload));
        """)
        # An interrupted demo cannot certify an outcome after restart.
        with self.db:
            self.cleanup()
            for row in self.db.execute("SELECT uid,body FROM assists WHERE active=1").fetchall():
                self.finish(row["uid"], json.loads(row["body"]), "interrupted", [])
            for row in self.db.execute("SELECT uid,alert,body FROM cases").fetchall():
                case = json.loads(row["body"])
                if not case["resolved"]:
                    case.update(status="INTERRUPTED", outcome="interrupted", resolved=True)
                    self.db.execute(
                        "UPDATE cases SET body=? WHERE uid=? AND alert=?",
                        (json.dumps(case), row["uid"], row["alert"]),
                    )

    def cleanup(self):
        self.db.execute("DELETE FROM rooms WHERE expires<=unixepoch()")
        self.db.execute("DELETE FROM clips WHERE seq IS NULL AND created<unixepoch()-86400")

    def enroll(self, uid):
        with self.db:
            self.cleanup()
            self.db.execute(
                "INSERT INTO rooms VALUES(?,unixepoch()+86400) ON CONFLICT(uid) "
                "DO UPDATE SET expires=unixepoch()+86400",
                (uid,),
            )

    def reset(self, uid):
        with self.db:
            self.db.execute("DELETE FROM rooms WHERE uid=?", (uid,))

    def previous(self, uid, who, op, key, signature):
        row = self.db.execute(
            "SELECT signature,body FROM retries WHERE uid=? AND who=? AND op=? AND key=?",
            (uid, who, op, key),
        ).fetchone()
        if row:
            ensure(row[0] == signature, 409, "请求编号已用于其他内容")
            return json.loads(row[1])

    def remember(self, uid, who, op, key, signature, result):
        self.db.execute(
            "INSERT INTO retries VALUES(?,?,?,?,?,?)",
            (uid, who, op, key, signature, json.dumps(result, ensure_ascii=False)),
        )

    def last(self, uid, cid):
        return self.db.execute(
            "SELECT coalesce(max(seq),0) FROM messages WHERE uid=? AND cid=?", (uid, cid)
        ).fetchone()[0]

    def cleared(self, uid, who):
        row = self.db.execute("SELECT seq FROM clears WHERE uid=? AND who=?", (uid, who)).fetchone()
        return row[0] if row else 0

    def messages(self, uid, cid, who, after=None, before=None, aid=None, limit=50):
        ensure(after is None or before is None, 422, "不能同时指定前后游标")
        floor = self.cleared(uid, who) if cid == FAMILY else 0
        order = "DESC" if after is None else "ASC"
        rows = self.db.execute(
            "SELECT body FROM messages WHERE uid=? AND cid=? AND seq>? AND seq<? "
            "AND (? IS NULL OR aid=?) ORDER BY seq " + order + " LIMIT ?",
            (uid, cid, max(after or 0, floor), before or 2**63 - 1, aid, aid, limit + 1),
        ).fetchall()
        items = [json.loads(r[0]) for r in rows[:limit]]
        return dict(
            items=items[::-1] if after is None else items,
            has_more=len(rows) > limit,
            last_seq=self.last(uid, cid),
            cleared_through_seq=floor,
        )

    def append(self, uid, cid, events, sender, role, assist=None, **data):
        n = self.last(uid, cid) + 1
        ensure(n <= 5000 or role == "system", 429, "当前演示会话已满")
        aid = assist["assist_id"] if assist else None
        m = dict(
            conversation_id=cid,
            message_id=new("msg"),
            seq=n,
            assist_id=aid,
            alert_id=assist["alert_id"] if assist else None,
            sender_id=sender,
            sender_role=role,
            created_at=stamp(),
            **data,
        )
        self.db.execute(
            "INSERT INTO messages VALUES(?,?,?,?,?)",
            (uid, cid, n, aid, json.dumps(m, ensure_ascii=False)),
        )
        events.append(
            dict(
                kind="message_created",
                event_id=new("evt"),
                conversation_id=cid,
                seq=n,
                assist_id=aid,
                version=assist["version"] if assist else 0,
                message=m,
            )
        )
        return m

    def get(self, uid, aid):
        row = self.db.execute("SELECT body FROM assists WHERE uid=? AND aid=?", (uid, aid)).fetchone()
        ensure(row, 404, "没有这次协助")
        return json.loads(row[0])

    def active(self, uid, *, cid=None, alert=None):
        row = self.db.execute(
            "SELECT body FROM assists WHERE uid=? AND active=1 AND "
            "(? IS NULL OR cid=?) AND (? IS NULL OR alert=?)",
            (uid, cid, cid, alert, alert),
        ).fetchone()
        return json.loads(row[0]) if row else None

    def progress(self, uid, a, action, text, events):
        cid, aid = a["conversation_id"], a["assist_id"]
        closed = a["status"] == "closed"
        m = self.append(uid, cid, events, "system", "system", a, type="action", action=action, text=text)
        a.update(message_id=m["message_id"], seq=m["seq"])
        self.db.execute(
            "INSERT INTO assists VALUES(?,?,?,?,?,?) ON CONFLICT(aid) DO UPDATE "
            "SET active=excluded.active,body=excluded.body",
            (uid, aid, a["alert_id"], cid, int(not closed), json.dumps(a, ensure_ascii=False)),
        )
        events.append(
            dict(kind="assist_closed" if closed else "assist_updated", event_id=new("evt"), **a)
        )

    def start(self, uid, alert, contact, events):
        ensure(not self.active(uid, alert=alert))
        a = dict(
            assist_id=new("as"),
            contact_id=contact,
            conversation_id=contact,
            alert_id=alert,
            status="requested",
            version=1,
            result=None,
            requested_at=stamp(),
            remind_at=int(time.time()) + 60,
        )
        self.progress(uid, a, "request_neighbor_visit", "暂时联系不上家人，能帮忙到门口看看吗？", events)
        return a

    def finish(self, uid, a, result, events):
        a.update(status="closed", result=result, version=a["version"] + 1, closed_at=stamp())
        text = {
            "declined": "这次暂时去不了。",
            "cancelled": "家属已取消，请不用前往。",
            "reassigned": "本次协助已结束，请不用前往。",
            "family_confirmed": "家属已核实平安，谢谢。",
            "professional": "专业人员已接手。",
            "handled": "家属已核实处理。",
            "emergency": "已升级紧急提醒，请勿冒险入户。",
            "interrupted": "演示中断，未核实。",
            "superseded": "提醒已更新，本次协助停止。",
            "ended": "本次协助已结束。",
        }[result]
        self.progress(uid, a, result, text, events)
        return a

    def capture(self, uid, alert, events):
        # Keep only the family timeline. Never archive private conversation text here.
        case = alert.model_dump(
            include={
                "alert_id",
                "category",
                "status",
                "title",
                "timeline",
                "version",
                "resolved",
                "outcome",
                "created_at",
                "handling",
                "visit",
                "level",
            }
        )
        old = self.active(uid)
        if old and old["alert_id"] != alert.alert_id:
            self.finish(
                uid, old, "emergency" if alert.category in ("sos", "emergency") else "superseded", events
            )
        elif old and alert.resolved:
            self.finish(
                uid,
                old,
                {"safe": "family_confirmed", "professional": "professional", "handled": "handled"}.get(
                    alert.outcome, "ended"
                ),
                events,
            )
        self.db.execute(
            """UPDATE cases SET body=json_set(body,'$.status','SUPERSEDED','$.resolved',json('true'),
            '$.outcome','superseded') WHERE uid=? AND alert<>? AND json_extract(body,'$.resolved')=0""",
            (uid, alert.alert_id),
        )
        self.db.execute(
            "INSERT OR REPLACE INTO cases VALUES(?,?,?)", (uid, alert.alert_id, json.dumps(case))
        )

    def detail(self, uid, alert):
        row = self.db.execute("SELECT body FROM cases WHERE uid=? AND alert=?", (uid, alert)).fetchone()
        ensure(row, 404, "没有这条家庭记录")
        return dict(
            json.loads(row[0]),
            assists=[
                json.loads(r[0])
                for r in self.db.execute(
                    "SELECT body FROM assists WHERE uid=? AND alert=? ORDER BY rowid", (uid, alert)
                )
            ],
        )
