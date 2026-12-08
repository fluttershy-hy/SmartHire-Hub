from __future__ import annotations

import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from agent_workflow.backend.agent.data_repository import HRDataRepository
from agent_workflow.backend.agent.tools import (
    create_leave_request_tool,
    generate_report_tool,
    query_salary_tool,
    schedule_interview_tool,
)


class PersistentDataToolsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = TemporaryDirectory()
        self.database_path = Path(self.temporary_directory.name) / "hr_agent.db"
        self.original_database_path = os.environ.get("HR_AGENT_DB_PATH")
        os.environ["HR_AGENT_DB_PATH"] = str(self.database_path)

    def tearDown(self) -> None:
        if self.original_database_path is None:
            os.environ.pop("HR_AGENT_DB_PATH", None)
        else:
            os.environ["HR_AGENT_DB_PATH"] = self.original_database_path
        self.temporary_directory.cleanup()

    def test_leave_requests_are_persisted_with_unique_identifiers(self) -> None:
        first = create_leave_request_tool(
            {
                "user_id": "E202607",
                "slots": {"leave_type": "年假", "leave_days": 1, "leave_start_date": "2026-07-11"},
            }
        )
        second = create_leave_request_tool(
            {
                "user_id": "E202607",
                "slots": {"leave_type": "年假", "leave_days": 2, "leave_start_date": "2026-07-14"},
            }
        )

        self.assertNotEqual(first["request_id"], second["request_id"])
        self.assertRegex(first["request_id"], r"^LR-\d{8}-\d{4}$")
        self.assertEqual(generate_report_tool("leave")["metrics"]["请假申请"], 2)
        self.assertEqual(generate_report_tool("leave")["metrics"]["待审批"], 2)

    def test_salary_and_interview_data_use_the_database(self) -> None:
        salary = query_salary_tool("E202607", "employee", "E202607")
        interview = schedule_interview_tool(
            candidate_name="候选人A",
            position="AI 应用实习生",
            interview_round="一面",
            interview_time="周五 15:00",
            interviewer="张经理",
            interview_method="线上腾讯会议",
        )

        self.assertTrue(salary["found"])
        self.assertEqual(salary["net_salary"], 11580)
        self.assertRegex(interview["interview_id"], r"^IV-\d{8}-\d{4}$")
        self.assertEqual(generate_report_tool("recruiting")["metrics"]["已排期"], 1)

    def test_repository_seeds_demo_data_once(self) -> None:
        repository = HRDataRepository(self.database_path)

        self.assertEqual(repository.get_leave_balance("E202607")["annual_leave_days"], 5)
        self.assertTrue(repository.manager_has_employee("M001", "E202608"))
        self.assertIn("候选人A", repository.get_interview_availability("candidate"))


if __name__ == "__main__":
    unittest.main()
