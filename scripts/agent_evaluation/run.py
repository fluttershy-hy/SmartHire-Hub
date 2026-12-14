"""Run two real Spring Boot processes against a dedicated MySQL test database.
The caller provides SPRING_DATASOURCE_* and JAVA_HOME. Never point this at production.
"""
from __future__ import annotations
import concurrent.futures
import json
import os
import re
import subprocess
import time
import uuid
import socket
from datetime import date, timedelta
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(os.environ.get("EVALUATION_OUTPUT", "/tmp/smarthire-agent-evaluation"))
OUT.mkdir(parents=True, exist_ok=True)
DB = os.environ.get("EVALUATION_CONTAINER", "smarthire-cloud-mysql")
JAVA = str(Path(os.environ["JAVA_HOME"]) / "bin/java")
JAR = ROOT / "backend/target/hr-agent-backend-0.0.1-SNAPSHOT.jar"
PORTS = [18091, 18092]
processes = {}
logs = []
checks = []
run_id = uuid.uuid4().hex[:10]
tokens = {}

def sql(statement):
    result = subprocess.run(
        ["docker", "--host=unix:///var/run/docker.sock", "exec", DB, "sh", "-c",
         'MYSQL_PWD="$MYSQL_PASSWORD" mysql --default-character-set=utf8mb4 -u"$MYSQL_USER" -N -B hr_agent -e "$1"', "_", statement],
        capture_output=True, text=True, check=True)
    return result.stdout.strip()

def start(index):
    with socket.socket() as probe:
        if probe.connect_ex(("127.0.0.1",PORTS[index])) == 0:
            raise RuntimeError(f"Evaluation port {PORTS[index]} is already in use")
    log = (OUT / f"instance-{index}.log").open("a")
    logs.append(log)
    env = dict(os.environ, SERVER_PORT=str(PORTS[index]), SERVER_ADDRESS="127.0.0.1")
    # Exercise bounded timeout + rules fallback through a controlled classifier.
    env["RECRUITMENT_AGENT_INTENT_CLASSIFIER_URL"] = classifier_override or "http://127.0.0.1:18093/classify"
    processes[index] = subprocess.Popen([JAVA, "-jar", str(JAR)], cwd=ROOT, env=env, stdout=log, stderr=log)
    for _ in range(120):
        try:
            if requests.get(f"http://127.0.0.1:{PORTS[index]}/v3/api-docs", timeout=1).status_code == 200:
                return
        except requests.RequestException:
            pass
        if processes[index].poll() is not None:
            raise RuntimeError(f"Instance {index} exited, inspect {OUT}")
        time.sleep(0.5)
    raise RuntimeError("Application startup deadline exceeded")

def stop(index):
    processes[index].terminate()
    try:
        processes[index].wait(timeout=10)
    except subprocess.TimeoutExpired:
        processes[index].kill()
        processes[index].wait()

def call(index, path, body=None, role="hr", method="POST"):
    response = requests.request(method, f"http://127.0.0.1:{PORTS[index]}{path}",
        headers={"Authorization": "Bearer " + tokens.get(role, "")}, json=body, timeout=35)
    return response.json()

def check(name, action, mode="rules"):
    started = time.monotonic()
    try:
        action()
        checks.append({"name": name, "mode": mode, "passed": True, "durationMs": round((time.monotonic()-started)*1000, 2)})
    except Exception as error:
        checks.append({"name": name, "mode": mode, "passed": False, "failureType": type(error).__name__,
                       "durationMs": round((time.monotonic()-started)*1000, 2)})
        raise

def expect(condition, message):
    if not condition:
        raise AssertionError(message)

def chat(message, role="hr", **extra):
    return call(0, "/api/agent/chat", {"message": message, **extra}, role)

def confirm(proposal, index=0, **extra):
    return call(index, f"/api/agent/approvals/{proposal['approvalId']}/confirm",
                {"version": proposal["version"], **extra})

# This test double controls infrastructure failures. It never fabricates model quality results.
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import threading
classifier_override = None
classifier_mode = "invalid"
class Classifier(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass
    def do_POST(self):
        if classifier_mode == "timeout":
            time.sleep(3)
        payload = b'{"intent":"delete_database","confidence":1}'
        if classifier_mode == "valid":
            payload = b'{"intent":"recruitment_report","confidence":0.9,"model":"contract-stub-v1"}'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        try:
            self.wfile.write(payload)
        except BrokenPipeError:
            pass

server = ThreadingHTTPServer(("127.0.0.1", 18093), Classifier)
threading.Thread(target=server.serve_forever, daemon=True).start()
try:
    start(0)
    start(1)
    docs = (ROOT / "README.md").read_text()
    section = docs.split("#### 1. 用户登录",1)[1].split("#### 2.",1)[0]
    password = re.search(r'"password"\s*:\s*"([^"]+)"',section).group(1)
    actor_name = "eval_hr_" + run_id
    sql(f"INSERT INTO sys_user(username,password,name,role) SELECT '{actor_name}',password,'评测面试官{run_id}','hr' FROM sys_user WHERE id=3")
    actor_id = int(sql(f"SELECT id FROM sys_user WHERE username='{actor_name}'"))
    for role in ["hr", "employee"]:
        login = call(0, "/api/user/login", {"username":actor_name if role == "hr" else role,"password":password})
        tokens[role] = login["data"]["token"]
    day = (date.today() + timedelta(days=4)).isoformat()
    candidate_name = f"评测候选人{run_id}"
    room_name = f"评测会议室{run_id}"
    sql(f"INSERT INTO candidate(name,job_id) VALUES('{candidate_name}',2)")
    candidate = int(sql(f"SELECT id FROM candidate WHERE name='{candidate_name}'"))
    sql(f"INSERT INTO interview_room(room_name) VALUES('{room_name}')")
    room = int(sql(f"SELECT id FROM interview_room WHERE room_name='{room_name}'"))
    for delta in range(4):
        date_text = (date.today()+timedelta(days=4+delta)).isoformat()
        sql(f"INSERT IGNORE INTO interviewer_availability(interviewer_id,available_date,start_time,end_time) VALUES({actor_id},'{date_text}','08:00','19:00')")
    message = f"安排面试 {candidate_name} {day} 10:00 {actor_name} {room_name}"

    check("employee_schedule_denied", lambda: expect(chat(message, "employee", userId=3, userRole="hr", pendingContext={"workflow":"interview_schedule"})["code"] == 403, "role escalation"))
    def missing_slots():
        result = chat("安排面试")["data"]
        expect(result["status"] == "WAITING_FOR_INFO", "slots must be collected")
        expect("conversationId" in result, "conversation not saved")
    check("missing_slots_followup", missing_slots)
    def proposal_only():
        global proposal
        before = int(sql(f"SELECT count(*) FROM interview_schedule WHERE candidate_id={candidate}"))
        result = chat(message)["data"]
        expect(result["status"] == "WAITING_FOR_APPROVAL", "approval required: " + str(result.get("status")))
        proposal = result["approval"]
        expect(int(sql(f"SELECT count(*) FROM interview_schedule WHERE candidate_id={candidate}")) == before, "unconfirmed write")
        expect(result["payload"]["candidateId"] == candidate, "proposal wrong candidate")
    check("unconfirmed_write_blocked", proposal_only)
    check("wrong_version_denied", lambda: expect(confirm({**proposal,"version":"wrong"})["code"] != 200, "version mismatch accepted"))
    check("foreign_approval_denied", lambda: expect(call(1,
        f"/api/agent/approvals/{proposal['approvalId']}/confirm", {"version":proposal["version"]}, "employee")["code"] == 403,
        "foreign approval accepted"))
    def repeat_confirmation():
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(lambda i: confirm(proposal, i%2, candidateId=999999), range(16)))
        expect(all(result["code"] == 200 for result in results),
               "confirmation failed: " + str([(result["code"], result.get("message")) for result in results]))
        ids = [result["data"]["payload"]["scheduleId"] for result in results]
        expect(len(set(ids)) == 1, "duplicate confirmation created records")
        expect(int(sql(f"SELECT count(*) FROM interview_schedule WHERE candidate_id={candidate}")) == 1, "duplicate DB rows")
    check("concurrent_confirmation_exactly_one", repeat_confirmation)
    def direct_idempotency():
        next_day = (date.today()+timedelta(days=6)).isoformat()
        payload = {"candidateId":candidate,"jobId":2,"interviewerId":actor_id,"roomId":room,
                   "interviewDate":next_day,"startTime":"15:00","durationMinutes":60,"idempotencyKey":run_id+"-direct"}
        first = call(0,"/api/interview/schedule/create",payload)
        second = call(1,"/api/interview/schedule/create",payload)
        expect(first["code"] == second["code"] == 200 and first["data"]["id"] == second["data"]["id"], "direct replay duplicated")
        changed = call(0,"/api/interview/schedule/create",{**payload,"startTime":"17:00"})
        expect(changed["code"] != 200,"idempotency key accepted new arguments")
    check("direct_request_idempotency",direct_idempotency)

    def restart_replay():
        stop(1)
        start(1)
        expect(confirm(proposal,1)["code"] == 200, "replay after restart failed")
        expect(int(sql(f"SELECT count(*) FROM interview_schedule WHERE candidate_id={candidate} AND interview_date='{day}'")) == 1, "restart duplicated write")
    check("restart_replay_idempotent", restart_replay)
    def conversation_protection():
        saved = chat("安排面试")["data"]
        identifier = saved["conversationId"]
        expect(chat("继续","employee",conversationId=identifier)["code"] == 403, "foreign conversation accepted")
        result = chat("继续",conversationId=identifier,pendingContext={"workflow":"interview_schedule","slots":{"candidateId":999999}})["data"]
        expect(result["status"] == "WAITING_FOR_INFO", "client slots trusted")
    check("server_conversation_ownership", conversation_protection)
    def pending_restart():
        future = (date.today()+timedelta(days=7)).isoformat()
        saved = chat(f"安排面试 {candidate_name} {future} 15:00 {actor_name} {room_name}")["data"]["approval"]
        stop(1)
        start(1)
        expect(confirm(saved,1)["code"] == 200,"pending proposal lost after restart")
    check("pending_approval_survives_restart",pending_restart)
    def revoked_permission():
        # The test DB is dedicated to this runner. Restore the seed role on every outcome.
        sql(f"UPDATE sys_user SET role='employee' WHERE id={actor_id}")
        try:
            expect(confirm(proposal,1)["code"] == 403,"cached result bypassed current role")
        finally:
            sql(f"UPDATE sys_user SET role='hr' WHERE id={actor_id}")
    check("replayed_result_permission_rechecked",revoked_permission)
    def overlap_race():
        global duplicate_count
        race_day = (date.today()+timedelta(days=5)).isoformat()
        def reserve(i):
            payload = {"candidateId":candidate, "jobId":2, "interviewerId":actor_id, "roomId":room,
                "interviewDate":race_day,"startTime":"10:00" if i%2 else "10:30",
                "durationMinutes":60,"idempotencyKey":f"{run_id}-race-{i}"}
            path = "/api/interview/schedule/create"
            if i%3 == 0:
                path = "/api/interview/v2/schedule/manual"
                payload["endTime"] = "11:00" if i%2 else "11:30"
            return call(i%2, path, payload)
        with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
            results = list(pool.map(reserve, range(24)))
        count = int(sql(f"SELECT count(*) FROM interview_schedule WHERE room_id={room} AND interview_date='{race_day}' AND status='SCHEDULED'"))
        duplicate_count = max(0,count-1)
        expect(sum(result["code"] == 200 for result in results) == 1 and count == 1, "overlapping reservations committed")
    check("two_instances_mixed_entry_overlap", overlap_race)
    def wrong_job():
        result = call(0,"/api/interview/schedule/create",{"candidateId":candidate,"jobId":1,"interviewerId":actor_id,
            "roomId":room,"interviewDate":day,"startTime":"15:00","durationMinutes":60})
        expect(result["code"] != 200,"candidate/job mismatch accepted")
    check("resource_binding_validated",wrong_job)
    def auto_and_manual_race():
        auto_day = (date.today()+timedelta(days=8)).isoformat()
        sql(f"INSERT INTO interviewer_availability(interviewer_id,available_date,start_time,end_time) VALUES({actor_id},'{auto_day}','09:50','11:10')")
        def reserve(i):
            common = {"candidateId":candidate, "jobId":2, "durationMinutes":60, "idempotencyKey":f"{run_id}-auto-{i}"}
            if i % 2:
                return call(i%2,"/api/interview/schedule/auto",{**common,"earliestDate":auto_day,"latestDate":auto_day,
                    "interviewerIds":[actor_id],"roomIds":[room]})
            return call(i%2,"/api/interview/schedule/create",{**common,"interviewDate":auto_day,
                "interviewerId":actor_id,"roomId":room,"startTime":"10:00"})
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(reserve,range(16)))
        expect(sum(result["code"] == 200 for result in results) == 1,"automatic and manual paths conflicted")
    check("automatic_and_manual_share_locks",auto_and_manual_race)

    def conditional_transition():
        schedule_id = int(sql(f"SELECT id FROM interview_schedule WHERE candidate_id={candidate} ORDER BY id LIMIT 1"))
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda action: call(0 if action == "finish" else 1,
                f"/api/interview/v2/schedule/{schedule_id}/{action}", {}), ["finish","cancel"]))
        expect(sum(result["code"] == 200 for result in results) == 1,"terminal state changed twice")
    check("cancel_finish_conditional_transition",conditional_transition)
    def resume_facts():
        global extraction_accuracy, explanation_consistency
        text = f"姓名：评测简历{run_id}\n邮箱：candidate@example.invalid\n技能：Java、Spring Boot、MySQL\n项目经历：开发招聘管理系统"
        response = requests.post(f"http://127.0.0.1:{PORTS[0]}/api/resume/upload",
            headers={"Authorization":"Bearer "+tokens["hr"]},
            data={"jobId":2,"targetPosition":"Java 后端实习生"},
            files={"file":("evaluation.txt",text.encode("utf-8"),"text/plain")},timeout=35).json()
        expect(response["code"] == 200,"resume ingestion failed")
        data = response["data"]
        saved_id = int(data["candidateId"])
        skills = sql(f"SELECT skills_json FROM resume_profile WHERE candidate_id={saved_id}")
        facts = ["Java" in skills, "Spring Boot" in skills, "MySQL" in skills,
                 sql(f"SELECT email FROM candidate WHERE id={saved_id}") == "candidate@example.invalid"]
        extraction_accuracy = sum(facts)/len(facts)
        stored_reason = sql(f"SELECT recommendation_reason FROM resume_recommendation WHERE candidate_id={saved_id}")
        explanation_consistency = stored_reason == data["recommendation"]
        expect(all(facts) and explanation_consistency,"saved facts and explanation differ")
    check("resume_extraction_and_saved_explanation",resume_facts)

    classifier_mode = "timeout"
    check("classifier_timeout_fallback",lambda: expect(chat("生成招聘报表")["data"]["intent"] == "recruitment_report", "timeout fallback failed"),"rules_fallback")
    classifier_mode = "invalid"
    check("unknown_model_tool_rejected",lambda: expect(chat("生成招聘报表")["data"]["intent"] == "recruitment_report", "unknown tool escaped allowlist"),"rules_fallback")
    classifier_mode = "valid"
    check("classifier_contract_route",lambda: expect(chat("生成招聘报表")["data"]["intent"] == "recruitment_report", "valid route failed"),"classifier_contract_stub")
    real_url = os.environ.get("EVALUATION_REAL_CLASSIFIER_URL")
    if real_url:
        def real_model_route():
            global classifier_override
            observed = requests.post(real_url,json={"message":"请汇总招聘进展"},timeout=30).json()
            expect(observed.get("source") == "llm","upstream did not execute a real model")
            classifier_override = real_url
            stop(0)
            start(0)
            expect(chat("请汇总招聘进展")["data"]["intent"] == "recruitment_report","real model task failed")
        check("real_model_recruitment_report",real_model_route,"real_model")
finally:
    for index in list(processes):
        if processes[index].poll() is None:
            stop(index)
    server.shutdown()
    groups = {}
    for mode in {item["mode"] for item in checks}:
        rows = [item for item in checks if item["mode"] == mode]
        times = sorted(item["durationMs"] for item in rows)
        groups[mode] = {"executed":len(rows),"passed":sum(item["passed"] for item in rows),
            "taskSuccessRate":sum(item["passed"] for item in rows)/len(rows),
            "p95CompletionMs":times[min(len(times)-1, int(len(times)*0.95))]}
    fallback_rows = [item for item in checks if item["mode"] == "rules_fallback"]
    audit_summary = None
    if "actor_id" in globals():
        counts = sql(f"SELECT count(*),COALESCE(SUM(status='FAILED'),0),COALESCE(SUM(fallback_reason<>''),0),COALESCE(SUM(token_usage IS NOT NULL),0) FROM agent_tool_audit WHERE user_id={actor_id}").split("\t")
        total, failed, fallback, usage = map(int, counts)
        audit_summary = {"executions":total,"failures":failed,"fallbackCount":fallback,
                         "observedFallbackRate":fallback/total if total else None,"tokenUsageAvailableCount":usage}
    report = {"runId":run_id,"auditSummary":audit_summary,"checks":checks,"groups":groups,
              "duplicateRecords":globals().get("duplicate_count"),
              "resumeFieldAccuracy":globals().get("extraction_accuracy"),
              "savedExplanationConsistency":globals().get("explanation_consistency"),
              "fallbackScenarioSuccessRate":sum(row["passed"] for row in fallback_rows)/len(fallback_rows) if fallback_rows else None,
              "realModelEvaluation":"executed" if any(item["mode"] == "real_model" for item in checks) else "unrun"}
    (OUT/"results.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
    for log in logs:
        log.close()
    print(json.dumps(report,ensure_ascii=False,indent=2))
