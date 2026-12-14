from unittest.mock import patch
from frontend.src import resume_api
from pathlib import Path
import importlib
import pytest


def test_upload_retry_reuses_key_but_changed_file_or_candidate_uses_new_key():
    with patch.object(resume_api, "_request") as request:
        def submit(content=b"Java", candidate=None):
            resume_api.submit_resume_task("resume.txt", content, "Java", "campus", "HR", "token", 2,
                                          candidate_id=candidate)
            return request.call_args.kwargs["data"]["idempotencyKey"]
        first = submit()
        assert submit() == first
        assert submit(b"Python") != first
        assert submit(candidate=123) != first


def test_explicit_key_and_replacement_candidate_are_sent_to_server():
    with patch.object(resume_api, "_request") as request:
        resume_api.submit_resume_task("a.txt", b"Java", "Java", "campus", "HR", "token", 2,
                                      candidate_id=123, idempotency_key="retry-original-request")
        data = request.call_args.kwargs["data"]
        assert data["idempotencyKey"] == "retry-original-request"
        assert data["candidateId"] == "123"


def test_invalid_file_does_not_create_task():
    with patch.object(resume_api, "_request") as request:
        result = resume_api.submit_resume_task("a.exe", b"Java", "Java", "campus", "HR", "token", 2)
        assert not result.ok
        request.assert_not_called()


@pytest.mark.parametrize("state", ["SUCCEEDED", "FAILED"])
def test_upload_page_restores_server_tasks_and_offers_failed_task_retry(monkeypatch, state):
    import streamlit as st
    from streamlit.testing.v1 import AppTest
    frontend = Path(__file__).resolve().parents[1]
    monkeypatch.syspath_prepend(str(frontend))
    api = importlib.import_module("src.resume_api")
    cached = importlib.import_module("src.cached_api")
    result = api.ApiResult
    task = {"taskId":"task-example", "candidateId":42, "resumeVersion":1, "jobId":2,
            "fileName":"resume.txt", "state":state, "attempt":1, "createdAt":"2026-12-13",
            "isCurrentVersion":True,
            "result":{"matchScore":80,"recommendation":"岗位相关技能已提取。", "parsedResume":{"skills":[]}}}
    monkeypatch.setattr(cached,"cached_backend_jobs",lambda *a,**kw: result({"ok":True,"data":[{
        "id":"backend_2", "backend_id":2, "job_name":"Java", "required_skills":["Java"],"bonus_items":[]}]}))
    monkeypatch.setattr(api,"list_resume_tasks",lambda *a:result({"ok":True,"data":[task]}))
    monkeypatch.setattr(api,"get_resume_task",lambda *a:result({"ok":True,"data":task}))
    monkeypatch.setattr(type(st.sidebar),"page_link",lambda *a,**kw:None)
    monkeypatch.setattr(st,"page_link",lambda *a,**kw:None)
    with patch.object(api,"retry_resume_task",return_value=result({"ok":True,"data":{}})) as retry:
        app = AppTest.from_file(str(frontend/"pages/4_File_Upload.py"))
        app.session_state["user"]={"id":3,"backend_id":3,"name":"HR","employee_id":"3","role":"hr"}
        app.session_state["auth_mode"]="real"; app.session_state["token"]="test-token"
        app.session_state["resume_async_mode"]=True
        app.run(timeout=30)
        assert not app.exception
        if state=="SUCCEEDED":
            assert any("80" in item.value for item in app.success)
        else:
            next(button for button in app.button if button.label=="重试处理").click().run(timeout=30)
            assert not app.exception
            retry.assert_called_once_with("task-example","test-token")
