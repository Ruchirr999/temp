import json
from copy import deepcopy
from lecture_planner.phase1_gate import evaluate, THRESHOLDS, ROOT
from lecture_planner.validation import content_hash
from lecture_planner import benchmark

def examples(tmp_path):
    cases=json.loads((ROOT/"benchmarks/lectures.json").read_text())
    outcomes=[]; reviews={"cases":{},"operations":dict(resume_verified=True,cost_and_quota_reviewed=True,latency_reviewed=True,no_unapproved_billing=True)}
    for case in cases:
        artifact={"status":"needs_review","source":{"url":case["url"]}}
        path=tmp_path/case["id"];path.mkdir()
        (path/"result.json").write_text(json.dumps(artifact))
        h=content_hash(artifact)
        outcomes.append(dict(case=case["id"],url=case["url"],status="needs_review",execution_completed=True,result_hash=h,
            metrics=dict(evidence_count=10,covered_evidence_count=9,excluded_evidence_count=1,blocking_issues=0,pending_diagrams=0)))
        reviews["cases"][case["id"]]=dict(result_hash=h,reviewer="Independent reviewer",reference_outline="reference.md",
            pedagogy=4,serious_hallucinations=0,silent_content_loss=0,**{key:{"correct":20,"total":20} for key in THRESHOLDS})
    return cases,{"outcomes":outcomes},reviews

def test_phase1_gate_requires_real_runs_and_independent_review(tmp_path):
    cases,report,reviews=examples(tmp_path)
    assert evaluate(cases,{},reviews,tmp_path)["status"]=="in_progress"
    assert evaluate(cases,report,{},tmp_path)["status"]=="in_progress"
    assert evaluate(cases,report,reviews,tmp_path)["status"]=="passed"
    stale=deepcopy(reviews);stale["cases"]["vectors"]["result_hash"]="old"
    assert evaluate(cases,report,stale,tmp_path)["status"]=="in_progress"
    bad=deepcopy(report);bad["outcomes"][0]["status"]="demo"
    assert evaluate(cases,bad,reviews,tmp_path)["status"]=="in_progress"
    bad=deepcopy(reviews);bad["cases"]["vectors"]["serious_hallucinations"]=1
    assert evaluate(cases,report,bad,tmp_path)["status"]=="in_progress"
    bad=deepcopy(report);next(x for x in bad["outcomes"] if x["case"]=="circuits-1")["execution_completed"]=False
    assert evaluate(cases,bad,reviews,tmp_path)["status"]=="in_progress"
    (tmp_path/"vectors"/"result.json").write_text("{}")
    assert evaluate(cases,report,reviews,tmp_path)["status"]=="in_progress"

def test_benchmark_accumulates_cases(monkeypatch,tmp_path):
    def fake_run(url,duration,**kwargs):
        run=kwargs["resume"];run.mkdir(parents=True,exist_ok=True)
        (run/"result.json").write_text(json.dumps({"status":"needs_review","metrics":{},"source":{"generation_models":["mock"]}}))
        return 0
    monkeypatch.setattr(benchmark,"run_segmented",fake_run)
    monkeypatch.setattr(benchmark,"fetch_youtube_duration",lambda url:60)
    base=["benchmark","--execute","--output",str(tmp_path)]
    monkeypatch.setattr("sys.argv",base+["--case","vectors"])
    assert benchmark.main()==0
    monkeypatch.setattr("sys.argv",base+["--case","calculus"])
    assert benchmark.main()==0
    report=json.loads((tmp_path/"benchmark-report.json").read_text())
    assert {r["case"] for r in report["outcomes"]}=={"vectors","calculus"}
    assert report["execution_success_rate"]==.2
    assert all(r["result_hash"] for r in report["outcomes"])
