"""Reproducible two-JVM cache correctness/fault checks and closed-loop HTTP load.

Requires aiohttp/requests, a disposable initialized MySQL and Redis container,
JAVA_HOME, SPRING_DATASOURCE_*, SPRING_DATA_REDIS_* and CACHE_EVALUATION_DISPOSABLE=true.
No real LLM is involved. Never run against production.
"""
from __future__ import annotations
import argparse
import asyncio
import json
import math
import os
from pathlib import Path
import re
import socket
import subprocess
import time
import uuid
import aiohttp
import requests

ROOT=Path(__file__).resolve().parents[2]
RUN=uuid.uuid4().hex[:10]
OUT=Path(os.environ.get("CACHE_EVALUATION_OUTPUT","/tmp/smarthire-cache-evaluation"))
MYSQL=os.environ.get("CACHE_EVALUATION_MYSQL","smarthire-async-test")
REDIS=os.environ.get("CACHE_EVALUATION_REDIS","smarthire-cache-test")
NAMESPACE="cache-eval-"+RUN
PORTS=[18111,18112]
processes=[]
handles=[]
tokens={}
checks=[]
measurements=[]
endpoints={"dashboard":"/api/dashboard/recruitment","jobs":"/api/recruit/list"}
fixture_job=None


def sql(statement):
    return subprocess.run(["docker","--host=unix:///var/run/docker.sock","exec","-i",MYSQL,"sh","-c",
        'MYSQL_PWD="$MYSQL_PASSWORD" mysql --default-character-set=utf8mb4 --raw -u"$MYSQL_USER" -N -B hr_agent'],
        input=statement,text=True,capture_output=True,check=True).stdout.strip()


def redis(*args):
    return subprocess.run(["docker","--host=unix:///var/run/docker.sock","exec",REDIS,"sh","-c",
        'REDISCLI_AUTH="$REDIS_PASSWORD" redis-cli --raw "$@"',"_",*map(str,args)],
        text=True,capture_output=True,check=True).stdout.strip()


def key(region,part): return NAMESPACE+":{"+region+"}:"+part


def start(enabled):
    for index,port in enumerate(PORTS):
        with socket.socket() as probe:
            if probe.connect_ex(("127.0.0.1",port))==0: raise RuntimeError("Evaluation port already in use")
        log=(OUT/f"{'on' if enabled else 'off'}-{index}.log").open("a");handles.append(log)
        env=dict(os.environ,SERVER_PORT=str(port),SERVER_ADDRESS="127.0.0.1")
        args=[str(Path(os.environ["JAVA_HOME"])/"bin/java"),"-Xmx256m","-XX:ActiveProcessorCount=2","-jar",
            str(ROOT/"backend/target/hr-agent-backend-0.0.1-SNAPSHOT.jar"),
            "--resume.tasks.worker-enabled=false","--recruitment.cache.enabled="+str(enabled).lower(),
            "--recruitment.cache.namespace="+NAMESPACE,"--recruitment.cache.ttl-seconds=60",
            "--recruitment.cache.max-db-loads=32","--server.tomcat.threads.max=32",
            "--spring.datasource.hikari.maximum-pool-size=32"]
        process=subprocess.Popen(args,cwd=ROOT,env=env,stdout=log,stderr=log);processes.append(process)
        deadline=time.monotonic()+90
        while time.monotonic()<deadline:
            try:
                if requests.get(f"http://127.0.0.1:{port}/v3/api-docs",timeout=1).ok:break
            except requests.RequestException:pass
            if process.poll() is not None:raise RuntimeError("Backend startup failed; inspect local evaluation log")
            time.sleep(.2)
        else:raise TimeoutError("Backend startup deadline")


def stop():
    for process in processes:
        if process.poll() is None:process.terminate()
    for process in processes:
        try:process.wait(10)
        except subprocess.TimeoutExpired:process.kill();process.wait()
    processes.clear()


def call(index,path,role="hr",method="GET",**kwargs):
    response=requests.request(method,f"http://127.0.0.1:{PORTS[index]}{path}",timeout=15,
        headers={"Authorization":"Bearer "+tokens.get(role,"")},**kwargs)
    return response.status_code,response.json()


def login():
    section=(ROOT/"README.md").read_text().split("#### 1. 用户登录",1)[1].split("#### 2.",1)[0]
    password=re.search(r'"password"\s*:\s*"([^"]+)"',section).group(1)
    for role in ["hr","admin","employee"]:
        status,body=call(0,"/api/user/login",method="POST",json={"username":role,"password":password})
        assert status==200 and body["code"]==200
        tokens[role]=body["data"]["token"]


def metrics():
    totals={region:{} for region in endpoints}
    for index in range(2):
        _,body=call(index,"/api/system/recruitment-cache",role="admin")
        for region in endpoints:
            for k,v in body["data"][region].items():totals[region][k]=totals[region].get(k,0)+v
    return totals


def delta(before,after,region): return {k:v-before[region][k] for k,v in after[region].items()}


def expected_dashboard():
    counts=[int(v) for v in sql("SELECT (SELECT COUNT(*) FROM recruit_job),(SELECT COUNT(*) FROM candidate),(SELECT COUNT(*) FROM interview_schedule);").split("\t")]
    rows=[line.split("\t") for line in sql("SELECT final_score,screening_status FROM resume_score;").splitlines()]
    scores=[float(row[0]) for row in rows]
    return dict(jobCount=counts[0],candidateCount=counts[1],interviewCount=counts[2],
        recommendedCount=sum(row[1]=="RECOMMENDED" for row in rows),
        pendingReviewCount=sum(row[1]=="PENDING_REVIEW" for row in rows),
        notRecommendedCount=sum(row[1]=="NOT_RECOMMENDED" for row in rows),
        averageScore=math.floor(sum(scores)/len(scores)*10+.5)/10 if scores else 0,
        scoreDistribution=dict(high=sum(v>=80 for v in scores),middle=sum(60<=v<80 for v in scores),low=sum(v<60 for v in scores)))


def check(name,action):
    begun=time.monotonic()
    try:
        detail=action() or {};checks.append(dict(name=name,passed=True,durationMs=round((time.monotonic()-begun)*1000,2),**detail))
    except Exception as error:
        checks.append(dict(name=name,passed=False,failureType=type(error).__name__));raise
    print(name+": passed",flush=True)


async def traffic(region,concurrency,total,expected,seconds=0):
    durations=[];success=[];statuses={};body_errors=0;counter=0
    timeout=aiohttp.ClientTimeout(total=15)
    connector=aiohttp.TCPConnector(limit=concurrency,limit_per_host=concurrency)
    async with aiohttp.ClientSession(timeout=timeout,connector=connector,
            headers={"Authorization":"Bearer "+tokens["hr"]}) as session:
        deadline=time.perf_counter()+seconds if seconds else None
        async def worker():
            nonlocal counter,body_errors
            while (time.perf_counter()<deadline if deadline else counter<total):
                n=counter;counter+=1;begun=time.perf_counter();status="transportError"
                try:
                    async with session.get(f"http://127.0.0.1:{PORTS[n%2]}"+endpoints[region]) as response:
                        raw=await response.read();elapsed=(time.perf_counter()-begun)*1000
                        status=str(response.status);payload=json.loads(raw)
                        if response.status==200 and payload.get("code")==200:
                            if payload.get("data")==expected:success.append(elapsed)
                            else:body_errors+=1
                except (aiohttp.ClientError,asyncio.TimeoutError):elapsed=(time.perf_counter()-begun)*1000
                durations.append(elapsed);statuses[status]=statuses.get(status,0)+1
        begun=time.perf_counter();await asyncio.gather(*(worker() for _ in range(concurrency)));wall=time.perf_counter()-begun
    def percentile(values,p):
        ordered=sorted(values);return round(ordered[max(0,math.ceil(len(ordered)*p)-1)],2) if ordered else None
    return dict(concurrency=concurrency,requests=len(durations),successful=len(success),bodyErrors=body_errors,statuses=statuses,
        elapsedSeconds=round(wall,3),successfulRps=round(len(success)/wall,2),p50Ms=percentile(durations,.5),
        p95Ms=percentile(durations,.95),successfulP95Ms=percentile(success,.95),maxMs=round(max(durations),2))


def seed(count):
    global fixture_job
    sql(f"INSERT INTO recruit_job(job_title,job_description,required_skills,preferred_skills) VALUES('cache-fixture-{RUN}','Java backend','[\"Java\"]','[]');")
    fixture_job=int(sql(f"SELECT id FROM recruit_job WHERE job_title='cache-fixture-{RUN}';"))
    # Small JD list, larger aggregate data set; all records are synthetic.
    jobs=",".join(f"('cache-job-{RUN}-{n}','Java backend position {n}','[\"Java\",\"MySQL\"]','[\"Docker\"]')" for n in range(99))
    sql("INSERT INTO recruit_job(job_title,job_description,required_skills,preferred_skills) VALUES"+jobs+";")
    for offset in range(0,count,1000):
        values=",".join(f"({fixture_job},'cache-{RUN}-{n}')" for n in range(offset,min(offset+1000,count)))
        sql("INSERT INTO candidate(job_id,name) VALUES"+values+";")
    sql(f"INSERT INTO resume_score(candidate_id,job_id,final_score,screening_status) SELECT id,job_id,MOD(id,101),CASE WHEN MOD(id,101)>=80 THEN 'RECOMMENDED' WHEN MOD(id,101)>=60 THEN 'PENDING_REVIEW' ELSE 'NOT_RECOMMENDED' END FROM candidate WHERE job_id={fixture_job};")


def correctness(expected):
    def independent():
        assert expected["dashboard"]==expected_dashboard()
        assert len(expected["jobs"])==int(sql("SELECT COUNT(*) FROM recruit_job;"))
    check("cached dashboard matches independently recomputed MySQL facts",independent)

    # Load and correctness phases are separate. Recover any short circuit first
    # so a healthy-Redis single-rebuild assertion cannot measure local fallback.
    time.sleep(2.1)
    for index in range(2):call(index,endpoints["dashboard"])

    def cold_burst():
        redis("DEL",key("dashboard","data"));before=metrics()
        result=asyncio.run(traffic("dashboard",100,100,expected["dashboard"]));after=metrics()
        loads=delta(before,after,"dashboard")["dbLoads"]
        assert result["successful"]==100 and loads==1,(result,loads)
        return dict(requests=100,dbLoads=loads)
    check("two JVMs coalesce a 100-client cold burst",cold_burst)

    def expiry():
        redis("PEXPIRE",key("dashboard","data"),1);time.sleep(.02);before=metrics()
        result=asyncio.run(traffic("dashboard",100,100,expected["dashboard"]));after=metrics()
        loads=delta(before,after,"dashboard")["dbLoads"]
        assert result["successful"]==100 and loads==1
        return dict(requests=100,dbLoads=loads)
    check("expired hotspot is rebuilt once across JVMs",expiry)

    def authorization():
        before=metrics()
        for region in endpoints:
            assert call(0,endpoints[region],role="employee")[0]==403
            assert call(1,endpoints[region],role="anonymous")[0]==401
        assert call(0,"/api/system/recruitment-cache",role="hr")[0]==403
        after=metrics();assert all(delta(before,after,r)["dbLoads"]==0 for r in endpoints)
        return dict(blockedRequests=5)
    check("warm cache preserves authentication and role checks",authorization)

    def write_invalidation():
        title="cache-created-"+RUN
        status,body=call(0,"/api/recruit/create",method="POST",json=dict(jobTitle=title,jobDescription="Java",requiredSkills="[]",preferredSkills="[]"))
        assert status==200 and body["code"]==200
        created=body["data"]["id"]
        _,jobs=call(1,endpoints["jobs"]);assert any(job["id"]==created for job in jobs["data"])
        _,dash=call(1,endpoints["dashboard"]);assert dash["data"]["jobCount"]==expected["dashboard"]["jobCount"]+1
        _,body=call(0,f"/api/recruit/{created}",method="PUT",json=dict(jobTitle=title+"-updated",jobDescription="Updated Java"))
        assert body["code"]==200
        _,jobs=call(1,endpoints["jobs"]);assert next(job for job in jobs["data"] if job["id"]==created)["jobTitle"]==title+"-updated"
        status,body=call(0,"/api/candidate/create",method="POST",json=dict(jobId=created,name="cache-candidate-"+RUN,rawResumeText="Java"))
        assert status==200 and body["code"]==200
        _,dash=call(1,endpoints["dashboard"]);assert dash["data"]["candidateCount"]==expected["dashboard"]["candidateCount"]+1
        return dict(committedWrites=3)
    check("committed JD and candidate writes invalidate the other JVM cache",write_invalidation)

    def bounded_wait():
        redis("DEL",key("dashboard","data"));redis("SET",key("dashboard","lock"),"evaluation-owner","PX",5000)
        before=metrics();begun=time.monotonic();status,body=call(0,endpoints["dashboard"]);elapsed=(time.monotonic()-begun)*1000
        assert status==503 and body["code"]==503
        assert delta(before,metrics(),"dashboard")["dbLoads"]==0
        assert redis("GET",key("dashboard","lock"))=="evaluation-owner"
        redis("DEL",key("dashboard","lock"))
        return dict(status=status,waitMs=round(elapsed,2),dbLoads=0)
    check("busy rebuild returns bounded 503 without database stampede",bounded_wait)

    def outage():
        current=expected_dashboard()
        subprocess.run(["docker","--host=unix:///var/run/docker.sock","stop",REDIS],check=True,capture_output=True)
        try:
            before=metrics();result=asyncio.run(traffic("dashboard",100,200,current));after=metrics()
            loads=delta(before,after,"dashboard")["dbLoads"]
            assert result["successful"]==200 and loads<=4,(result,loads)
            assert delta(before,after,"dashboard")["redisErrors"]>0
            return dict(requests=200,dbLoads=loads,p95Ms=result["p95Ms"])
        finally:
            subprocess.run(["docker","--host=unix:///var/run/docker.sock","start",REDIS],check=True,capture_output=True)
    check("Redis outage uses coalesced bounded database fallback",outage)

    def recovery():
        deadline=time.monotonic()+6
        while time.monotonic()<deadline:
            try:
                if redis("PING")=="PONG":break
            except subprocess.CalledProcessError:pass
            time.sleep(.1)
        begun=time.monotonic();deadline=begun+12
        while time.monotonic()<deadline:
            _,body=call(1,endpoints["dashboard"]);assert body["data"]==expected_dashboard()
            if int(redis("PTTL",key("dashboard","data")))>0:
                return dict(reconnectObservedMs=round((time.monotonic()-begun)*1000,2))
            time.sleep(.25)
        raise TimeoutError("Redis shared cache did not recover")
    check("Redis reconnect resumes shared cache reads",recovery)


def main():
    parser=argparse.ArgumentParser();parser.add_argument("--rows",type=int,default=20000)
    parser.add_argument("--requests",type=int,default=2000);parser.add_argument("--concurrency",default="1,20,50,100")
    parser.add_argument("--seconds",type=float,default=0,help="Closed-loop send window per group; zero uses fixed request count")
    args=parser.parse_args()
    if os.environ.get("CACHE_EVALUATION_DISPOSABLE")!="true":raise SystemExit("Use only a disposable test MySQL and Redis")
    if args.rows<100 or args.requests<100:raise SystemExit("Insufficient fixture or request count")
    OUT.mkdir(parents=True,exist_ok=True)
    try:
        seed(args.rows)
        expected={}
        for enabled in [False,True]:
            start(enabled);login()
            for region,path in endpoints.items():
                _,body=call(0,path);assert body["code"]==200
                if not enabled:expected[region]=body["data"]
                else:assert body["data"]==expected[region]
                assert region!="dashboard" or body["data"]==expected_dashboard()
                for _ in range(50):call(_%2,path)
                for concurrency in map(int,args.concurrency.split(",")):
                    before=metrics();result=asyncio.run(traffic(region,concurrency,args.requests,expected[region],args.seconds));after=metrics()
                    result.update(region=region,cacheEnabled=enabled,cacheMetrics=delta(before,after,region))
                    measurements.append(result)
                    assert result["successful"]==result["requests"] and result["requests"]>0,result
                    print(f"cache={enabled} {region} c={concurrency}: {result['successfulRps']} RPS, P95 {result['p95Ms']} ms, dbLoads {result['cacheMetrics']['dbLoads']}",flush=True)
            if enabled:correctness(expected)
            stop()
    finally:
        stop()
        try:
            if fixture_job is not None:
                sql(f"DELETE c FROM candidate c JOIN recruit_job j ON j.id=c.job_id WHERE j.job_title LIKE 'cache-%{RUN}%'; DELETE FROM recruit_job WHERE job_title LIKE 'cache-%{RUN}%';")
            for region in endpoints:
                for part in ["epoch","data","lock"]:redis("DEL",key(region,part))
        finally:
            report=dict(runId=RUN,generatedAtUtc=time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),
                scope="closed-loop HTTP clients, two real JVMs, shared MySQL and Redis, same host; no real LLM",
                fixtureCandidates=args.rows,fixtureScores=args.rows,fixtureJobs=100,heapMbPerJvm=256,
                activeProcessorsPerJvm=2,tomcatThreadsPerJvm=32,dbLoadLimitPerJvm=32,ttlSeconds=60,
                redisTimeoutMillis=250,sendWindowSeconds=args.seconds,
                checks=checks,measurements=measurements,totalChecks=len(checks),passedChecks=sum(c["passed"] for c in checks))
            (OUT/"results.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
            for handle in handles:handle.close()


if __name__=="__main__":main()
