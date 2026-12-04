"""Block 3.4 — build, validate and freeze baseline_manifest.yaml (Gate 4)."""
from __future__ import annotations

import hashlib
import json
import math
import re
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

from .common import BENCH_DIR, CONFIG, HARNESS_DIR, ROOT, SLICES, load_yaml
from .preflight import check_lockfile, sha256_file, tree_sha256, verify_checksums, verify_harness_pin, verify_pin

SHA1_RE = re.compile(r"^[0-9a-f]{40}$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
ICT = timezone(timedelta(hours=7))


def harness_commit_sha(path: Path = HARNESS_DIR) -> dict:
    """Commit SHA of the team harness.
    * inside a git work tree whose top level is this lab folder: ``git rev-parse HEAD`` + ``dirty`` =
      (``git status --porcelain -- <path>`` non-empty), source "git";
    * otherwise (e.g. a zip hand-out, or the lab unpacked inside some unrelated outer repository whose HEAD says
      nothing about this harness): sha1 of the tree_sha256 string of the harness folder, source "content-sha1",
      dirty False.
    Return {"sha": 40-hex, "source": ..., "dirty": bool}."""
    try:
        top = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=path, capture_output=True, text=True,
                             check=True).stdout.strip()
        if Path(top).resolve() != ROOT.resolve():
            raise subprocess.CalledProcessError(1, "git")
        sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=path, capture_output=True, text=True,
                             check=True).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain", "--", "."], cwd=path, capture_output=True,
                               text=True, check=True).stdout.strip() != ""
        if SHA1_RE.match(sha):
            return {"sha": sha, "source": "git", "dirty": dirty}
    except (OSError, subprocess.CalledProcessError):
        pass
    return {"sha": hashlib.sha1(tree_sha256(path).encode()).hexdigest(), "source": "content-sha1", "dirty": False}


def compute_budget_cap(full_run_cost_usd: float, sprint_plan: dict) -> float:
    """Hard budget cap for N21-N23 = full_run_cost x (sum of sprint full_runs + regression_runs) x (1 + safety_margin),
    rounded UP to the next cent (beware float noise: round to 6 decimals before the ceiling)."""
    # TODO(Block 3.13 – budget cap N21-N23): round up to the cent without float noise
    total_runs = sum(s["full_runs"] for s in sprint_plan["sprints"].values()) + sprint_plan["regression_runs"]
    raw = full_run_cost_usd * total_runs * (1.0 + sprint_plan["safety_margin"])
    return math.ceil(round(raw, 6) * 100.0) / 100.0


def build_manifest(team_name: str, baseline: dict, exclusions: list[dict], k: int, n_trials: int,
                   harness: str = "team", simulator: str = "ref", model: str = "team",
                   frozen_at: str | None = None) -> dict:
    """Assemble the manifest following the template in the lab guide (same keys, same order).

    * benchmark.repo_commit_sha  <- PIN.json commit_sha (only if the tree hash still matches PIN.json, else raise)
    * benchmark.task_ids_sha256  <- sha256 of the ORIGINAL slices/retail_dev_task_ids.json (must match SHA256SUMS)
    * benchmark.total_tasks      <- number of ids in that file; also add evaluated_tasks (after exclusions)
    * harness.git_commit_sha     <- harness_commit_sha() (the team's own commit) + sha_source + dirty
    * harness.release_sha / release_tree_match <- agent_harness/PIN.json and verify_harness_pin(HARNESS_DIR)
    * harness.system_prompt_sha256 <- sha256 of the prompt file of the harness used for the baseline
    * models.*                   <- SNAPSHOT ids (never aliases) + params from config/models.yaml
    * protocol.hard_budget_cap_usd_n21_n23 <- compute_budget_cap(baseline full_run_cost_usd, sprint_plan)
    * baseline_metrics           <- rounded: rates 4 d.p., USD 4 d.p., seconds 2 d.p.
    * environment                <- python version, requirements.lock sha256 and the INSTALLED versions
                                    (check_lockfile); refuse to build if the lockfile check fails
    """
    registry = load_yaml(CONFIG / "models.yaml")
    guard = load_yaml(CONFIG / "eval_config.yaml")["guardrails"]
    pin = json.loads((BENCH_DIR / "PIN.json").read_text())
    rel = baseline["reliability"]
    econ = baseline["economics"]
    # TODO(Block 3.14 – build manifest): fill every field; refuse an unpinned benchmark or a wrong lockfile
    if not verify_pin(BENCH_DIR)["ok"]:
        raise ValueError("benchmark tree hash does not match PIN.json")
    sums = verify_checksums(SLICES / "SHA256SUMS")
    if not sums.get("retail_dev_task_ids.json"):
        raise ValueError("slices/retail_dev_task_ids.json checksum mismatch")
    lock = check_lockfile(ROOT / "requirements.lock")
    if not lock["ok"]:
        raise ValueError("requirements.lock mismatch: " + "; ".join(lock["mismatches"]))

    frozen_at = frozen_at or datetime.now(ICT).isoformat(timespec="seconds")
    orig_ids = json.loads((SLICES / "retail_dev_task_ids.json").read_text())["task_ids"]
    h_info = harness_commit_sha(HARNESS_DIR)
    h_pin_raw = json.loads((HARNESS_DIR / "PIN.json").read_text())
    h_pin_check = verify_harness_pin(HARNESS_DIR)
    prompt_path = ROOT / registry["harnesses"][harness]["system_prompt"]
    target_cfg = registry["targets"][model]
    sim_cfg = registry["simulators"][simulator]
    sprint_plan = load_yaml(CONFIG / "sprint_plan.yaml")
    cap = compute_budget_cap(econ["full_run_cost_usd"], sprint_plan)

    return {
        "team_name": team_name,
        "frozen_at": frozen_at,
        "benchmark": {
            "name": "tau2-bench-retail",
            "repo_commit_sha": pin["commit_sha"],
            "task_ids_sha256": sha256_file(SLICES / "retail_dev_task_ids.json"),
            "total_tasks": len(orig_ids),
            "evaluated_tasks": len(orig_ids) - len(exclusions),
            "audit_exclusions": exclusions,
        },
        "harness": {
            "git_commit_sha": h_info["sha"],
            "sha_source": h_info["source"],
            "dirty": h_info["dirty"],
            "release_sha": h_pin_raw["release_sha"],
            "release_tree_match": h_pin_check["ok"],
            "system_prompt_sha256": sha256_file(prompt_path),
        },
        "models": {
            "target_model": target_cfg["snapshot"],
            "target_params": target_cfg["params"],
            "user_simulator": sim_cfg["snapshot"],
            "simulator_params": sim_cfg["params"],
        },
        "protocol": {
            "k": k,
            "n_trials": n_trials,
            "max_turns": guard["max_turns"],
            "max_retries": guard["max_retries"],
            "request_timeout_sec": guard["request_timeout_sec"],
            "hard_budget_cap_usd_n21_n23": cap,
        },
        "baseline_metrics": {
            "pass_1": round(rel["pass_1"], 4),
            "pass_k": round(rel["pass_k"], 4),
            "ci_95_pass_k": [round(x, 4) for x in rel["pass_k_bootstrap_ci"]],
            "cost_per_solved_task_usd": round(econ["cost_per_solved_task_usd"], 4),
            "latency_per_solved_task_sec": round(econ["latency_per_solved_task_sec"], 2),
            "p50_latency_sec": round(econ["p50_latency_sec"], 2),
            "p95_latency_sec": round(econ["p95_latency_sec"], 2),
            "eval_overhead_usd": round(econ["eval_overhead_usd"], 4),
        },
        "environment": {
            "python": lock["python"],
            "requirements_lock_sha256": sha256_file(ROOT / "requirements.lock"),
            "packages": lock["packages"],
        },
    }


def validate_manifest(m: dict) -> list[str]:
    """Gate 4 checks. Return problems (empty == OK):
      * team_name set and not a template placeholder (contains '<' or '>');
      * frozen_at parses as ISO-8601 WITH a timezone offset;
      * benchmark.repo_commit_sha and harness.git_commit_sha are 40 lowercase hex;
        benchmark.task_ids_sha256 and harness.system_prompt_sha256 are 64 lowercase hex;
      * models.target_model / models.user_simulator present and contain neither 'latest' nor 'preview';
      * protocol: 1 <= k <= n_trials (ints) and hard_budget_cap_usd_n21_n23 > 0;
      * baseline_metrics: pass_1, pass_k in [0, 1]; ci_95_pass_k = [lo, hi] with lo <= pass_k <= hi;
        cost/latency/overhead values >= 0;
      * every audit_exclusions entry has id and reason in {Ambiguous-Instruction, Checker-Bug}.
      * harness.dirty is not True: a manifest frozen from uncommitted harness changes is not reproducible.
    """
    # TODO(Block 3.15 – validate manifest): Gate 4 checks listed in the docstring
    problems: list[str] = []
    tn = m.get("team_name")
    if not isinstance(tn, str) or not tn.strip() or "<" in tn or ">" in tn:
        problems.append("team_name missing or placeholder")

    fa = m.get("frozen_at")
    try:
        dt = datetime.fromisoformat(fa)
        if dt.tzinfo is None:
            problems.append("frozen_at missing timezone offset")
    except Exception:
        problems.append("frozen_at invalid ISO-8601")

    bench = m.get("benchmark") or {}
    harn = m.get("harness") or {}
    if not SHA1_RE.match(str(bench.get("repo_commit_sha", ""))):
        problems.append("benchmark.repo_commit_sha must be 40 lowercase hex")
    if not SHA1_RE.match(str(harn.get("git_commit_sha", ""))):
        problems.append("harness.git_commit_sha must be 40 lowercase hex")
    if not SHA256_RE.match(str(bench.get("task_ids_sha256", ""))):
        problems.append("benchmark.task_ids_sha256 must be 64 lowercase hex")
    if not SHA256_RE.match(str(harn.get("system_prompt_sha256", ""))):
        problems.append("harness.system_prompt_sha256 must be 64 lowercase hex")
    if harn.get("dirty") is True:
        problems.append("harness.dirty is True")

    models = m.get("models") or {}
    for mk in ("target_model", "user_simulator"):
        mv = models.get(mk)
        if not isinstance(mv, str) or not mv.strip():
            problems.append(f"models.{mk} missing")
        elif "latest" in mv.lower() or "preview" in mv.lower():
            problems.append(f"models.{mk} must be a pinned snapshot, got {mv!r}")

    proto = m.get("protocol")
    if not isinstance(proto, dict):
        problems.append("protocol missing")
    else:
        k, n = proto.get("k"), proto.get("n_trials")
        if isinstance(k, bool) or not isinstance(k, int) or isinstance(n, bool) or not isinstance(n, int) or not (1 <= k <= n):
            problems.append(f"protocol k/n_trials invalid: k={k!r}, n_trials={n!r}")
        cap = proto.get("hard_budget_cap_usd_n21_n23")
        if isinstance(cap, bool) or not isinstance(cap, (int, float)) or cap <= 0:
            problems.append(f"protocol.hard_budget_cap_usd_n21_n23 must be > 0, got {cap!r}")

    bm = m.get("baseline_metrics") or {}
    p1, pk = bm.get("pass_1"), bm.get("pass_k")
    for name, val in (("pass_1", p1), ("pass_k", pk)):
        if isinstance(val, bool) or not isinstance(val, (int, float)) or not (0 <= val <= 1):
            problems.append(f"baseline_metrics.{name} out of [0,1]: {val!r}")
    ci = bm.get("ci_95_pass_k")
    if not isinstance(ci, list) or len(ci) != 2 or not isinstance(pk, (int, float)) or not (ci[0] <= pk <= ci[1]):
        problems.append(f"baseline_metrics.ci_95_pass_k invalid: {ci!r} for pass_k={pk!r}")
    for ck in ("cost_per_solved_task_usd", "latency_per_solved_task_sec", "p95_latency_sec", "eval_overhead_usd"):
        cv = bm.get(ck)
        if isinstance(cv, bool) or not isinstance(cv, (int, float)) or cv < 0:
            problems.append(f"baseline_metrics.{ck} must be >= 0, got {cv!r}")

    for ex in bench.get("audit_exclusions") or []:
        if not isinstance(ex, dict) or not ex.get("id") or ex.get("reason") not in {"Ambiguous-Instruction", "Checker-Bug"}:
            problems.append(f"invalid audit_exclusions entry: {ex!r}")
    return problems


def write_manifest(m: dict, path: Path) -> None:
    problems = validate_manifest(m)
    if problems:
        raise ValueError("manifest invalid:\n - " + "\n - ".join(problems))
    path.write_text("# Frozen baseline contract — Milestone C-M1. Do NOT edit by hand after the freeze.\n"
                    + yaml.safe_dump(m, sort_keys=False, allow_unicode=True), encoding="utf-8")
