"""Offline diagnostic probes, not acceptance tests. Run from the repository root:
PYTHONPATH=. python tests/architecture_audit_probes.py

True means the named defect was observed. Fixtures are synthetic; no live API,
real notebook, credentials or cloud connection is used.
"""
from copy import deepcopy
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

from lecture_planner.accounts import Account
from lecture_planner.runtime import save
from lecture_planner.server import JobManager, _read_result, answer_query
from test_imports import execute
from test_server import server_ctx, _dispatch

RUN = "/api/runs/legacy-run-1"


def board_probe(root):
    handler, runs = server_ctx.__wrapped__(root)
    def call(method, path, body=None):
        status, _, data = _dispatch(handler, method, path, body)
        return status, data

    def edit(title, revision):
        return call("PATCH", RUN + "/blocks/b1",
                    {"title": title, "expected_revision": revision})

    def board(action, **kwargs):
        _, data = call("GET", RUN)
        return call("POST", "/api/board", dict(
            action=action, run_id="legacy-run-1",
            version=data.get("board_version", 0), **kwargs))

    assert edit("First edit", 1)[0] == 200
    assert board("undo")[0] == 200
    assert edit("Different second edit", 1)[0] == 200
    status, _ = edit("Stale edit prepared against first title", 2)
    yield "undo_revision_reuse_accepts_stale_edit", status == 200

    stroke = dict(id="same-stroke", color="#123456", width=2,
                  tool="pen", points=[[0, 0], [1, 1]])
    assert board("ink", stroke=stroke)[0] == 200
    status, _ = board("ink", stroke=stroke)
    _, data = call("GET", RUN)
    yield "duplicate_stroke_id", status == 200 and len(
        [s for s in data["board"]["ink"] if s["id"] == stroke["id"]]) == 2
    status, _ = board("layout", id="missing", bounds=dict(x=1, y=1, width=300, height=300))
    yield "unknown_layout_target_accepted", status == 200

    folder = runs / "legacy-run-1"
    generated = json.loads((folder / "result.json").read_text())
    generated["diagram_assets"][0]["status"] = "new-result-marker"
    save(folder / "result.json", generated)
    yield "edited_overlay_hides_new_generated_asset", (
        _read_result(folder)["diagram_assets"][0]["status"] != "new-result-marker")

    captured = {}
    class Fake:
        def __init__(self, *_):
            pass
        def generate(self, prompt, schema, **kwargs):
            captured.update(json.loads(prompt.split(
                "The current student question is the request to answer. ", 1)[1]))
            return schema(sections=[dict(heading="Mock", points=["Mock"],
                        block_ids=[], supplementary=True)])
        def close(self):
            pass

    with patch.dict(os.environ, {"GEMINI_API_KEY": "synthetic-not-a-key"}), patch(
            "lecture_planner.provider.Gemini", Fake):
        reply = answer_query(_read_result(folder), folder.name, "Quiz me",
                             selected_block_ids=["nonexistent"], use_llm=True)
    yield "stale_selection_sends_unselected_context", bool(
        reply.get("used_llm") and captured.get("notes"))

    manager = JobManager(runs)
    manager._jobs["synthetic"] = {"run_id": folder.name, "status": "running"}
    yield "job_identity_lost_on_manager_restart", (
        manager.get("synthetic") is not None and JobManager(runs).get("synthetic") is None)


def import_cloud_probe(root):
    doc = execute(root, "import", items=[dict(kind="text", text="Synthetic example.")])
    payload = {k: doc[k] for k in ("draft", "version", "outline")}
    result = execute(root, "generate", **payload, book="Synthetic", approved=True)
    original = json.loads((root / result["ids"][0] / "result.json").read_text())
    yield "import_completes_without_authored_prose", (
        original["metrics"]["total_elements"] > 0 and
        original["metrics"]["authored_elements"] == 0 and
        json.loads((root / result["ids"][0] / "manifest.json").read_text())["execution_completed"])

    # Deterministic race interleaving: client reads v1, restore installs v2,
    # stale client writes its v1-based change. The fake REST API enforces CAS.
    rid = str(uuid4())
    folder = root / rid
    save(folder / "result.json", original)
    save(folder / "notebook.json", original)
    save(folder / "cloud-version.json", 1)
    stale = deepcopy(original)
    stale["source"]["chapter_id"] = "v1-based edit"
    newer = deepcopy(original)
    newer["source"]["chapter_id"] = "remote v2 edit"
    cloud = {"version": 2, "snapshot": newer}
    account = Account.__new__(Account)
    def request(method, path, **options):
        if method == "GET":
            return [dict(run_id=rid, **cloud)]
        assert method == "PATCH"
        if not path.endswith("version=eq." + str(cloud["version"])):
            return []
        cloud.update(options["json"])
        return [{"version": cloud["version"]}]
    account.request = request
    account.restore(root)
    account.persist(folder, stale)
    yield "stale_cloud_write_overwrites_restored_version", (
        cloud["version"] == 3 and cloud["snapshot"]["source"]["chapter_id"] == "v1-based edit")


if __name__ == "__main__":
    results = {}
    for probe in (board_probe, import_cloud_probe):
        with TemporaryDirectory(prefix="architecture-audit-") as tmp:
            results.update(probe(Path(tmp)))
    print(json.dumps({name: "CONFIRMED" if observed else "NOT OBSERVED"
                      for name, observed in results.items()}, indent=2))
