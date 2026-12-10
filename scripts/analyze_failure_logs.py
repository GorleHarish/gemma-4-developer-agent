#!/usr/bin/env python3
"""
analyze_failure_logs.py
Diagnoses real swegemma eval failure buckets from --results-dir outputs
(task_results.jsonl, patches/, test_outputs/, traces/trace_*.json) against
gold patches in tasks.jsonl.

Usage:
    python3 scripts/analyze_failure_logs.py \
        --results-dir results/run_01 \
        --tasks data/tasks.jsonl
"""

from __future__ import annotations

import argparse
import collections
import json
import re
import statistics
from pathlib import Path
from typing import Any


def parse_diff_files(patch_text: str) -> set[str]:
    if not patch_text:
        return set()
    files = re.findall(r"^\+\+\+ (?:b/)?([^\t\n]+)", patch_text, re.M)
    return {f.strip() for f in files if f.strip() and f.strip() != "/dev/null"}


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return rows


def extract_test_failure_reason(test_log: str) -> str:
    if not test_log:
        return "no_test_log"
    for pat, label in [
        (r"SyntaxError:|IndentationError:", "SyntaxError/IndentationError"),
        (r"ImportError:|ModuleNotFoundError:", "ImportError"),
        (r"AttributeError:", "AttributeError"),
        (r"TypeError:", "TypeError"),
        (r"AssertionError:|assert ", "AssertionError"),
        (r"TimeoutExpired|timed out", "PytestTimeout"),
        (r"collected 0 items|Exit code: 5", "ZeroTestsCollected"),
        (r"Failed to apply agent patch", "PatchApplyFailed"),
    ]:
        if re.search(pat, test_log):
            # Grab the most informative failure line
            for line in reversed(test_log.splitlines()):
                if re.search(pat, line) or line.startswith("E   ") or line.startswith("FAILED "):
                    return f"{label}: {line.strip()[:140]}"
            return label
    for line in reversed(test_log.splitlines()):
        s = line.strip()
        if s.startswith("FAILED ") or s.startswith("ERROR ") or "failed" in s.lower():
            return s[:140]
    return "unknown_pytest_failure"


def inspect_trace(trace_path: Path) -> dict[str, Any]:
    info: dict[str, Any] = {
        "has_trace": False,
        "tool_counts": collections.Counter(),
        "edit_errors": 0,
        "cmd_errors": 0,
        "nudges": 0,
        "max_tokens_hits": 0,
        "http_400": 0,
        "thought_chars": [],
        "called_submit": False,
        "first_edit_call": None,
        "total_tool_calls": 0,
    }
    if not trace_path.is_file():
        return info
    raw_text = trace_path.read_text(encoding="utf-8", errors="replace")
    info["has_trace"] = True
    if "BadRequestError" in raw_text or "maximum context length" in raw_text:
        info["http_400"] += 1
    info["nudges"] = raw_text.count("Please continue your work") + raw_text.count("reached the token limit")
    info["max_tokens_hits"] = raw_text.count("MAX_TOKENS") + raw_text.count("reached the token limit")

    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError:
        return info

    # Walk ATIF steps or generic event list recursively
    steps = data.get("steps") or data.get("events") or (data if isinstance(data, list) else [])
    call_idx = 0
    for step in steps:
        if not isinstance(step, dict):
            continue
        # Reasoning / thought text
        for rk in ("reasoning_content", "thought", "reasoning"):
            rv = step.get(rk)
            if isinstance(rv, str) and rv.strip():
                info["thought_chars"].append(len(rv))
        # Tool calls (ATIF v1.7 style or OpenAI/ADK style)
        tcs = step.get("tool_calls") or []
        if not tcs and "function_name" in step:
            tcs = [step]
        for tc in tcs:
            if not isinstance(tc, dict):
                continue
            name = tc.get("function_name") or tc.get("name") or (tc.get("function") or {}).get("name")
            if not name:
                continue
            info["tool_counts"][name] += 1
            if name == "submit_patch":
                info["called_submit"] = True
            elif name != "get_status":
                call_idx += 1
                if name in ("edit_file", "write_file") and info["first_edit_call"] is None:
                    info["first_edit_call"] = call_idx
        # Observation / error counts
        obs_str = json.dumps(step.get("observation") or step.get("tool_response") or "", ensure_ascii=False)
        if "FileEditError" in obs_str:
            info["edit_errors"] += 1
        if "CommandError" in obs_str:
            info["cmd_errors"] += 1
    info["total_tool_calls"] = call_idx
    return info


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze swegemma failure buckets from results dir")
    parser.add_argument("--results-dir", required=True, help="Path to swegemma --results-dir output")
    parser.add_argument("--tasks", default="data/tasks.jsonl", help="Path to gold tasks.jsonl")
    parser.add_argument("--max-examples", type=int, default=20, help="Max failure rows to print")
    args = parser.parse_args()

    res_dir = Path(args.results_dir)
    gold_by_id = {t["instance_id"]: t for t in load_jsonl(Path(args.tasks)) if "instance_id" in t}
    results = load_jsonl(res_dir / "task_results.jsonl")
    if not results:
        print(f"No task results found at {res_dir / 'task_results.jsonl'}")
        return

    buckets = collections.Counter()
    repo_resolved = collections.Counter()
    repo_total = collections.Counter()
    tool_totals = collections.Counter()
    failure_rows = []
    latencies = []
    calls_used_list = []
    first_edit_list = []
    thought_chars_all = []
    edit_errors_total = 0
    http_400_tasks = []
    max_tokens_tasks = []
    nudged_tasks = 0

    for row in results:
        tid = row.get("instance_id") or row.get("task_id") or "unknown"
        gold = gold_by_id.get(tid, {})
        repo = row.get("repo") or gold.get("repo") or "unknown"
        resolved = bool(row.get("resolved"))
        repo_total[repo] += 1
        if resolved:
            repo_resolved[repo] += 1

        patch_path = res_dir / "patches" / f"{tid}.patch"
        agent_patch = patch_path.read_text(encoding="utf-8", errors="replace") if patch_path.is_file() else (row.get("agent_patch") or "")
        test_log_path = res_dir / "test_outputs" / f"{tid}.log"
        test_log = test_log_path.read_text(encoding="utf-8", errors="replace") if test_log_path.is_file() else ""
        trace = inspect_trace(res_dir / "traces" / f"trace_{tid}.json")

        tool_totals.update(trace["tool_counts"])
        edit_errors_total += trace["edit_errors"]
        if trace["http_400"]:
            http_400_tasks.append(tid)
        if trace["max_tokens_hits"]:
            max_tokens_tasks.append(tid)
        if trace["nudges"]:
            nudged_tasks += 1
        if trace["first_edit_call"] is not None:
            first_edit_list.append(trace["first_edit_call"])
        thought_chars_all.extend(trace["thought_chars"])

        calls_used = row.get("tool_calls_used") or row.get("tool_calls") or trace["total_tool_calls"]
        if isinstance(calls_used, (int, float)):
            calls_used_list.append(calls_used)
        elapsed = row.get("agent_elapsed_seconds") or row.get("duration_seconds") or row.get("elapsed_seconds")
        if isinstance(elapsed, (int, float)):
            latencies.append(elapsed)

        if resolved:
            buckets["0_RESOLVED"] += 1
            continue

        err = str(row.get("error") or row.get("agent_error") or "")
        agent_files = parse_diff_files(agent_patch)
        gold_files = parse_diff_files(gold.get("patch") or "")

        if not agent_patch.strip():
            if trace["http_400"] or "400" in err or "context length" in err.lower():
                bucket = "1A_EMPTY_PATCH_HTTP400_OVERFLOW"
            elif "timeout" in err.lower() or "time" in err.lower():
                bucket = "1B_EMPTY_PATCH_TIMEOUT"
            else:
                bucket = "1C_EMPTY_PATCH_NO_EDIT"
            detail = err[:140] or "empty_diff"
        elif "Failed to apply agent patch" in err or "Failed to apply agent patch" in test_log:
            bucket = "2_PATCH_APPLY_FAILED"
            detail = err[:140]
        elif gold_files and not (agent_files & gold_files):
            bucket = "3_WRONG_FILE_LOCALIZED"
            detail = f"edited={sorted(agent_files)[:3]} vs gold={sorted(gold_files)[:3]}"
        elif gold_files and not gold_files.issubset(agent_files):
            bucket = "4_PARTIAL_MULTIFILE_MISS"
            missed = sorted(gold_files - agent_files)
            detail = f"missed={missed[:3]} | {extract_test_failure_reason(test_log)}"
        else:
            reason = extract_test_failure_reason(test_log)
            if trace["called_submit"] and isinstance(calls_used, (int, float)) and calls_used <= 18:
                bucket = "5A_RIGHT_FILE_PREMATURE_FALSE_GREEN"
            else:
                bucket = "5B_RIGHT_FILE_WRONG_LOGIC_OR_EDGE"
            detail = reason

        buckets[bucket] += 1
        failure_rows.append((bucket, tid, repo, calls_used, trace["first_edit_call"], trace["called_submit"], detail))

    total = len(results)
    resolved_n = buckets["0_RESOLVED"]
    print("=" * 78)
    print(f"SWEGEMMA FAILURE-BUCKET REPORT  ({resolved_n}/{total} = {100*resolved_n/total:.1f}% resolved)")
    print("=" * 78)

    print("\n[Per-Repo Resolution]")
    for r, n in sorted(repo_total.items()):
        print(f"  {r:20s}: {repo_resolved[r]:2d}/{n:2d} ({100*repo_resolved[r]/n:.1f}%)")

    print("\n[Failure Buckets]")
    for b, cnt in sorted(buckets.items()):
        print(f"  {b:38s}: {cnt:3d}/{total} ({100*cnt/total:5.1f}%)")

    print("\n[Trajectory Telemetry]")
    if calls_used_list:
        print(f"  Tool calls/task : med={statistics.median(calls_used_list):.1f}, max={max(calls_used_list)}")
    if first_edit_list:
        print(f"  First edit call : med={statistics.median(first_edit_list):.1f}, max={max(first_edit_list)} (n={len(first_edit_list)} edited)")
    if latencies:
        print(f"  Elapsed sec/task: med={statistics.median(latencies):.0f}s, max={max(latencies):.0f}s")
    if thought_chars_all:
        print(f"  Thought chars   : med={statistics.median(thought_chars_all):.0f}, p90={sorted(thought_chars_all)[int(0.9*(len(thought_chars_all)-1))]:.0f}")
    print(f"  HTTP 400 tasks  : {len(http_400_tasks)} {http_400_tasks[:5]}")
    print(f"  MAX_TOKENS tasks: {len(max_tokens_tasks)} {max_tokens_tasks[:5]}")
    print(f"  Nudged tasks    : {nudged_tasks}/{total} | FileEditErrors total: {edit_errors_total}")
    print(f"  Tool call mix   : {dict(tool_totals.most_common())}")

    print(f"\n[Per-Task Failure Breakdown (first {args.max_examples})]")
    for b, tid, repo, calls, fedit, sub, det in sorted(failure_rows)[: args.max_examples]:
        print(f"  [{b}] {tid} (calls={calls}, edit@{fedit}, sub={sub}) -> {det}")


if __name__ == "__main__":
    main()
