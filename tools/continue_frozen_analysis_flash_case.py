"""Resume a frozen analysis-only draft on its previously signed APK.

This runner keeps the signed behavior-failure baseline separate from the
analysis turn that produced no APK. ``--preflight`` only reads and hashes local
evidence; ``--live`` uses the packaged workbench and DeepSeek Flash through the
same bounded relay as the signed-candidate feedback runner.
"""
from __future__ import annotations

from argparse import ArgumentParser
import hashlib
import json
from pathlib import Path

import continue_frozen_behavior_flash_case as signed


ROOT = Path(__file__).resolve().parents[1]
FIELDS = {
    "schema", "signed_feedback", "signed_feedback_sha256", "analysis_round",
    "analysis_receipt_sha256", "analysis_state_sha256", "analysis_trace_sha256",
    "analysis_job_inventory_sha256", "analysis_exe_copy", "analysis_exe_sha256",
    "current_exe_sha256", "job_id", "signed_candidate_id", "analysis_run_id",
    "failed_step", "signing_material", "model", "additional_call_cap",
    "additional_token_threshold", "feedback_text",
}
CHAIN_FIELDS = FIELDS | {"prior_analysis_feedback", "prior_analysis_feedback_sha256"}
MAX_ANALYSIS_CHAIN_DEPTH = 8


def _round(name: str, build_root: Path) -> Path:
    if not isinstance(name, str) or not name or Path(name).is_absolute():
        raise ValueError("Analysis round must be repository-relative")
    path = (ROOT / name).resolve()
    if path == build_root or not path.is_relative_to(build_root) or not path.is_dir():
        raise ValueError("Frozen analysis round must be under ignored build/")
    return path


def preflight(feedback_path: Path, out: Path, signing_manifest: Path, *,
              current_exe_path: Path | None = None,
              _visited: frozenset[Path] = frozenset()) -> tuple[dict, dict, dict]:
    """Bind a signed source and a bounded chain of analysis-only drafts."""
    feedback_path, out = feedback_path.resolve(), out.resolve()
    build_root = (ROOT / "build").resolve()
    if feedback_path in _visited or len(_visited) >= MAX_ANALYSIS_CHAIN_DEPTH:
        raise ValueError("Frozen analysis feedback chain repeats or is too deep")
    visited = _visited | {feedback_path}
    if (not feedback_path.is_relative_to(ROOT) or not feedback_path.is_file() or
            out == build_root or not out.is_relative_to(build_root) or out.exists()):
        raise ValueError("Use a repository feedback JSON and fresh ignored build/ output")
    frozen = json.loads(feedback_path.read_text(encoding="utf-8"))
    schema = frozen.get("schema") if isinstance(frozen, dict) else None
    expected_fields = (FIELDS if type(schema) is int and schema == 1 else
                       CHAIN_FIELDS if type(schema) is int and schema == 2 else None)
    if (expected_fields is None or set(frozen) != expected_fields or
            frozen.get("signing_material") != signed.SIGNING_MATERIAL or
            frozen.get("model") != "deepseek-flash" or
            type(frozen.get("additional_call_cap")) is not int or
            not 1 <= frozen["additional_call_cap"] <= 5 or
            type(frozen.get("additional_token_threshold")) is not int or
            not 10_000 <= frozen["additional_token_threshold"] <= 30_000 or
            not isinstance(frozen.get("feedback_text"), str) or
            not 0 < len(frozen["feedback_text"].strip()) <= 2_000):
        raise ValueError("Unsupported frozen analysis continuation")
    if (not isinstance(frozen.get("job_id"), str) or
            not isinstance(frozen.get("signed_candidate_id"), str) or
            not isinstance(frozen.get("analysis_run_id"), str) or
            not all(signed.ID.fullmatch(frozen[key]) for key in
                    ("job_id", "signed_candidate_id", "analysis_run_id")) or
            frozen["signed_candidate_id"] == frozen["analysis_run_id"]):
        raise ValueError("Frozen job and run identities are invalid")
    base_path = signed._file(
        signed._relative(frozen["signed_feedback"], ROOT),
        frozen["signed_feedback_sha256"])
    analysis_exe = signed._file(
        signed._relative(frozen["analysis_exe_copy"], build_root),
        frozen["analysis_exe_sha256"])
    if analysis_exe.name != "Lazarus-Agent.exe":
        raise ValueError("Analysis EXE copy must be a packaged Lazarus-Agent.exe")
    if frozen["schema"] == 1:
        base, _, base_meta, base_inputs = signed.preflight(
            base_path, out, signing_manifest, current_exe_path=analysis_exe)
    else:
        prior_path = signed._file(
            signed._relative(frozen["prior_analysis_feedback"], ROOT),
            frozen["prior_analysis_feedback_sha256"])
        prior, base_meta, base_inputs = preflight(
            prior_path, out, signing_manifest,
            current_exe_path=analysis_exe, _visited=visited)
        if (prior["signed_feedback"] != frozen["signed_feedback"] or
                prior["signed_feedback_sha256"] != frozen["signed_feedback_sha256"] or
                prior["job_id"] != frozen["job_id"] or
                prior["signed_candidate_id"] != frozen["signed_candidate_id"] or
                prior["failed_step"] != frozen["failed_step"] or
                prior["model"] != frozen["model"] or
                prior["additional_call_cap"] != frozen["additional_call_cap"] or
                prior["additional_token_threshold"] != frozen["additional_token_threshold"] or
                prior["feedback_text"] != frozen["feedback_text"]):
            raise ValueError("Analysis feedback chain changes the signed failed task")
        # The signed baseline is the immutable root of every analysis turn.
        base = json.loads(base_path.read_text(encoding="utf-8"))
    if (base_meta["job_id"] != frozen["job_id"] or
            base_meta["prior_candidate_id"] != frozen["signed_candidate_id"] or
            base_meta["current_exe_sha256"] != frozen["analysis_exe_sha256"] or
            base_meta["failed_step"] != frozen["failed_step"] or
            base["model"] != frozen["model"] or
            base["additional_call_cap"] != frozen["additional_call_cap"] or
            base["additional_token_threshold"] != frozen["additional_token_threshold"] or
            base["feedback_text"] != frozen["feedback_text"]):
        raise ValueError("Analysis continuation changes the signed failed task")
    checked_exe = current_exe_path if current_exe_path is not None else signed.EXE
    signed._file(checked_exe, frozen["current_exe_sha256"])
    analysis = _round(frozen["analysis_round"], build_root)
    receipt_path = signed._file(analysis / "receipt.json",
                                frozen["analysis_receipt_sha256"])
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    run_id = frozen["analysis_run_id"]
    relay = receipt.get("relay") or {}
    traces = receipt.get("traces")
    if (receipt.get("status") != "ready" or
            receipt.get("outcome") != "no-new-candidate" or
            receipt.get("cleanup_ok") is not True or
            not all((receipt.get("cleanup") or {}).get(key) is True for key in
                    ("relay_closed", "exe_cleared", "adb_clear")) or
            receipt.get("workbench_acceptance_passed") is not False or
            any(receipt.get(key) != value for key, value in base_meta.items()) or
            receipt.get("current_exe_sha256") != frozen["analysis_exe_sha256"] or
            receipt.get("source_sha256") != base_meta["source_sha256"] or
            receipt.get("next_source_sha256") != base_meta["previous_candidate_sha256"] or
            receipt.get("runtime_context_sha256") != hashlib.sha256(json.dumps(
                base_inputs["runtime"], ensure_ascii=False,
                sort_keys=True).encode()).hexdigest() or
            receipt.get("candidate_id") is not None or
            receipt.get("candidate_sha256") is not None or
            not isinstance(traces, list) or len(traces) != 1 or
            not isinstance(traces[0], dict) or
            traces[0].get("run_id") != run_id or
            traces[0].get("sha256") != frozen["analysis_trace_sha256"] or
            type(relay.get("calls")) is not int or
            not 1 <= relay["calls"] <= frozen["additional_call_cap"] or
            type(relay.get("tokens")) is not int or
            not 1 <= relay["tokens"] <= frozen["additional_token_threshold"] or
            relay.get("error")):
        raise ValueError("Previous analysis receipt is not the frozen no-APK turn")
    job_dir = analysis / "storage/data/jobs" / frozen["job_id"]
    if not job_dir.resolve().is_relative_to(analysis.resolve()):
        raise ValueError("Analysis job directory is redirected")
    inventory = signed._tree_inventory(job_dir)
    if signed._inventory_sha256(inventory) != frozen["analysis_job_inventory_sha256"]:
        raise ValueError("Analysis job inventory changed")
    signed._file(job_dir / "original.apk", base_meta["source_sha256"])
    signed._file(job_dir / "feature-candidates" / frozen["signed_candidate_id"] /
                 "candidate.apk", base_meta["previous_candidate_sha256"])
    signed._file(job_dir / "feature-candidates" / frozen["signed_candidate_id"] /
                 "agent-trace.json", base_meta["previous_trace_sha256"])
    state_path = signed._file(job_dir / "state.json",
                              frozen["analysis_state_sha256"])
    state = json.loads(state_path.read_text(encoding="utf-8"))
    signed_state = json.loads((base_inputs["job_dir"] / "state.json").read_text(encoding="utf-8"))
    if (state.get("id") != frozen["job_id"] or state.get("status") != "ready" or
            state.get("latest_feature_candidate") != frozen["signed_candidate_id"] or
            state.get("last_feature_draft") != run_id or
            state.get("feature_candidates") != signed_state.get("feature_candidates") or
            run_id in (state.get("feature_candidates") or {}) or
            (state.get("package") or {}).get("sha256") != base_meta["source_sha256"]):
        raise ValueError("Analysis state changed the signed candidate or lost its draft")
    users = [row for row in state.get("messages") or []
             if isinstance(row, dict) and row.get("role") == "user"]
    last_user = users[-1] if users else {}
    if (any(row.get("attachment") for row in state.get("messages") or []
            if isinstance(row, dict) and row.get("role") == "user") or
            last_user.get("text") != base["feedback_text"] or
            last_user.get("base_sha256") != base_meta["previous_candidate_sha256"] or
            last_user.get("acceptance_steps") != base_inputs["steps"] or
            last_user.get("acceptance_targets") != [base_meta["target_api"]] or
            last_user.get("attachment")):
        raise ValueError("Analysis feedback did not use the signed APK and frozen steps")
    trace_path = signed._file(job_dir / "feature-candidates" / run_id /
                              "agent-trace.json", frozen["analysis_trace_sha256"])
    if (job_dir / "feature-candidates" / run_id / "candidate.apk").exists():
        raise ValueError("Analysis-only draft unexpectedly contains an APK")
    trace = json.loads(trace_path.read_text(encoding="utf-8"))
    tools = trace.get("tools")
    if (trace.get("source_sha256") != base_meta["previous_candidate_sha256"] or
            trace.get("changes") != [] or trace.get("build_count") != 0 or
            trace.get("model_calls") != relay["calls"] or
            (trace.get("model_usage") or {}).get("total_tokens") != relay["tokens"] or
            not isinstance(tools, list) or
            any(row.get("ok") is True and row.get("tool") in {
                "replace_text", "replace_lines", "create_text_file", "restore_file", "build_apk"}
                for row in tools if isinstance(row, dict)) or
            traces[0].get("model_calls") != relay["calls"] or
            (traces[0].get("model_usage") or {}).get("total_tokens") != relay["tokens"] or
            traces[0].get("build_count") != 0):
        raise ValueError("Analysis trace is not an unchanged, bounded draft")
    from feature_agent import resumable_trace
    if not resumable_trace(trace_path, base_meta["previous_candidate_sha256"]):
        raise ValueError("Analysis trace cannot be resumed by the workbench")
    for name, source in signed._signing_paths(analysis).items():
        signed._file(source, base_inputs["signing_hashes"][name])
    metadata = {**base_meta, "feedback_sha256": signed.sha(feedback_path),
                "analysis_receipt_sha256": signed.sha(receipt_path),
                "analysis_state_sha256": signed.sha(state_path),
                "analysis_trace_sha256": signed.sha(trace_path),
                "analysis_job_inventory_sha256": signed._inventory_sha256(inventory),
                "analysis_exe_sha256": signed.sha(analysis_exe),
                "analysis_run_id": run_id,
                "previous_state_sha256": signed.sha(state_path),
                "current_exe_sha256": signed.sha(checked_exe)}
    if frozen["schema"] == 2:
        metadata["prior_analysis_feedback_sha256"] = frozen[
            "prior_analysis_feedback_sha256"]
    inputs = {**base_inputs, "previous": analysis, "job_dir": job_dir,
              "job_inventory": inventory}
    return frozen, metadata, inputs


def main() -> int:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--feedback", type=Path, required=True)
    parser.add_argument("--signing-manifest", type=Path, required=True,
                        help="existing ignored sidecar for the signed baseline")
    parser.add_argument("--out", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--preflight", action="store_true")
    mode.add_argument("--live", action="store_true")
    parser.add_argument("--key-file", type=Path)
    args = parser.parse_args()
    if args.live and args.key_file is None:
        parser.error("--live requires --key-file")
    frozen, metadata, inputs = preflight(args.feedback, args.out,
                                          args.signing_manifest)
    if args.preflight:
        public = {key: value for key, value in metadata.items()
                  if key not in {"signing_sha256"}}
        print(json.dumps({"preflight": "passed", **public,
                          "runtime_context_sha256": hashlib.sha256(json.dumps(
                              inputs["runtime"], ensure_ascii=False,
                              sort_keys=True).encode()).hexdigest(),
                          "model_called": False, "device_called": False},
                         ensure_ascii=False), flush=True)
        return 0
    return signed._live(frozen, metadata, inputs, args.out.resolve(),
                        args.key_file, resume_analysis_id=frozen["analysis_run_id"])


if __name__ == "__main__":
    raise SystemExit(main())
