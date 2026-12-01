from __future__ import annotations

from contextlib import contextmanager
import json
import sqlite3
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Iterator

KST = timezone(timedelta(hours=9))


def now_kst() -> datetime:
    return datetime.now(KST)


def today_kst_str() -> str:
    return now_kst().strftime("%Y-%m-%d")


class AgentStorage:
    """SQLite 기반 중복 발송 방지, 일일 발송 한도, 수익·성과 A/B 테스트 저장소."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS published_items (
                    item_id TEXT PRIMARY KEY,
                    topic TEXT NOT NULL,
                    title TEXT NOT NULL,
                    source_url TEXT NOT NULL,
                    web_slug TEXT NOT NULL,
                    offer_id TEXT,
                    headline_variant_id TEXT,
                    quality_score INTEGER DEFAULT 0,
                    published_date TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    payload_json TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS dispatch_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    channel TEXT NOT NULL,
                    topic TEXT NOT NULL,
                    dispatch_date TEXT NOT NULL,
                    dispatched_at TEXT NOT NULL,
                    item_count INTEGER NOT NULL
                );

                CREATE TABLE IF NOT EXISTS arm_metrics (
                    arm_type TEXT NOT NULL,       -- 'offer' | 'headline'
                    arm_id TEXT NOT NULL,
                    topic TEXT NOT NULL,
                    impressions INTEGER DEFAULT 0,
                    clicks INTEGER DEFAULT 0,
                    conversions INTEGER DEFAULT 0,
                    revenue_krw REAL DEFAULT 0.0,
                    paused INTEGER DEFAULT 0,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (arm_type, arm_id, topic)
                );
                """
            )

    def is_published(self, item_id: str) -> bool:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM published_items WHERE item_id = ?", (item_id,)
            ).fetchone()
            return row is not None

    def save_published_item(
        self,
        item_id: str,
        topic: str,
        title: str,
        source_url: str,
        web_slug: str,
        offer_id: str | None,
        headline_variant_id: str,
        quality_score: int,
        payload: dict[str, Any],
    ) -> None:
        now_iso = now_kst().isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO published_items
                (item_id, topic, title, source_url, web_slug, offer_id,
                 headline_variant_id, quality_score, published_date, created_at, payload_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    item_id,
                    topic,
                    title,
                    source_url,
                    web_slug,
                    offer_id,
                    headline_variant_id,
                    quality_score,
                    today_kst_str(),
                    now_iso,
                    json.dumps(payload, ensure_ascii=False),
                ),
            )

    def get_all_published_items(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM published_items
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            results = []
            for r in rows:
                d = dict(r)
                d["payload"] = json.loads(d.pop("payload_json"))
                results.append(d)
            return results

    def count_dispatches_today(self, channel: str, topic: str) -> int:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT COUNT(*) AS cnt FROM dispatch_log
                WHERE channel = ? AND topic = ? AND dispatch_date = ?
                """,
                (channel, topic, today_kst_str()),
            ).fetchone()
            return int(row["cnt"]) if row else 0

    def log_dispatch(self, channel: str, topic: str, item_count: int) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO dispatch_log (channel, topic, dispatch_date, dispatched_at, item_count)
                VALUES (?, ?, ?, ?, ?)
                """,
                (channel, topic, today_kst_str(), now_kst().isoformat(), item_count),
            )

    def ensure_arm(self, arm_type: str, arm_id: str, topic: str) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO arm_metrics
                (arm_type, arm_id, topic, impressions, clicks, conversions, revenue_krw, paused, updated_at)
                VALUES (?, ?, ?, 0, 0, 0, 0.0, 0, ?)
                """,
                (arm_type, arm_id, topic, now_kst().isoformat()),
            )

    def record_impression(self, arm_type: str, arm_id: str, topic: str, count: int = 1) -> None:
        self.ensure_arm(arm_type, arm_id, topic)
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE arm_metrics
                SET impressions = impressions + ?, updated_at = ?
                WHERE arm_type = ? AND arm_id = ? AND topic = ?
                """,
                (count, now_kst().isoformat(), arm_type, arm_id, topic),
            )

    def record_outcome(
        self,
        arm_type: str,
        arm_id: str,
        topic: str,
        clicks: int = 0,
        conversions: int = 0,
        revenue_krw: float = 0.0,
    ) -> None:
        self.ensure_arm(arm_type, arm_id, topic)
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE arm_metrics
                SET clicks = clicks + ?,
                    conversions = conversions + ?,
                    revenue_krw = revenue_krw + ?,
                    updated_at = ?
                WHERE arm_type = ? AND arm_id = ? AND topic = ?
                """,
                (clicks, conversions, revenue_krw, now_kst().isoformat(), arm_type, arm_id, topic),
            )

    def set_arm_paused(self, arm_type: str, arm_id: str, topic: str, paused: bool) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE arm_metrics
                SET paused = ?, updated_at = ?
                WHERE arm_type = ? AND arm_id = ? AND topic = ?
                """,
                (1 if paused else 0, now_kst().isoformat(), arm_type, arm_id, topic),
            )

    def get_arm_metrics(self, arm_type: str, topic: str | None = None) -> list[dict[str, Any]]:
        with self._connect() as conn:
            if topic:
                rows = conn.execute(
                    "SELECT * FROM arm_metrics WHERE arm_type = ? AND topic = ?",
                    (arm_type, topic),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM arm_metrics WHERE arm_type = ?",
                    (arm_type,),
                ).fetchall()
            return [dict(r) for r in rows]
