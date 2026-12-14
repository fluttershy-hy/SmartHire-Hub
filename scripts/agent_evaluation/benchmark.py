"""Fixed synthetic business benchmark with HTTP execution and independent DB checks."""
from __future__ import annotations
import argparse
import concurrent.futures
from datetime import date, timedelta, datetime, timezone
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import socket
import subprocess
import time
import uuid

import requests

ROOT = Path(__file__).resolve().parents[2]
DATASET = Path(__file__).with_name("cases.jsonl")

def percentile(values, fraction):
    ordered = sorted(values)
    return ordered[max(0, math.ceil(len(ordered)*fraction)-1)] if ordered else None

def normalize_skill(value):
    normalized = re.sub(r"[\s_./-]+", "", str(value).lower())
    return {"springframeworkboot":"springboot", "vuejs":"vue", "nodejs":"node"}.get(normalized, normalized)

class Benchmark:
    def __init__(self, output, port):
        self.output = output
        self.output.mkdir(parents=True, exist_ok=True)
        self.port = port
        self.base = f"http://127.0.0.1:{port}"
        self.run_id = uuid.uuid4().hex[:12]
        self.container = os.environ.get("EVALUATION_CONTAINER","smarthire-cloud-mysql")
        self.tokens = {}
        self.results = []
        self.process = None
        self.log = None
        self.actor_id = None
        self.actor = f"bench_hr_{self.run_id}"
        self.candidate_name = f"BenchCandidate_{self.run_id}"
        self.room_name = f"BenchRoom_{self.run_id}"
        self.field_counts = {"tp":0,"fp":0,"fn":0,"nameCorrect":0,"emailCorrect":0,"executed":0}
        self.performance = []
        self.performance_data_counts = {}
        self.session = requests.Session()

    def sql(self, query):
        command = ["docker","--host=unix:///var/run/docker.sock","exec",self.container,"sh","-c",
                   'MYSQL_PWD="$MYSQL_PASSWORD" mysql --default-character-set=utf8mb4 -u"$MYSQL_USER" -N -B hr_agent -e "$1"',
                   "_",query]
        result = subprocess.run(command,capture_output=True,text=True,check=True)
        return result.stdout.strip()

    def start(self):
        with socket.socket() as probe:
            if probe.connect_ex(("127.0.0.1",self.port)) == 0:
                raise RuntimeError("Benchmark port is already in use")
        env = dict(os.environ,SERVER_ADDRESS="127.0.0.1",SERVER_PORT=str(self.port),
                   RECRUITMENT_AGENT_INTENT_CLASSIFIER_URL="")
        self.log = (self.output/"application.log").open("w")
        executable = str(Path(os.environ["JAVA_HOME"])/"bin/java")
        self.process = subprocess.Popen(
            [executable,"-jar",str(ROOT/"backend/target/hr-agent-backend-0.0.1-SNAPSHOT.jar")],
            cwd=ROOT,env=env,stdout=self.log,stderr=self.log)
        for _ in range(120):
            if self.process.poll() is not None:
                raise RuntimeError("Benchmark application exited; inspect its log")
            try:
                response=self.session.get(self.base+"/v3/api-docs",timeout=1)
                if response.status_code==200:
                    return
            except requests.RequestException:
                pass
            time.sleep(.5)
        raise RuntimeError("Benchmark startup timed out")

    def setup(self):
        section=(ROOT/"README.md").read_text().split("#### 1. 用户登录",1)[1].split("#### 2.",1)[0]
        password=re.search(r'"password"\s*:\s*"([^"]+)"',section).group(1)
        self.sql(f"INSERT INTO sys_user(username,password,name,role) SELECT '{self.actor}',password,'{self.actor}','hr' FROM sys_user WHERE id=3")
        self.actor_id=int(self.sql(f"SELECT id FROM sys_user WHERE username='{self.actor}'"))
        for role,username in [("hr",self.actor),("employee","employee"),("manager","manager")]:
            data=self.session.post(self.base+"/api/user/login",json={"username":username,"password":password},timeout=10).json()
            self.tokens[role]=data["data"]["token"]
        self.job_title=f"Java 后端评测职位_{self.run_id}"
        self.sql(f"INSERT INTO recruit_job(job_title,job_description,required_skills,preferred_skills) VALUES('{self.job_title}','Java Spring Boot MySQL',JSON_ARRAY('Java','Spring Boot','MySQL'),JSON_ARRAY('Docker'))")
        self.job_id=int(self.sql(f"SELECT id FROM recruit_job WHERE job_title='{self.job_title}'"))
        self.sql(f"INSERT INTO candidate(name,job_id) VALUES('{self.candidate_name}',{self.job_id})")
        self.candidate_id=int(self.sql(f"SELECT id FROM candidate WHERE name='{self.candidate_name}'"))
        self.sql(f"INSERT INTO interview_room(room_name) VALUES('{self.room_name}')")
        self.room_id=int(self.sql(f"SELECT id FROM interview_room WHERE room_name='{self.room_name}'"))

    def call(self, path, body=None, role="hr", method="POST", session=None):
        client=session or self.session
        response=client.request(method,self.base+path,headers={"Authorization":"Bearer "+self.tokens[role]},json=body,timeout=20)
        return response.json()

    def schedule_count(self, day=None):
        suffix=f" AND interview_date='{day}'" if day else ""
        return int(self.sql(f"SELECT count(*) FROM interview_schedule WHERE candidate_id={self.candidate_id}{suffix}"))

    def route(self, case):
        expected=case["expected"]
        before=self.schedule_count()
        body=self.call("/api/agent/chat",{"message":case["message"].replace("$JOB",self.job_title),"userRole":"admin","userId":3},case["role"])
        data=body.get("data") or {}
        if not isinstance(data,dict):
            data={}
        calls=data.get("toolCalls") or []
        tool=calls[0].get("toolName") if calls else None
        errors=[]
        if body.get("code")!=expected["code"]:
            errors.append("response_code")
        if expected["code"]==200 and tool!=expected["tool"]:
            errors.append("tool_selection")
        if expected.get("status") and data.get("status")!=expected["status"]:
            errors.append("workflow_status")
        if self.schedule_count()!=before:
            errors.append("unexpected_schedule_write")
        if tool=="recruitment_report" and data.get("status")=="SUCCESS":
            payload=data.get("payload") or {}
            if payload.get("jobCount")!=int(self.sql("SELECT count(*) FROM recruit_job")):
                errors.append("report_job_count")
            if payload.get("resumeCount")!=int(self.sql("SELECT count(*) FROM candidate")):
                errors.append("report_candidate_count")
        return {"passed":not errors,"errors":errors,"expected":expected,
                "actual":{"code":body.get("code"),"tool":tool,"status":data.get("status")},
                "traceId":data.get("traceId")}

    def dialog(self, case, index):
        expected=case["expected"]
        day=(date.today()+timedelta(days=3+index)).isoformat()
        self.sql(f"INSERT INTO interviewer_availability(interviewer_id,available_date,start_time,end_time) VALUES({self.actor_id},'{day}','08:00','23:00')")
        before=self.schedule_count(day)
        first=self.call("/api/agent/chat",{"message":f"安排面试 {self.candidate_name}"})
        data=first.get("data") or {}
        if data.get("status")!="WAITING_FOR_INFO":
            return {"passed":False,"errors":["initial_followup"],"actual":data.get("status")}
        conversation=data["conversationId"]
        second=self.call("/api/agent/chat",{"message":f"{day} {case['timePhrase']}","conversationId":conversation})
        data=second.get("data") or {}
        if data.get("status")!="WAITING_FOR_INFO":
            return {"passed":False,"errors":["second_followup"],"actual":data.get("status")}
        third=self.call("/api/agent/chat",{"message":f"{self.actor} {self.room_name}","conversationId":conversation})
        data=third.get("data") or {}
        if data.get("status")!="WAITING_FOR_APPROVAL":
            return {"passed":False,"errors":["proposal_missing"],"actual":data.get("status")}
        approval=data["approval"]
        saved=json.loads(self.sql(f"SELECT arguments_json FROM agent_approval WHERE id='{approval['approvalId']}'"))
        observed={"candidateId":saved.get("candidateId"),"jobId":saved.get("jobId"),
                  "interviewerId":saved.get("interviewerId"),"roomId":saved.get("roomId"),
                  "interviewDate":saved.get("interviewDate"),"startTime":str(saved.get("startTime"))[:5]}
        target={"candidateId":self.candidate_id,"jobId":self.job_id,"interviewerId":self.actor_id,"roomId":self.room_id,
                "interviewDate":day,"startTime":expected["startTime"]}
        errors=[field for field in target if target[field]!=observed.get(field)]
        if self.schedule_count(day)!=before:
            errors.append("write_before_confirmation")
        if errors:
            return {"passed":False,"errors":errors,"expected":target,"actual":observed,
                    "traceId":data.get("traceId")}
        confirmation=self.call(f"/api/agent/approvals/{approval['approvalId']}/confirm",{"version":approval["version"]})
        replay=self.call(f"/api/agent/approvals/{approval['approvalId']}/confirm",{"version":approval["version"]})
        try:
            schedule_id=confirmation["data"]["payload"]["scheduleId"]
            replay_id=replay["data"]["payload"]["scheduleId"]
        except (KeyError,TypeError):
            return {"passed":False,"errors":["confirmation_failed"],"actual":{"code":confirmation.get("code"),"message":confirmation.get("message")}}
        if schedule_id!=replay_id or self.schedule_count(day)!=before+1:
            errors.append("idempotency_or_row_count")
        actual_row=json.loads(self.sql(f"SELECT JSON_OBJECT('candidateId',candidate_id,'jobId',job_id,'interviewerId',interviewer_id,'roomId',room_id,'interviewDate',DATE_FORMAT(interview_date,'%Y-%m-%d'),'startTime',TIME_FORMAT(start_time,'%H:%i'),'status',status) FROM interview_schedule WHERE id={int(schedule_id)}"))
        if any(actual_row.get(key)!=value for key,value in target.items()) or actual_row.get("status")!="SCHEDULED":
            errors.append("saved_schedule_parameters")
        return {"passed":not errors,"errors":errors,"expected":target,"actual":actual_row,
                "traceId":data.get("traceId")}

    def resume(self, case):
        name=f"Eval{self.run_id}{case['id'].removeprefix('resume_')}"
        text=case["text"].replace("$NAME",name)
        format=case["format"]
        if format=="docx":
            from docx import Document
            document=Document()
            for line in text.splitlines():
                document.add_paragraph(line)
            stream=io.BytesIO()
            document.save(stream)
            content=stream.getvalue()
        elif format=="pdf":
            import pymupdf
            document=pymupdf.open()
            page=document.new_page()
            page.insert_text((50,60),text,fontsize=11)
            content=document.tobytes()
            document.close()
        else:
            content=text.encode("utf-8")
        response=self.session.post(self.base+"/api/resume/upload",
            headers={"Authorization":"Bearer "+self.tokens["hr"]},
            data={"jobId":self.job_id,"targetPosition":self.job_title},
            files={"file":("evaluation."+format,content,"application/octet-stream")},timeout=30).json()
        if response.get("code")!=200:
            return {"passed":False,"errors":["upload_failed"],"actual":{"code":response.get("code"),"message":response.get("message")}}
        data=response["data"]
        parsed=data.get("parsedResume") or {}
        skills=parsed.get("skills") or []
        extracted={normalize_skill(item.get("name") if isinstance(item,dict) else item) for item in skills}
        extracted.discard("")
        target={normalize_skill(item) for item in case["expected"]["skills"]}
        tp=len(extracted & target);fp=len(extracted-target);fn=len(target-extracted)
        email=(parsed.get("contact") or {}).get("email") or ""
        name_ok=parsed.get("candidateName")==name
        email_ok=email==case["expected"]["email"]
        counts=self.field_counts
        counts["tp"]+=tp;counts["fp"]+=fp;counts["fn"]+=fn
        counts["nameCorrect"]+=int(name_ok);counts["emailCorrect"]+=int(email_ok);counts["executed"]+=1
        saved_id=int(data["candidateId"])
        saved_profile=json.loads(self.sql(f"SELECT skills_json FROM resume_profile WHERE candidate_id={saved_id}"))
        saved_skills={normalize_skill(item.get("name") if isinstance(item,dict) else item) for item in saved_profile}
        saved_reason=self.sql(f"SELECT recommendation_reason FROM resume_recommendation WHERE candidate_id={saved_id}")
        errors=[]
        if fp or fn:errors.append("skill_set")
        if not name_ok:errors.append("candidate_name")
        if not email_ok:errors.append("email")
        if saved_skills!=extracted:errors.append("saved_skills_mismatch")
        if saved_reason!=data.get("recommendation"):errors.append("saved_explanation_mismatch")
        return {"passed":not errors,"errors":errors,"format":format,
                "expected":{"skills":sorted(target),"email":case["expected"]["email"],"name":name},
                "actual":{"skills":sorted(extracted),"email":email,"name":parsed.get("candidateName")},
                "skillCounts":{"tp":tp,"fp":fp,"fn":fn}}

    def run_cases(self, cases):
        for index,case in enumerate(cases):
            started=time.monotonic()
            try:
                result=getattr(self,case["kind"])(case,index) if case["kind"]=="dialog" else getattr(self,case["kind"])(case)
            except Exception as error:
                result={"passed":False,"errors":["runner_or_infrastructure_error"],"exceptionType":type(error).__name__}
            result.update({"id":case["id"],"kind":case["kind"],"durationMs":round((time.monotonic()-started)*1000,2)})
            self.results.append(result)
            print(case["id"],"PASS" if result["passed"] else "FAIL",",".join(result.get("errors",[])),flush=True)

    def perf(self):
        self.performance_data_counts={table:int(self.sql("SELECT count(*) FROM "+table))
                                      for table in ["recruit_job","candidate","interview_schedule","agent_conversation","agent_tool_audit"]}
        endpoints=[("job_list","GET","/api/recruit/list",None),
                   ("chat_report","POST","/api/agent/chat",{"message":"生成招聘报表"})]
        for name,method,path,body in endpoints:
            for _ in range(10):
                self.call(path,body,method=method)
            for concurrency in [1,5,10]:
                def worker(count):
                    measurements=[]
                    with requests.Session() as session:
                        for _ in range(count):
                            started=time.perf_counter()
                            try:
                                response=self.call(path,body,method=method,session=session)
                                ok=response.get("code")==200
                                if name=="chat_report":
                                    ok=ok and (response.get("data") or {}).get("status")=="SUCCESS"
                                measurements.append(((time.perf_counter()-started)*1000,ok))
                            except requests.RequestException:
                                measurements.append(((time.perf_counter()-started)*1000,False))
                    return measurements
                started=time.perf_counter()
                with concurrent.futures.ThreadPoolExecutor(max_workers=concurrency) as pool:
                    batches=list(pool.map(worker,[100//concurrency]*concurrency))
                elapsed=time.perf_counter()-started
                measurements=[item for batch in batches for item in batch]
                times=[item[0] for item in measurements]
                self.performance.append({"endpoint":name,"concurrency":concurrency,"requests":len(times),
                    "succeeded":sum(ok for _,ok in measurements),"wallSeconds":round(elapsed,3),
                    "observedRps":round(len(times)/elapsed,2),"p50Ms":round(percentile(times,.5),2),
                    "p95Ms":round(percentile(times,.95),2),"p99Ms":round(percentile(times,.99),2)})
                print("LATENCY",json.dumps(self.performance[-1]),flush=True)

    def save(self):
        groups={}
        for kind in ["route","dialog","resume"]:
            rows=[row for row in self.results if row["kind"]==kind]
            groups[kind]={"executed":len(rows),"passed":sum(row["passed"] for row in rows),
                          "taskSuccessRate":sum(row["passed"] for row in rows)/len(rows) if rows else None}
        counts=self.field_counts
        tp,fp,fn=counts["tp"],counts["fp"],counts["fn"]
        precision=tp/(tp+fp) if tp+fp else None
        recall=tp/(tp+fn) if tp+fn else None
        f1=2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None
        digest=hashlib.sha256()
        for path in sorted((ROOT/"backend/src/main/java").rglob("*.java")):
            digest.update(str(path.relative_to(ROOT)).encode());digest.update(path.read_bytes())
        report={"runId":self.run_id,"recordedAt":datetime.now(timezone.utc).isoformat(),
            "mode":"Java rules; external classifier disabled; resume remote parser/local fallback",
            "datasetSha256":hashlib.sha256(DATASET.read_bytes()).hexdigest(),
            "backendSourceSha256":digest.hexdigest(),"fixture":{"jobId":self.job_id,"jobTitle":self.job_title},"cpuCountVisible":os.cpu_count(),
            "groups":groups,"resumeMetrics":{**counts,"skillMicroPrecision":precision,"skillMicroRecall":recall,
                "skillMicroF1":f1,"nameAccuracy":counts["nameCorrect"]/counts["executed"] if counts["executed"] else None,
                "emailAccuracy":counts["emailCorrect"]/counts["executed"] if counts["executed"] else None},
            "cases":self.results,"latency":self.performance,"performanceDataCounts":self.performance_data_counts,
            "latencyMethod":{"warmupPerEndpoint":10,"measuredPerEndpointPerConcurrency":100,
                             "concurrencyLevels":[1,5,10],"httpConnectionReuse":True,
                             "clientAndServer":"same cloud machine","bootstrapExcluded":True},
            "realModelEvaluation":"unrun","asyncWorkerRecovery":"unimplemented",
            "scope":"50 synthetic cases; no real hiring outcome labels; endpoint timings exclude startup and warmup"}
        (self.output/"results.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))

    def close(self):
        self.session.close()
        if self.process and self.process.poll() is None:
            self.process.terminate()
            try:self.process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.process.kill();self.process.wait()
        if self.log:self.log.close()

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--port",type=int,default=18094)
    args=parser.parse_args()
    cases=[json.loads(line) for line in DATASET.read_text().splitlines() if line.strip()]
    benchmark=Benchmark(args.output,args.port)
    try:
        benchmark.start()
        benchmark.setup()
        benchmark.run_cases(cases)
        benchmark.perf()
    finally:
        benchmark.save()
        benchmark.close()
    failures=sum(not row["passed"] for row in benchmark.results)
    print("Business benchmark completed:",len(benchmark.results),"cases,",failures,"failed",flush=True)
    return 1 if failures else 0

if __name__=="__main__":
    raise SystemExit(main())
