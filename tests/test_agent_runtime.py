import time
from workspace.agent_runtime import AgentSupervisor, DurableAgentQueue

def test_queue_persists_and_completes(tmp_path):
    q=DurableAgentQueue(tmp_path/"jobs.db"); job=q.enqueue("researcher","inspect")
    claimed=q.claim()
    assert claimed["id"]==job["id"] and claimed["status"]=="running"
    assert q.claim() is None
    q.complete(job["id"],{"status":"completed_local_analysis"})
    assert q.get(job["id"])["status"]=="succeeded"

def test_running_jobs_recover_after_restart(tmp_path):
    path=tmp_path/"jobs.db"; q=DurableAgentQueue(path); job=q.enqueue("auditor","check"); q.claim()
    restarted=DurableAgentQueue(path)
    assert restarted.get(job["id"])["status"]=="queued"
    assert restarted.claim()["id"]==job["id"]

def test_supervisor_executes_queued_job(tmp_path):
    q=DurableAgentQueue(tmp_path/"jobs.db"); job=q.enqueue("reviewer","review")
    worker=AgentSupervisor(q,lambda a,t,s:{"agent_id":a,"task":t,"status":"completed_local_analysis"},.1)
    worker.start()
    try:
        deadline=time.time()+3
        while time.time()<deadline and q.get(job["id"])["status"]!="succeeded":time.sleep(.02)
        assert q.get(job["id"])["status"]=="succeeded" and worker.processed==1
    finally: worker.stop()

def test_retry_limit_is_enforced(tmp_path):
    q=DurableAgentQueue(tmp_path/"jobs.db",max_attempts=2); job=q.enqueue("bad","fail")
    q.claim(); assert q.fail(job["id"],"temporary")["status"]=="queued"
    q.claim(); assert q.fail(job["id"],"permanent")["status"]=="failed"
