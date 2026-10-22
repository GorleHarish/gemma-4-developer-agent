#!/usr/bin/env python3
"""
benchmark_agent.py
Automated benchmark harness to measure agent performance across multiple SWE tasks:
- Tool call formatting accuracy (Syntax Pass Rate)
- Symbol & file localization accuracy
- Trajectory completion rate (submit_patch reached)
- Average latency per turn
"""

from __future__ import annotations
import argparse
import json
import re
import sys
import time
import urllib.request
import urllib.error
from pathlib import Path

def call_local_llm(base_url: str, model: str, messages: list[dict], max_tokens: int = 512) -> str:
    url = f"{base_url.rstrip('/')}/chat/completions"
    payload = {
        "model": model,
        "messages": messages,
        "temperature": 0.1,
        "max_tokens": max_tokens,
        "stop": ["</tool_call>", "</execute>"],
    }
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        res = json.loads(resp.read().decode("utf-8"))
        return res["choices"][0]["message"]["content"]

def parse_tool_call(text: str) -> dict | None:
    match = re.search(r"<tool_call>\s*(\{.*?\})\s*</tool_call>", text, re.DOTALL)
    if not match:
        json_match = re.search(r"```(?:json)?\s*(\{\s*\"name\".*?\})\s*```", text, re.DOTALL)
        if json_match:
            try:
                data = json.loads(json_match.group(1))
                return normalize_call(data)
            except json.JSONDecodeError:
                pass
        return None
    try:
        data = json.loads(match.group(1))
        return normalize_call(data)
    except json.JSONDecodeError:
        return {"error": "Invalid JSON in <tool_call>"}

def normalize_call(data: dict) -> dict:
    if "arguments" in data and isinstance(data["arguments"], dict):
        return data
    name = data.get("name")
    args = {k: v for k, v in data.items() if k != "name"}
    return {"name": name, "arguments": args}

def evaluate_single_task(task: dict, model: str, base_url: str, sys_prompt: str, max_turns: int = 3) -> dict:
    task_id = task["instance_id"]
    print(f"\n▶ Evaluating: {task_id} ({task['repo']})")

    messages = [
        {"role": "system", "content": sys_prompt},
        {
            "role": "user",
            "content": f"Repo: {task['repo']}\nProblem Statement:\n{task['problem_statement']}\nLocate the bug and fix it.",
        },
    ]

    valid_tool_calls = 0
    total_turns = 0
    latencies = []
    localized = False
    submitted = False

    for turn in range(1, max_turns + 1):
        total_turns += 1
        t0 = time.time()
        try:
            raw_resp = call_local_llm(base_url, model, messages)
        except Exception as e:
            print(f"   Turn {turn}: LLM error: {e}")
            break
        lat = time.time() - t0
        latencies.append(lat)

        if "<tool_call>" in raw_resp and "</tool_call>" not in raw_resp:
            raw_resp += "\n</tool_call>"

        call = parse_tool_call(raw_resp)
        if call and "name" in call:
            valid_tool_calls += 1
            t_name = call["name"]
            t_args = call.get("arguments", {})
            print(f"   Turn {turn}: {t_name}({json.dumps(t_args)[:45]}...) [{lat:.1f}s]")

            # Check if expected symbols/files are in query
            args_str = json.dumps(t_args).lower()
            for sym in task.get("expected_symbols", []):
                if sym.lower() in args_str:
                    localized = True

            if t_name == "submit_patch":
                submitted = True
                break

            # Mock sandbox response
            messages.append({"role": "assistant", "content": raw_resp})
            mock_res = f"Symbols found: {task.get('expected_symbols')}. Target: {task.get('target_file')}"
            messages.append({"role": "user", "content": f"Tool output: {mock_res}\nNext step?"})
        else:
            print(f"   Turn {turn}: No valid tool call [{lat:.1f}s]")
            messages.append({"role": "assistant", "content": raw_resp})
            messages.append({"role": "user", "content": "Please emit a valid <tool_call> block."})

    syntax_rate = (valid_tool_calls / total_turns * 100) if total_turns else 0.0
    avg_lat = sum(latencies) / len(latencies) if latencies else 0.0

    return {
        "task_id": task_id,
        "turns": total_turns,
        "valid_calls": valid_tool_calls,
        "syntax_rate": syntax_rate,
        "localized": localized,
        "submitted": submitted,
        "avg_latency": avg_lat,
    }

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", type=str, default="gemma4:e2b-it-qat")
    parser.add_argument("--base-url", type=str, default="http://127.0.0.1:11434/v1")
    parser.add_argument("--tasks-file", type=str, default="data/benchmark_tasks.json")
    parser.add_argument("--max-turns", type=int, default=2)
    args = parser.parse_args()

    root_dir = Path(__file__).resolve().parent.parent
    sub_dir = root_dir / "submission"
    sys_prompt = (sub_dir / "prompts" / "system.md").read_text(encoding="utf-8")
    tasks = json.loads((root_dir / args.tasks_file).read_text(encoding="utf-8"))

    print("=" * 65)
    print(f"📊 BENCHMARKING AGENT PERFORMANCE ({len(tasks)} Tasks)")
    print(f"🧠 Model: {args.model}")
    print("=" * 65)

    results = []
    for t in tasks:
        r = evaluate_single_task(t, args.model, args.base_url, sys_prompt, max_turns=args.max_turns)
        results.append(r)

    # Print Scoreboard
    print("\n" + "=" * 75)
    print("📋 AGENT PERFORMANCE SCOREBOARD")
    print("=" * 75)
    print(f"{'Task ID':<26} | {'Syntax%':<8} | {'Loc%':<6} | {'Sub%':<6} | {'Turns':<5} | {'Avg Lat':<8}")
    print("-" * 75)

    total_syntax = 0.0
    total_loc = 0
    total_sub = 0
    total_lats = []

    for r in results:
        total_syntax += r["syntax_rate"]
        if r["localized"]: total_loc += 1
        if r["submitted"]: total_sub += 1
        total_lats.append(r["avg_latency"])
        loc_str = "✓" if r["localized"] else "✗"
        sub_str = "✓" if r["submitted"] else "✗"
        print(f"{r['task_id']:<26} | {r['syntax_rate']:>6.1f}%  | {loc_str:^6} | {sub_str:^6} | {r['turns']:^5} | {r['avg_latency']:>5.1f}s")

    n = len(results)
    avg_syntax = total_syntax / n
    loc_rate = (total_loc / n) * 100
    sub_rate = (total_sub / n) * 100
    mean_lat = sum(total_lats) / len(total_lats)

    print("-" * 75)
    print(f"OVERALL SUMMARY:")
    print(f"• Tool Call Syntax Accuracy : {avg_syntax:.1f}%")
    print(f"• Problem Localization Rate : {loc_rate:.1f}% ({total_loc}/{n})")
    print(f"• Task Completion Rate      : {sub_rate:.1f}% ({total_sub}/{n})")
    print(f"• Average Latency per Turn  : {mean_lat:.1f}s")
    print("=" * 75)

if __name__ == "__main__":
    main()
