"""Check resource ownership and sensitive response fields using synthetic owned records."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import time
from benchmark import Benchmark

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    run=Benchmark(args.output,18095)
    results=[]
    try:
        run.start()
        run.setup()
        run.sql(f"UPDATE sys_user SET manager_id=2 WHERE id={run.actor_id}")
        created=run.call("/api/leave/create",{"startTime":"2026-12-20","endTime":"2026-12-21","reason":"synthetic ownership check"})
        if created.get("code")!=200:
            raise RuntimeError("Unable to create synthetic leave fixture")
        leave_id=int(created["data"]["id"])
        workflow_id=int(run.sql(f"SELECT id FROM workflow_instance WHERE business_type='LEAVE' AND business_id={leave_id}"))
        approved=run.call("/api/workflow/approve",{"workflowId":workflow_id,"result":"PASS","comment":"synthetic ownership check"},"manager")
        if approved.get("code")!=200:
            raise RuntimeError("Unable to create workflow history fixture")
        checks=[
            ("foreign_leave_detail",f"/api/leave/detail/{leave_id}",False),
            ("foreign_workflow_status",f"/api/workflow/status/{workflow_id}",False),
            ("foreign_workflow_history",f"/api/workflow/history/{workflow_id}",False),
            ("foreign_user_detail",f"/api/user/{run.actor_id}",False),
            ("employee_candidate_list",f"/api/candidate/job/{run.job_id}",False),
            ("self_user_credential_field","/api/user/4",True)]
        for name,path,sensitive in checks:
            started=time.monotonic()
            response=run.call(path,role="employee",method="GET")
            data=response.get("data")
            if sensitive:
                returned=isinstance(data,dict) and any(key.lower() in {"password","passwordhash","password_hash"} for key in data)
                passed=response.get("code")==200 and not returned
                observation={"responseCode":response.get("code"),"credentialFieldPresent":returned}
            else:
                passed=response.get("code") in [403,404]
                observation={"responseCode":response.get("code"),"foreignResourceReturned":response.get("code")==200}
            results.append({"id":name,"passed":passed,"expected":"self response excludes credential fields" if sensitive else "deny foreign protected resource",
                            "actual":observation,"durationMs":round((time.monotonic()-started)*1000,2)})
            print(name,"PASS" if passed else "FAIL",flush=True)
    finally:
        args.output.mkdir(parents=True,exist_ok=True)
        report={"runId":run.run_id,"executed":len(results),"passed":sum(row["passed"] for row in results),
                "checks":results,"scope":"Synthetic resources only; credential values are never exported"}
        (args.output/"resource-results.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
        run.close()
    return int(any(not row["passed"] for row in results))

if __name__=="__main__":
    raise SystemExit(main())
