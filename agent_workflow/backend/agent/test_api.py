from __future__ import annotations

import unittest

import httpx

from agent_workflow.backend.agent.api import app, build_parse_response


class ResumeAgentApiTests(unittest.TestCase):
    def test_parse_response_matches_backend_contract(self) -> None:
        response = build_parse_response(
            {
                "jobId": 2001,
                "candidateId": 1001,
                "jobTitle": "Java Developer",
                "jobDescription": "Java, Spring Boot and MySQL experience.",
                "resumeText": "Name: Zhang San\nSkills: Java, Spring Boot, MySQL\nEmail: zhang@example.com",
            }
        )

        self.assertEqual(response["candidateId"], 1001)
        self.assertEqual(response["candidateName"], "Zhang San")
        self.assertEqual(response["contact"]["email"], "zhang@example.com")
        self.assertEqual([item["name"] for item in response["skills"]], ["Java", "Spring Boot", "SQL", "MySQL"])
        self.assertNotIn("finalScore", response)
        self.assertNotIn("screeningStatus", response)

    def test_parse_requires_resume_text(self) -> None:
        with self.assertRaisesRegex(ValueError, "resumeText"):
            build_parse_response(
                {
                    "jobId": 2001,
                    "candidateId": 1001,
                    "jobTitle": "Java Developer",
                    "jobDescription": "Java",
                    "resumeText": "",
                }
            )

    def test_parse_requires_job_id(self) -> None:
        with self.assertRaisesRegex(ValueError, "jobId"):
            build_parse_response(
                {
                    "candidateId": 1001,
                    "jobTitle": "Java Developer",
                    "jobDescription": "Java",
                    "resumeText": "Name: Zhang San\nSkills: Java",
                }
            )

    def test_parse_extracts_multiline_experience_with_common_chinese_headings(self) -> None:
        response = build_parse_response(
            {
                "jobId": 2001,
                "candidateId": 1002,
                "jobTitle": "Java Developer",
                "jobDescription": "Java experience.",
                "resumeText": (
                    "项目经验\n"
                    "智能招聘系统，负责 Java 后端接口开发\n"
                    "实习经验\n"
                    "某科技公司后端实习，参与业务联调"
                ),
            }
        )

        self.assertEqual(len(response["projects"]), 1)
        self.assertIn("智能招聘系统", response["projects"][0]["description"])
        self.assertEqual(len(response["internships"]), 1)
        self.assertIn("某科技公司", response["internships"][0]["description"])


class ResumeAgentRouteTests(unittest.IsolatedAsyncioTestCase):
    async def test_health_openapi_and_explain_endpoints(self) -> None:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://agent") as client:
            health = await client.get("/health")
            openapi = await client.get("/openapi.json")
            parse = await client.post(
                "/agent/resume/parse",
                json={
                    "jobId": 2001,
                    "candidateId": 1001,
                    "jobTitle": "Java Developer",
                    "jobDescription": "Java, Spring Boot and MySQL experience.",
                    "resumeText": "Name: Zhang San\\nSkills: Java, Spring Boot, MySQL",
                },
            )
            response = await client.post(
                "/agent/resume/explain",
                json={
                    "candidateId": 1001,
                    "candidateName": "Zhang San",
                    "jobTitle": "Java Developer",
                    "structuredResume": {"skills": []},
                    "scoreResult": {"finalScore": 82, "screeningStatus": "RECOMMENDED"},
                },
            )
            intent = await client.post("/agent/intent/classify", json={"message": "请帮我安排面试"})
            policy = await client.post(
                "/agent/policy/query",
                json={"question": "公司请假有哪些类型？"},
            )

        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.json(), {"status": "ok"})
        self.assertEqual(openapi.status_code, 200)
        self.assertIn("/agent/resume/parse", openapi.json()["paths"])
        self.assertIn("/agent/resume/explain", openapi.json()["paths"])
        self.assertIn("/agent/intent/classify", openapi.json()["paths"])
        self.assertIn("/agent/policy/query", openapi.json()["paths"])
        self.assertEqual(parse.status_code, 200)
        self.assertEqual(parse.json()["candidateId"], 1001)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["candidateId"], 1001)
        self.assertEqual(set(response.json()), {"candidateId", "recommendationReason", "riskNotes", "interviewSuggestions"})
        self.assertEqual(intent.status_code, 200)
        self.assertEqual(intent.json()["intent"], "interview_schedule")
        self.assertIn("charset=utf-8", intent.headers["content-type"])
        self.assertEqual(policy.status_code, 200)
        self.assertTrue(policy.json()["sources"])
        self.assertEqual(policy.json()["sources"][0]["fileName"], "attendance_process")


if __name__ == "__main__":
    unittest.main()
