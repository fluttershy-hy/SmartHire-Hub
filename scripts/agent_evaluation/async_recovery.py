"""Two real JVMs + disposable MySQL + controlled HTTP Agent fault injection.

Provide JAVA_HOME, SPRING_DATASOURCE_*, EVALUATION_CONTAINER and
ASYNC_EVALUATION_DISPOSABLE=true. Build the executable backend jar first.
This measures recovery/correctness, not LLM extraction quality or throughput.
"""
from __future__ import annotations
import concurrent.futures
import json
import os
from pathlib import Path
import re
import signal
import socket
import subprocess
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import requests

ROOT = Path(__file__).resolve().parents[2]
PORTS = [18101, 18102]
AGENT_PORT = 18103
OUT = Path(os.environ.get("ASYNC_EVALUATION_OUTPUT", "/tmp/smarthire-async-evaluation"))
CONTAINER = os.environ.get("EVALUATION_CONTAINER", "smarthire-async-test")
RUN = uuid.uuid4().hex[:10]
processes = {}
handles = []
tokens = {}
checks = []
policies = {}
policy_lock = threading.Lock()
submitted = []


def sql(statement):
    return subprocess.run(["docker", "--host=unix:///var/run/docker.sock", "exec", CONTAINER,
        "sh", "-c", 'MYSQL_PWD="$MYSQL_PASSWORD" mysql --default-character-set=utf8mb4 -u"$MYSQL_USER" -N -B hr_agent -e "$1"',
        "_", statement], capture_output=True, text=True, check=True).stdout.strip()


class Agent(BaseHTTPRequestHandler):
    def log_message(self, *_): pass

    def do_POST(self):
        if self.headers.get("Transfer-Encoding", "").lower() == "chunked":
            chunks = []
            while True:
                size = int(self.rfile.readline().split(b";",1)[0].strip(),16)
                if size == 0:
                    while self.rfile.readline().strip(): pass
                    break
                chunks.append(self.rfile.read(size)); self.rfile.read(2)
            raw = b"".join(chunks)
        else:
            raw = self.rfile.read(int(self.headers["Content-Length"]))
        body = json.loads(raw)
        cid = body["candidateId"]
        status = 200
        if self.path.endswith("/parse"):
            marker = re.search(r"case=([a-z0-9-]+)", body["resumeText"]).group(1)
            with policy_lock:
                policy = policies[marker]
                n = policy["calls"]
                policy["calls"] += 1
                status = policy.get("statuses", [200])[min(n, len(policy.get("statuses", [200]))-1)]
                delay = policy.get("delays", [0])[min(n, len(policy.get("delays", [0]))-1)]
                policy["entered"].set()
            time.sleep(delay)
            name = re.search(r"姓名：([^\n]+)", body["resumeText"]).group(1)
            data = {"candidateId": cid + (1 if policy.get("wrong_id") else 0), "candidateName": name,
                    "contact": None, "education": [], "skills": [{"name": "Java", "type": "backend", "evidence": "技能：Java"}],
                    "projects": [], "internships": [], "certificates": [], "awards": [], "jdRelatedEvidence": []}
        else:
            data = {"candidateId": cid, "recommendationReason": "根据简历中的 Java 技能证据，建议面试核实项目经验。",
                    "riskNotes": [], "interviewSuggestions": ["请介绍 Java 项目中的具体职责。"]}
        encoded = json.dumps(data if status == 200 else {"message": "injected dependency failure"}).encode()
        try:
            self.send_response(status); self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(encoded))); self.end_headers(); self.wfile.write(encoded)
        except (BrokenPipeError, ConnectionResetError): pass


def start(index):
    with socket.socket() as probe:
        if probe.connect_ex(("127.0.0.1", PORTS[index])) == 0:
            raise RuntimeError("Evaluation port already in use")
    handle = (OUT / f"instance-{index}.log").open("a"); handles.append(handle)
    env = dict(os.environ, SERVER_PORT=str(PORTS[index]), SERVER_ADDRESS="127.0.0.1")
    env.update({"RESUME_AGENT_PARSE_URL": f"http://127.0.0.1:{AGENT_PORT}/agent/resume/parse",
        "RESUME_AGENT_EXPLAIN_URL": f"http://127.0.0.1:{AGENT_PORT}/agent/resume/explain"})
    jar = ROOT / "backend/target/hr-agent-backend-0.0.1-SNAPSHOT.jar"
    args = [str(Path(os.environ["JAVA_HOME"]) / "bin/java"), "-Xmx256m", "-jar", str(jar),
        "--resume.tasks.lease-seconds=3", "--resume.tasks.poll-ms=100", "--resume.tasks.concurrency=1",
        "--resume.tasks.retry-base-ms=100", "--resume.tasks.local-fallback=false"]
    processes[index] = subprocess.Popen(args, cwd=ROOT, env=env, stdout=handle, stderr=handle)
    deadline = time.monotonic()+90
    while time.monotonic() < deadline:
        try:
            if requests.get(f"http://127.0.0.1:{PORTS[index]}/v3/api-docs", timeout=1).ok: return
        except requests.RequestException: pass
        if processes[index].poll() is not None: raise RuntimeError("Backend startup failed; inspect local logs")
        time.sleep(.25)
    raise TimeoutError("Backend startup deadline")


def request(index, path, method="GET", role="hr", **kwargs):
    response = requests.request(method, f"http://127.0.0.1:{PORTS[index]}{path}", timeout=15,
        headers={"Authorization": "Bearer " + tokens.get(role, "")}, **kwargs)
    return response.status_code, response.json()


def policy(**kwargs):
    key = RUN+"-"+uuid.uuid4().hex[:6]
    policies[key] = dict(calls=0, entered=threading.Event(), **kwargs)
    return key


def upload(key, candidate=None, request_key=None, name="Candidate", index=0):
    data = {"jobId": "2", "idempotencyKey": request_key or key, "sourceChannel": "evaluation", "receiver": "HR"}
    if candidate: data["candidateId"] = str(candidate)
    status, body = request(index, "/api/resume/tasks", method="POST", data=data,
        files={"file": ("evaluation.txt", f"case={key}\n姓名：{name}\n技能：Java".encode(), "text/plain")})
    assert status == 202 and body["code"] == 200, (status, body)
    task = body["data"]
    if task["taskId"] not in [t["taskId"] for t in submitted]: submitted.append(task)
    return task


def wait_task(task, expected="SUCCEEDED", index=1):
    deadline = time.monotonic()+25
    while time.monotonic() < deadline:
        _, response = request(index, "/api/resume/tasks/"+task["taskId"])
        value = response["data"]
        if value["state"] == expected: return value
        if value["state"] in {"FAILED", "SUPERSEDED"} and expected != value["state"]:
            raise AssertionError(f"Unexpected terminal state {value['state']}")
        time.sleep(.1)
    raise TimeoutError("Task did not reach expected state")


def one_result(task):
    assert sql(f"SELECT COUNT(*) FROM resume_processing_result WHERE task_id='{task['taskId']}'") == "1"
    for table in ["resume_profile", "resume_score", "resume_recommendation"]:
        assert sql(f"SELECT COUNT(*) FROM {table} WHERE candidate_id={task['candidateId']}") == "1"


def check(name, action):
    begun = time.monotonic()
    try:
        detail = action() or {}
        checks.append(dict(name=name, passed=True, durationMs=round((time.monotonic()-begun)*1000,2), **detail))
    except Exception as error:
        checks.append(dict(name=name, passed=False, failureType=type(error).__name__, durationMs=round((time.monotonic()-begun)*1000,2)))
        raise
    print(name+": passed", flush=True)


def main():
    if os.environ.get("ASYNC_EVALUATION_DISPOSABLE") != "true":
        raise SystemExit("Set ASYNC_EVALUATION_DISPOSABLE=true only for a disposable test database")
    OUT.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer(("127.0.0.1", AGENT_PORT), Agent)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        start(0); start(1)
        section = (ROOT/"README.md").read_text().split("#### 1. 用户登录",1)[1].split("#### 2.",1)[0]
        password = re.search(r'"password"\s*:\s*"([^"]+)"', section).group(1)
        for role in ["hr", "employee", "admin"]:
            _, login = request(0, "/api/user/login", method="POST", json={"username":role,"password":password})
            tokens[role] = login["data"]["token"]

        def replay():
            key=policy(); task=upload(key); same=upload(key,index=1)
            assert task["taskId"] == same["taskId"] and task["candidateId"] == same["candidateId"]
            wait_task(task); one_result(task)
            return {"resultRows":1}
        check("submission replay across two JVMs", replay)

        def kill_recover():
            processes[1].send_signal(signal.SIGSTOP)
            key=policy(delays=[4,0]); task=upload(key)
            assert policies[key]["entered"].wait(10)
            begun=time.monotonic(); processes[0].kill(); processes[0].wait(10)
            processes[1].send_signal(signal.SIGCONT)
            result=wait_task(task); one_result(task)
            assert result["attempt"] == 2
            recovery=round((time.monotonic()-begun)*1000,2)
            start(0)
            return {"recoveryMs":recovery,"attempts":result["attempt"],"resultRows":1}
        check("SIGKILL worker recovery by other JVM",kill_recover)

        def stale_worker():
            processes[1].send_signal(signal.SIGSTOP)
            key=policy(delays=[4,0]); task=upload(key)
            assert policies[key]["entered"].wait(10)
            processes[0].send_signal(signal.SIGSTOP); processes[1].send_signal(signal.SIGCONT)
            result=wait_task(task)
            processes[0].send_signal(signal.SIGCONT)
            time.sleep(1)
            one_result(task); assert result["generation"] == 2
            return {"generation":2,"resultRows":1}
        check("paused worker resumes after lease takeover",stale_worker)

        def replace():
            key=policy(delays=[2]); first=upload(key,name="Old")
            assert policies[key]["entered"].wait(10)
            second=upload(policy(),candidate=first["candidateId"],name="New")
            wait_task(second); wait_task(first,"SUPERSEDED")
            time.sleep(2.2)
            assert sql(f"SELECT name FROM candidate WHERE id={second['candidateId']}") == "New"
            assert sql(f"SELECT COUNT(*) FROM resume_processing_result WHERE task_id='{first['taskId']}'") == "0"
            one_result(second)
            return {"publishedVersion":2,"supersededResultRows":0}
        check("new version fences slow old computation", replace)

        def transient():
            task=upload(policy(statuses=[503,503,200])); result=wait_task(task); one_result(task)
            assert result["attempt"] == 3
            return {"attempts":3,"resultRows":1}
        check("HTTP 503 retries then succeeds",transient)

        def permanent_retry():
            key=policy(statuses=[400]); task=upload(key); failed=wait_task(task,"FAILED")
            assert failed["attempt"] == 1
            policies[key]["statuses"]=[200]
            def retry(index): return request(index,"/api/resume/tasks/"+task["taskId"]+"/retry",method="POST")
            with concurrent.futures.ThreadPoolExecutor(2) as pool:
                responses=list(pool.map(retry,[0,1]))
            assert all(body["code"]==200 for _,body in responses)
            result=wait_task(task); one_result(task)
            assert result["attempt"]==1
            return {"initialAttempts":1,"manualRetryResultRows":1}
        check("HTTP 400 stops and duplicate manual retry is safe",permanent_retry)

        def budget():
            task=upload(policy(statuses=[503])); result=wait_task(task,"FAILED")
            assert result["attempt"] == 3
            assert sql(f"SELECT COUNT(*) FROM resume_processing_result WHERE task_id='{task['taskId']}'") == "0"
            return {"attempts":3,"resultRows":0}
        check("transient error retry budget exhaustion",budget)

        def invalid_response():
            task=upload(policy(wrong_id=True)); result=wait_task(task,"FAILED")
            assert result["attempt"]==1
            assert sql(f"SELECT COUNT(*) FROM resume_profile WHERE candidate_id={task['candidateId']}")=="0"
            return {"attempts":1,"profileRows":0}
        check("wrong candidate in Agent response is rejected",invalid_response)

        def authorization():
            task=submitted[0]
            status,body=request(0,"/api/resume/tasks/"+task["taskId"],role="employee")
            assert status==403 and body["code"]==403
            # Admin-owned task is readable by admin, but not by another HR.
            original=tokens["hr"]; tokens["hr"]=tokens["admin"]
            try:
                other=upload(policy())
                wait_task(other,index=0)
            finally: tokens["hr"]=original
            status,body=request(1,"/api/resume/tasks/"+other["taskId"])
            assert status==403 and body["code"]==403
            return {"blockedRequests":2}
        check("role and task owner checks over HTTP",authorization)

    finally:
        for process in processes.values():
            if process.poll() is None:
                process.send_signal(signal.SIGCONT); process.terminate()
        for process in processes.values():
            try: process.wait(10)
            except subprocess.TimeoutExpired: process.kill(); process.wait()
        server.shutdown()
        for handle in handles: handle.close()
        report={"runId":RUN,"generatedAtUtc":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),
            "scope":"two real Spring Boot JVMs, one MySQL; controlled Agent HTTP faults; no real LLM",
            "leaseSeconds":3,"maxAttempts":3,"localFallback":False,"total":len(checks),
            "passed":sum(c["passed"] for c in checks),"checks":checks}
        (OUT/"results.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")


if __name__=="__main__": main()
