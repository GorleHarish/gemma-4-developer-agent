#!/usr/bin/env python3
"""
mock_local_eval.py
Local test harness for evaluating agent prompt assembly, tool schema validation,
and offline trajectory simulation on sample tasks without requiring multi-GPU clusters.
"""

import argparse
import json
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    yaml = None

def load_agent_config(sub_dir: Path) -> dict:
    agent_yaml = sub_dir / "agent.yaml"
    if not agent_yaml.is_file():
        raise FileNotFoundError(f"Missing {agent_yaml}")
    
    if yaml is None:
        return {"name": "Gemma4-Agent", "model": "gemma-4-31b-it-qat-w4a16-ct"}
        
    with open(agent_yaml, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

def parse_tool_calls(text: str) -> list[dict]:
    matches = re.findall(r"<tool_call>\s*(\{.*?\})\s*</tool_call>", text, re.DOTALL)
    parsed = []
    for m in matches:
        try:
            parsed.append(json.loads(m))
        except json.JSONDecodeError as e:
            parsed.append({"error": f"Invalid JSON: {e}", "raw": m})
    return parsed

def run_mock_turn(task: dict, config: dict, sub_dir: Path):
    print("=" * 60)
    print(f"🔬 Testing Agent on Task: {task.get('instance_id')}")
    print(f"📦 Target Model: {config.get('model')}")
    print(f"📂 Repository: {task.get('repo')}")
    print("=" * 60)

    # 1. Load System Prompt
    sys_prompt_path = sub_dir / config.get("system_prompt", "prompts/system.md")
    if sys_prompt_path.is_file():
        prompt_text = sys_prompt_path.read_text(encoding="utf-8")
        print(f"✓ System Prompt loaded ({len(prompt_text):,} characters)")
    else:
        print(f"⚠️ Warning: Could not find system prompt at {sys_prompt_path}")

    # 2. Simulate Initial Agent Context Assembly
    user_message = (
        f"You are tasked with fixing a bug in {task.get('repo')}.\n"
        f"Problem Statement:\n{task.get('problem_statement')}\n"
    )
    print(f"✓ Initial context formatted ({len(user_message):,} characters)")

    # 3. Simulated Model Output (testing tool parsing)
    simulated_model_output = (
        "I need to locate the route handler where HTTPException is handled.\n"
        "<tool_call>\n"
        '{"name": "search_similar_code", "arguments": {"query": "ValidationErrorLoggingRoute HTTPException", "repo_name": "'
        + task.get("repo", "fastapi/fastapi")
        + '"}}\n'
        "</tool_call>"
    )

    print("\n🤖 [Simulated Agent Output]:")
    print(simulated_model_output)

    # 4. Parse Tool Calls
    calls = parse_tool_calls(simulated_model_output)
    print(f"\n🔍 Parsed Tool Calls ({len(calls)} detected):")
    for idx, c in enumerate(calls, 1):
        if "error" in c:
            print(f"   ❌ Call #{idx} failed parsing: {c['error']}")
        else:
            print(f"   ✓ Call #{idx}: tool='{c.get('name')}', args={c.get('arguments')}")

    print("\n✅ Mock evaluation loop completed successfully!")

def main():
    parser = argparse.ArgumentParser(description="Mock Local Evaluator for Gemma 4 Developer Agent")
    parser.add_argument("--task-file", type=str, default="data/sample_task.json", help="Path to sample task JSON")
    args = parser.parse_args()

    root_dir = Path(__file__).resolve().parent.parent
    sub_dir = root_dir / "submission"
    task_path = root_dir / args.task_file

    if not task_path.is_file():
        print(f"❌ Error: Task file not found at {task_path}")
        sys.exit(1)

    task = json.loads(task_path.read_text(encoding="utf-8"))
    config = load_agent_config(sub_dir)
    run_mock_turn(task, config, sub_dir)

if __name__ == "__main__":
    main()
