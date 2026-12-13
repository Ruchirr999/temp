"""Opt-in real lecture benchmark. Dry-run lists cases; no paid fallback.
Manual evaluation is mandatory: structural coverage is not source recall.
"""
import argparse
import json
import sys
from pathlib import Path
from dotenv import load_dotenv
from .runtime import save
from .segmented import run_segmented
from .validation import normalize_youtube, content_hash
from .input_gate import fetch_youtube_duration

def main():
    root = Path(__file__).resolve().parents[1]
    load_dotenv(root/".env")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, default=root/"benchmarks/lectures.json")
    parser.add_argument("--output", type=Path, default=Path("runs/benchmark"))
    parser.add_argument("--case", action="append", help="Limit to specified case IDs; repeat as needed")
    parser.add_argument("--execute", action="store_true", help="Explicitly enable real API consumption")
    parser.add_argument("--model", default=None)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    cases = json.loads(args.cases.read_text())
    for c in cases:
        normalize_youtube(c["url"])
        if not c["id"].replace("-","").isalnum():
            raise ValueError("Invalid case ID")
    if len({c["id"] for c in cases}) != len(cases):
        raise ValueError("Duplicate case ID")
    selected = [c for c in cases if not args.case or c["id"] in args.case]
    for c in selected:
        print(f"{c['id']}: {c['title']} — {c['url']}")
    if not args.execute:
        print("Dry run; zero Gemini calls. Add --execute to run selected cases.")
        return 0
    if not selected:
        parser.error("No matching benchmark cases")
    args.output.mkdir(parents=True, exist_ok=True)
    report_path = args.output/"benchmark-report.json"
    previous = json.loads(report_path.read_text()).get("outcomes", []) if report_path.exists() else []
    # Accumulate results across small, quota-friendly runs instead of overwriting the cohort.
    expected = {c["id"]: c["url"] for c in cases}
    outcomes = {r["case"]:r for r in previous if expected.get(r.get("case"))==r.get("url")}
    for case in selected:
        run = args.output/case["id"]
        manifest_path = run/"manifest.json"
        outcome = {"case": case["id"], "url":case["url"], "human_checks":case["checks"], "human_review":"pending"}
        try:
            old=json.loads(manifest_path.read_text())["config"] if manifest_path.exists() else {}
            duration=old.get("duration_seconds") or case.get("duration_seconds") or fetch_youtube_duration(case["url"])
            if not duration:
                raise ValueError("Duration unknown; specify verified duration_seconds in case manifest")
            run_segmented(case["url"],duration,model=args.model or old.get("model"),
                          language=case.get("language","English"),resume=run,workers=args.workers)
            result=json.loads((run/"result.json").read_text())
            outcome.update(status=result["status"],metrics=result["metrics"],execution_completed=True,
                           result_hash=content_hash(result),generation_models=result.get("source",{}).get("generation_models",[]))
        except Exception as exc:
            outcome.update(status="failed",execution_completed=False,error=type(exc).__name__)
        outcomes[case["id"]]=outcome
        assessed=[outcomes[c["id"]] for c in cases if c["id"] in outcomes]
        save(report_path,{"outcomes":assessed,"expected_cases":list(expected),
            "execution_success_rate":sum(r["execution_completed"] for r in assessed)/len(cases),
            "source_quality":"not_measured_until_human_review",
            "manual_rubric":{"concept_recall":"covered required teaching points / reference points",
                            "equation_accuracy":"correct equations / reference equations",
                            "timestamp_accuracy":"within 15 seconds / sampled citations",
                            "diagram_accuracy":"correct topology and labels / sampled diagrams",
                            "pedagogy":"human 1–5 rating"}})
    return 0 if all(outcomes[c["id"]]["execution_completed"] for c in selected) else 1
if __name__=="__main__":
    raise SystemExit(main())
