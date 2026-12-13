"""Evaluate Phase 1 acceptance using real benchmark outputs and independent human reviews."""
import argparse
import json
from pathlib import Path
from .runtime import save
from .validation import content_hash

ROOT = Path(__file__).resolve().parents[1]
REQUIRED_LONG_CASES = {"circuits-1", "circuits-2", "linear-equations"}
THRESHOLDS = {"concept_recall": .95, "equation_accuracy": .95, "timestamp_accuracy": .95,
              "diagram_accuracy": .90, "block_relevance": .90}

def evaluate(cases, report, reviews, result_root=None):
    expected = {c["id"]: c["url"] for c in cases}
    outcomes = {r["case"]:r for r in report.get("outcomes",[]) if r.get("case") in expected}
    reviewed = reviews.get("cases", {})
    passed_runs = set()
    review_count = 0
    totals = {key:[0,0] for key in THRESHOLDS}
    failures = []
    for case,url in expected.items():
        outcome = outcomes.get(case)
        if not outcome or outcome.get("url")!=url:
            failures.append(f"{case}: real benchmark not run")
            continue
        if not outcome.get("execution_completed"):
            continue
        # A demo or stale/mismatched local artifact is not a real completed case.
        if outcome.get("status") not in {"needs_review","draft_ready_for_human_review"} or not outcome.get("result_hash"):
            failures.append(f"{case}: invalid real benchmark artifact")
            continue
        if result_root is not None:
            try:
                artifact=json.loads((Path(result_root)/case/"result.json").read_text())
                if content_hash(artifact)!=outcome["result_hash"] or artifact.get("status")!=outcome["status"]:
                    raise ValueError("artifact differs")
            except (OSError, ValueError, KeyError):
                failures.append(f"{case}: missing or changed result artifact")
                continue
        passed_runs.add(case)
        metrics = outcome.get("metrics", {})
        counts = [metrics.get(k) for k in ("evidence_count","covered_evidence_count","excluded_evidence_count")]
        if not all(type(n)==int and n>=0 for n in counts) or not counts[0] or counts[1]+counts[2]!=counts[0]:
            failures.append(f"{case}: incomplete evidence accounting")
        if metrics.get("blocking_issues")!=0 or metrics.get("pending_diagrams")!=0:
            failures.append(f"{case}: unresolved blocking issue or pending diagram")
        review = reviewed.get(case, {})
        if review.get("result_hash")!=outcome["result_hash"] or not review.get("reviewer") or not review.get("reference_outline"):
            failures.append(f"{case}: independent review missing or stale")
            continue
        per_case_ok=True
        for key in THRESHOLDS:
            value=review.get(key,{})
            correct,total=value.get("correct"),value.get("total")
            if not (type(correct)==type(total)==int and 0<=correct<=total and
                    (total>0 or (key in {"equation_accuracy","diagram_accuracy"} and value.get("not_applicable_reason")))):
                failures.append(f"{case}: invalid or missing {key} sample")
                per_case_ok=False
                continue
            totals[key][0]+=correct;totals[key][1]+=total
        if type(review.get("pedagogy")) not in (int,float) or not 4<=review["pedagogy"]<=5:
            failures.append(f"{case}: pedagogy below 4/5 or not reviewed")
            per_case_ok=False
        if review.get("serious_hallucinations")!=0 or review.get("silent_content_loss")!=0:
            failures.append(f"{case}: serious hallucination or silent loss unresolved")
            per_case_ok=False
        if per_case_ok:review_count+=1
    total_cases=len(expected)
    if not total_cases or len(passed_runs)/total_cases<.90:
        failures.append("Fewer than 90% of the full benchmark cohort completed")
    if not REQUIRED_LONG_CASES.issubset(passed_runs):
        failures.append("Required full university lectures have not all completed")
    scores={key: round(correct/total,4) if total else None for key,(correct,total) in totals.items()}
    for key,(correct,total) in totals.items():
        if not total or correct/total<THRESHOLDS[key]:
            failures.append(f"{key}: target not measured or not met")
    operations=reviews.get("operations",{})
    if not all(operations.get(k) is True for k in ("resume_verified","cost_and_quota_reviewed","latency_reviewed","no_unapproved_billing")):
        failures.append("Operational acceptance review incomplete")
    return {"status":"passed" if not failures else "in_progress","expected_cases":total_cases,
            "completed_cases":len(passed_runs),"reviewed_cases":review_count,
            "scores":scores,"thresholds":THRESHOLDS,"remaining":failures,
            "next_phase":"Phase 2 — interactive academic blocks"}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cases",type=Path,default=ROOT/"benchmarks/lectures.json")
    p.add_argument("--report",type=Path,default=Path("runs/benchmark/benchmark-report.json"))
    p.add_argument("--reviews",type=Path,default=Path("runs/benchmark/human-reviews.json"))
    p.add_argument("--publish-status",action="store_true",help="Write summary only to benchmarks/phase1-status.json; commit explicitly after review")
    args=p.parse_args()
    read=lambda path,default:json.loads(path.read_text()) if path.exists() else default
    result=evaluate(read(args.cases,[]),read(args.report,{}),read(args.reviews,{}),args.report.parent)
    print(json.dumps(result,indent=2))
    if args.publish_status:
        save(ROOT/"benchmarks/phase1-status.json",result)
    return 0 if result["status"]=="passed" else 1

if __name__=="__main__":
    raise SystemExit(main())
