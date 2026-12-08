from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[3]
DATABASE_ENV = "HR_AGENT_DB_PATH"
DEFAULT_DATABASE_PATH = PROJECT_ROOT / "data" / "hr_agent.db"


class HRDataRepository:
    """Small SQLite repository for demo HR data and workflow records."""

    def __init__(self, database_path: str | Path | None = None) -> None:
        configured_path = database_path or os.getenv(DATABASE_ENV) or DEFAULT_DATABASE_PATH
        self.database_path = Path(configured_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def get_leave_balance(self, user_id: str) -> dict[str, int]:
        row = self._fetch_one(
            "SELECT annual_leave_days, sick_leave_days FROM leave_balances WHERE user_id = ?",
            (user_id,),
        )
        if not row:
            return {"annual_leave_days": 0, "sick_leave_days": 0}
        return {"annual_leave_days": row["annual_leave_days"], "sick_leave_days": row["sick_leave_days"]}

    def create_leave_request(
        self,
        user_id: str,
        leave_type: str,
        leave_days: Any,
        leave_start_date: Any,
        reason: str,
    ) -> dict[str, Any]:
        created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        request_id = self._next_identifier("leave_requests", "request_id", "LR")
        self._execute(
            """
            INSERT INTO leave_requests
                (request_id, user_id, leave_type, leave_days, leave_start_date, reason, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, 'pending_approval', ?)
            """,
            (request_id, user_id, leave_type, leave_days, leave_start_date, reason, created_at),
        )
        return {
            "request_id": request_id,
            "user_id": user_id,
            "leave_type": leave_type,
            "leave_days": leave_days,
            "leave_start_date": leave_start_date,
            "reason": reason,
            "status": "pending_approval",
            "created_at": created_at,
        }

    def get_salary_slip(self, user_id: str, month: str) -> dict[str, Any] | None:
        row = self._fetch_one(
            """
            SELECT employee_name, department, base_salary, performance_bonus,
                   social_security, housing_fund, tax, net_salary
            FROM salary_slips WHERE user_id = ? AND month = ?
            """,
            (user_id, month),
        )
        return dict(row) if row else None

    def manager_has_employee(self, manager_id: str, employee_id: str) -> bool:
        return bool(
            self._fetch_one(
                "SELECT 1 FROM manager_teams WHERE manager_id = ? AND employee_id = ?",
                (manager_id, employee_id),
            )
        )

    def get_interview_availability(self, entity_type: str) -> dict[str, list[tuple[str, str]]]:
        rows = self._fetch_all(
            """
            SELECT entity_name, start_time, end_time
            FROM interview_availability
            WHERE entity_type = ?
            ORDER BY entity_name, start_time
            """,
            (entity_type,),
        )
        availability: dict[str, list[tuple[str, str]]] = {}
        for row in rows:
            availability.setdefault(row["entity_name"], []).append((row["start_time"], row["end_time"]))
        return availability

    def create_interview(
        self,
        *,
        candidate_name: str,
        position: str,
        interview_round: str,
        interview_time: str,
        end_time: str,
        interviewer: str,
        interview_method: str,
        location_or_link: str,
        duration_minutes: int,
    ) -> dict[str, str]:
        created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        interview_id = self._next_identifier("interviews", "interview_id", "IV")
        self._execute(
            """
            INSERT INTO interviews
                (interview_id, candidate_name, position, interview_round, start_time, end_time,
                 interviewer, interview_method, location_or_link, duration_minutes, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'scheduled', ?)
            """,
            (
                interview_id,
                candidate_name,
                position,
                interview_round,
                interview_time,
                end_time,
                interviewer,
                interview_method,
                location_or_link,
                duration_minutes,
                created_at,
            ),
        )
        return {"interview_id": interview_id, "created_at": created_at}

    def generate_report(self, report_type: str) -> dict[str, Any]:
        if report_type == "recruiting":
            metrics = {
                "候选人档案": self._count("candidates"),
                "推荐面试": self._count("candidates", "recommended_for_interview = 1"),
                "已排期": self._count("interviews", "status = 'scheduled'"),
                "已完成": self._count("interviews", "status = 'completed'"),
            }
            title = "招聘漏斗报表"
            summary = f"当前有 {metrics['已排期']} 场已排期面试，建议及时回收面试反馈。"
        elif report_type == "leave":
            metrics = {
                "请假申请": self._count("leave_requests"),
                "已通过": self._count("leave_requests", "status = 'approved'"),
                "待审批": self._count("leave_requests", "status = 'pending_approval'"),
                "驳回": self._count("leave_requests", "status = 'rejected'"),
            }
            title = "假勤统计报表"
            summary = f"当前待审批请假申请 {metrics['待审批']} 条。"
        else:
            metrics = {
                "候选人档案": self._count("candidates"),
                "已排期面试": self._count("interviews", "status = 'scheduled'"),
                "待审批请假": self._count("leave_requests", "status = 'pending_approval'"),
                "报表生成": self._count("report_snapshots"),
            }
            report_type = "hr_summary"
            title = "HR 综合运营报表"
            summary = "招聘、面试和假勤数据均来自本地持久化数据层。"

        generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        report_id = self._next_identifier("report_snapshots", "report_id", "RP")
        self._execute(
            """
            INSERT INTO report_snapshots (report_id, report_type, title, metrics_json, summary, generated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (report_id, report_type, title, json.dumps(metrics, ensure_ascii=False), summary, generated_at),
        )
        return {
            "report_id": report_id,
            "report_type": report_type,
            "title": title,
            "metrics": metrics,
            "summary": summary,
            "generated_at": generated_at,
        }

    def _initialize(self) -> None:
        with self._connection() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS leave_balances (
                    user_id TEXT PRIMARY KEY,
                    annual_leave_days INTEGER NOT NULL,
                    sick_leave_days INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS salary_slips (
                    user_id TEXT NOT NULL,
                    month TEXT NOT NULL,
                    employee_name TEXT NOT NULL,
                    department TEXT NOT NULL,
                    base_salary REAL NOT NULL,
                    performance_bonus REAL NOT NULL,
                    social_security REAL NOT NULL,
                    housing_fund REAL NOT NULL,
                    tax REAL NOT NULL,
                    net_salary REAL NOT NULL,
                    PRIMARY KEY (user_id, month)
                );
                CREATE TABLE IF NOT EXISTS manager_teams (
                    manager_id TEXT NOT NULL,
                    employee_id TEXT NOT NULL,
                    PRIMARY KEY (manager_id, employee_id)
                );
                CREATE TABLE IF NOT EXISTS candidates (
                    candidate_name TEXT PRIMARY KEY,
                    target_position TEXT NOT NULL,
                    recommended_for_interview INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS interview_availability (
                    entity_type TEXT NOT NULL,
                    entity_name TEXT NOT NULL,
                    start_time TEXT NOT NULL,
                    end_time TEXT NOT NULL,
                    PRIMARY KEY (entity_type, entity_name, start_time)
                );
                CREATE TABLE IF NOT EXISTS leave_requests (
                    request_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    leave_type TEXT NOT NULL,
                    leave_days REAL,
                    leave_start_date TEXT,
                    reason TEXT,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS interviews (
                    interview_id TEXT PRIMARY KEY,
                    candidate_name TEXT NOT NULL,
                    position TEXT NOT NULL,
                    interview_round TEXT NOT NULL,
                    start_time TEXT NOT NULL,
                    end_time TEXT,
                    interviewer TEXT NOT NULL,
                    interview_method TEXT NOT NULL,
                    location_or_link TEXT,
                    duration_minutes INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS report_snapshots (
                    report_id TEXT PRIMARY KEY,
                    report_type TEXT NOT NULL,
                    title TEXT NOT NULL,
                    metrics_json TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    generated_at TEXT NOT NULL
                );
                """
            )
            self._seed(connection)

    def _seed(self, connection: sqlite3.Connection) -> None:
        if connection.execute("SELECT COUNT(*) FROM leave_balances").fetchone()[0] == 0:
            connection.executemany(
                "INSERT INTO leave_balances VALUES (?, ?, ?)",
                [("u001", 7, 5), ("u002", 2, 3), ("E202607", 5, 3), ("E202608", 2, 1)],
            )
        if connection.execute("SELECT COUNT(*) FROM salary_slips").fetchone()[0] == 0:
            connection.executemany(
                "INSERT INTO salary_slips VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    ("E202607", "2026-07", "张同学", "研发中心", 12000, 1800, 960, 840, 420, 11580),
                    ("E202608", "2026-07", "李四", "研发中心", 9800, 1200, 780, 680, 260, 9280),
                    ("E202607", "2026-06", "张同学", "研发中心", 12000, 1500, 960, 840, 390, 11310),
                ],
            )
        connection.executemany(
            "INSERT OR IGNORE INTO salary_slips VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                ("1", "2026-07", "张三", "研发部", 12000, 1500, 960, 840, 650, 11050),
                ("2", "2026-07", "王主管", "研发部", 16000, 2200, 1280, 1120, 980, 14820),
                ("3", "2026-07", "黄 HR", "人力资源部", 14000, 1800, 1120, 980, 760, 12940),
                ("4", "2026-07", "系统管理员", "平台运维组", 15000, 2000, 1200, 1050, 850, 13900),
            ],
        )
        if connection.execute("SELECT COUNT(*) FROM manager_teams").fetchone()[0] == 0:
            connection.executemany("INSERT INTO manager_teams VALUES (?, ?)", [("M001", "E202607"), ("M001", "E202608")])
        if connection.execute("SELECT COUNT(*) FROM candidates").fetchone()[0] == 0:
            connection.executemany(
                "INSERT INTO candidates VALUES (?, ?, ?)",
                [("候选人A", "AI 应用实习生", 1), ("候选人B", "Java 后端实习生", 0)],
            )
        if connection.execute("SELECT COUNT(*) FROM interview_availability").fetchone()[0] == 0:
            connection.executemany(
                "INSERT INTO interview_availability VALUES (?, ?, ?, ?)",
                [
                    ("candidate", "候选人A", "2026-07-10 09:30", "2026-07-10 11:30"),
                    ("candidate", "候选人A", "2026-07-10 14:00", "2026-07-10 17:30"),
                    ("candidate", "候选人B", "2026-07-10 10:00", "2026-07-10 12:00"),
                    ("candidate", "候选人B", "2026-07-11 15:00", "2026-07-11 18:00"),
                    ("interviewer", "黄 HR", "2026-07-10 10:00", "2026-07-10 12:00"),
                    ("interviewer", "黄 HR", "2026-07-10 14:00", "2026-07-10 16:00"),
                    ("interviewer", "刘主管", "2026-07-10 15:00", "2026-07-10 18:00"),
                    ("interviewer", "刘主管", "2026-07-11 09:30", "2026-07-11 11:30"),
                    ("room", "会议室 A", "2026-07-10 09:00", "2026-07-10 12:00"),
                    ("room", "会议室 A", "2026-07-10 14:00", "2026-07-10 15:30"),
                    ("room", "会议室 B", "2026-07-10 15:00", "2026-07-10 18:00"),
                    ("room", "会议室 B", "2026-07-11 15:00", "2026-07-11 17:00"),
                ],
            )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        return connection

    @contextmanager
    def _connection(self):
        connection = self._connect()
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _fetch_one(self, query: str, params: tuple[Any, ...]) -> sqlite3.Row | None:
        with self._connection() as connection:
            return connection.execute(query, params).fetchone()

    def _fetch_all(self, query: str, params: tuple[Any, ...]) -> list[sqlite3.Row]:
        with self._connection() as connection:
            return connection.execute(query, params).fetchall()

    def _execute(self, query: str, params: tuple[Any, ...]) -> None:
        with self._connection() as connection:
            connection.execute(query, params)

    def _count(self, table: str, where: str = "") -> int:
        query = f"SELECT COUNT(*) FROM {table}"
        if where:
            query += f" WHERE {where}"
        with self._connection() as connection:
            return int(connection.execute(query).fetchone()[0])

    def _next_identifier(self, table: str, column: str, prefix: str) -> str:
        day = datetime.now().strftime("%Y%m%d")
        with self._connection() as connection:
            count = int(connection.execute(f"SELECT COUNT(*) FROM {table} WHERE {column} LIKE ?", (f"{prefix}-{day}-%",)).fetchone()[0])
        return f"{prefix}-{day}-{count + 1:04d}"


def get_data_repository() -> HRDataRepository:
    return HRDataRepository()
