"""Versioned, validated stage checkpoints; independent usage and failure records."""
import json
import fcntl
import os
import threading
import time
from pathlib import Path
from uuid import uuid4
from .validation import content_hash

PIPELINE_VERSION = "chatgpt-phase1-1"
SCHEMA_VERSION = "2.0"


def save(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
    try:
        temp.write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n")
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


class RunStore:
    """One process owns a run directory. Lock protects concurrent stage journals."""
    def __init__(self, run, config):
        self.run = Path(run)
        self.run.mkdir(parents=True, exist_ok=True)
        self.owner = (self.run / ".run.lock").open("a")
        try:
            fcntl.flock(self.owner, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            self.owner.close()
            raise ValueError("Another process is using this run directory") from None
        self.path = self.run / "manifest.json"
        self.lock = threading.RLock()
        if self.path.exists():
            self.manifest = json.loads(self.path.read_text())
            old = self.manifest["config"]
            if {k:v for k,v in old.items() if k!="model"} != {k:v for k,v in config.items() if k!="model"}:
                self.close()
                raise ValueError("Resume configuration differs; only the AI model may be switched")
            if old.get("model") != config.get("model"):
                # Existing checkpoints retain their producer model. Only failed or invalid stages run with the new model.
                history = self.manifest.setdefault("model_history", [old.get("model")])
                history.append(config.get("model"))
                for name,stage in self.manifest["stages"].items():
                    if name!="accessibility":stage.setdefault("model",old.get("model"))
                self.manifest["config"]=config
        else:
            self.manifest = {"run_id": self.run.name, "config": config, "status": "created",
                             "execution_completed": False, "stages": {}}
        self.started = time.monotonic()
        self.prior_wall_seconds = self.manifest.get("metrics", {}).get("wall_seconds", 0)
        self.set_status("running", execution_completed=False)

    def close(self):
        if not self.owner.closed:
            fcntl.flock(self.owner, fcntl.LOCK_UN)
            self.owner.close()

    def set_status(self, status, **fields):
        with self.lock:
            self.manifest.update(status=status, **fields)
            save(self.path, self.manifest)

    def _record(self, name, **fields):
        with self.lock:
            stage = self.manifest["stages"].setdefault(name, {})
            stage.update(fields)
            save(self.path, self.manifest)

    def stage(self, name, schema, inputs, work, check=None, factory=None, cache_if=None, recover_raw=None):
        """Cache only validated results, tied to versioned stage inputs.
        Each stage owns a client (including repair calls); no shared usage cursor.
        Corrupt/invalid checkpoints are quarantined and regenerated.
        """
        from .prompts import SYSTEM
        semantic_contract={"gateway":"ai-gateway-v1","system_hash":content_hash(SYSTEM)}
        def fingerprint_for(args,legacy=False):
            body={"version":PIPELINE_VERSION,"stage":name,"schema":schema.model_json_schema(),"inputs":args}
            if not legacy: body["semantic_contract"]=semantic_contract
            return content_hash(body)
        fingerprint=fingerprint_for(inputs)
        previous_model=self.manifest["stages"].get(name,{}).get("model")
        acceptable={fingerprint}
        legacy_stage=not self.manifest["stages"].get(name,{}).get("semantic_contract")
        if legacy_stage: acceptable.add(fingerprint_for(inputs,legacy=True))
        if previous_model and isinstance(inputs,dict) and "model" in inputs:
            old_args={**inputs,"model":previous_model}
            acceptable.add(fingerprint_for(old_args))
            if legacy_stage: acceptable.add(fingerprint_for(old_args,legacy=True))
        path = self.run / "checkpoints" / f"{name}.json"
        if path.exists():
            try:
                cached = json.loads(path.read_text())
                if cached["fingerprint"] not in acceptable:
                    raise ValueError("stale checkpoint")
                if cached.get("result_hash") != content_hash(cached["result"]):
                    raise ValueError("checkpoint content checksum mismatch")
                result = schema.model_validate(cached["result"])
                if check:
                    check(result)
                # Upgrade a validated legacy checkpoint without changing its producer.
                # Preserve its original requested model fingerprint for future resumes.
                original_args={**inputs,"model":previous_model} if previous_model and isinstance(inputs,dict) and "model" in inputs else inputs
                if legacy_stage:
                    cached["fingerprint"]=fingerprint_for(original_args)
                    save(path,cached)
                self._record(name,status="completed",cache_hit=True,fingerprint=cached["fingerprint"],
                             semantic_contract=semantic_contract)
                return result
            except (OSError, KeyError, TypeError, ValueError):
                path.rename(path.with_name(f"{name}.invalid-{uuid4().hex}.json"))
        # A failed structural validation may have a complete model response.
        # Reuse only the last attempt, with the same semantic inputs and a normal
        # finish marker. Never rescue a quota, interrupted or safety response.
        prior_stage=self.manifest["stages"].get(name,{})
        if (recover_raw and prior_stage.get("status")=="failed" and
                prior_stage.get("fingerprint") in acceptable and
                (prior_stage.get("error") or {}).get("type")=="ValueError"):
            prefix=f"{name}.attempt-{prior_stage.get('attempts',0)}"
            for suffix in (".json",".repair.json"):
                candidate_path=self.run/"raw"/(prefix+suffix)
                try:
                    metadata=json.loads(candidate_path.with_name(candidate_path.name+".metadata.json").read_text())
                    if metadata.get("finish_reason") not in ("FinishReason.STOP","STOP") or not metadata.get("model"):
                        continue
                    candidate=recover_raw(schema.model_validate_json(candidate_path.read_bytes()))
                    candidate=schema.model_validate(candidate)
                    if check:
                        check(candidate)
                    if cache_if and not cache_if(candidate):
                        continue
                    payload=candidate.model_dump(mode="json")
                except (OSError,ValueError,KeyError,TypeError):
                    continue
                save(path,{"fingerprint":fingerprint,"result_hash":content_hash(payload),"result":payload})
                self._record(name,status="completed",cache_hit=True,fingerprint=fingerprint,
                    semantic_contract=semantic_contract,model=inputs.get("model") if isinstance(inputs,dict) else None,
                    error=None,recovered_from_raw=candidate_path.name,producer_model=metadata["model"],
                    producer_models=[metadata["model"]])
                print(f"Recovered {name} from a completed prior response without a new AI request.",flush=True)
                return candidate
        with self.lock:
            attempt = self.manifest["stages"].get(name, {}).get("attempts", 0) + 1
        self._record(name, status="running", fingerprint=fingerprint, attempts=attempt,
                     cache_hit=False, error=None, semantic_contract=semantic_contract, model=inputs.get("model") if isinstance(inputs,dict) else None, producer_model=None, producer_models=[])
        started = time.monotonic()
        client = None
        usage = []
        request_count = 0
        try:
            client = factory() if factory else None
            raw = self.run / "raw" / f"{name}.attempt-{attempt}.json"
            raw.parent.mkdir(exist_ok=True)
            result = schema.model_validate(work(client, raw))
            if check:
                check(result)
            complete = cache_if is None or cache_if(result)
            if complete:
                payload = result.model_dump(mode="json")
                save(path, {"fingerprint": fingerprint, "result_hash": content_hash(payload), "result": payload})
            self._record(name, status="completed" if complete else "pending")
            return result
        except Exception as exc:
            self._record(name, status="failed", error={"type": type(exc).__name__,
                                                       "code": getattr(exc, "code", None)})
            raise
        finally:
            if client:
                usage = list(getattr(client, "usage", []))
                request_count = getattr(client, "request_count", len(usage))
                try:
                    client.close()
                except Exception:
                    pass  # cleanup must not mask processing success/failure
            with self.lock:
                prior = self.manifest["stages"][name].get("usage", [])
                elapsed = self.manifest["stages"][name].get("seconds", 0)
                stage = self.manifest["stages"][name]
                producer_models = list(getattr(client, "producer_models", [])) if client else []
                producer_model = getattr(client, "producer_model", None) if client else None
                if not producer_models and producer_model:
                    producer_models = [producer_model]
                self._record(name, usage=prior + usage,
                             request_count=stage.get("request_count", 0)+request_count,
                             seconds=round(elapsed + time.monotonic()-started, 3),
                             producer_model=producer_model, producer_models=producer_models,
                             model_attempts=stage.get("model_attempts", [])+list(getattr(client,"model_attempts",[])),
                             model_switches=stage.get("model_switches", [])+list(getattr(client,"model_switches",[])))

    def metrics(self):
        with self.lock:
            stages = self.manifest["stages"]
            calls = [usage for stage in stages.values() for usage in stage.get("usage", [])]
            return {"stages_completed": sum(s["status"] == "completed" for s in stages.values()),
                    "stages_failed": sum(s["status"] == "failed" for s in stages.values()),
                    "provider_responses": len(calls),
                    "provider_requests": sum(s.get("request_count", 0) for s in stages.values()),
                    "prompt_tokens": sum(u.get("prompt_token_count") or 0 for u in calls),
                    "output_tokens": sum(u.get("candidates_token_count") or 0 for u in calls),
                    "total_tokens": sum(u.get("total_token_count") or 0 for u in calls),
                    "stage_seconds_sum": round(sum(s.get("seconds", 0) for s in stages.values()), 3),
                    "wall_seconds": round(self.prior_wall_seconds + time.monotonic()-self.started, 3)}
