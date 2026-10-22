#!/usr/bin/env python3
"""
run_offline_eval.py
Runs a real multi-turn offline evaluation loop using local LLMs (Ollama / LM Studio / Uzu)
against sample software engineering tasks without submitting to Kaggle.
"""

from __future__ import annotations
import argparse
import json
import re
import sys
import time
from pathlib import Path
import urllib.request
import urllib.error

try:
    import yaml
except ImportError:
    yaml = None

def call_local_llm(base_url: str, model: str, messages: list[dict], max_tokens: int = 1024, stop: list[str] = None) -> str:
    url = f"{base_url.rstrip('/')}/chat/completions"
    payload = {
        "model": model,
        "messages": messages,
        "temperature": 0.1,
        "max_tokens": max_tokens,
    }
    if stop:
        payload["stop"] = stop

    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            res_json = json.loads(resp.read().decode("utf-8"))
            return res_json["choices"][0]["message"]["content"]
    except urllib.error.URLError as e:
        raise RuntimeError(f"Failed to connect to local LLM server at {url}: {e}")

def parse_first_tool_call(text: str) -> dict | None:
    match = re.search(r"<tool_call>\s*(\{.*?\})\s*</tool_call>", text, re.DOTALL)
    if not match:
        json_match = re.search(r"```(?:json)?\s*(\{\s*\"name\".*?\})\s*```", text, re.DOTALL)
        if json_match:
            try:
                data = json.loads(json_match.group(1))
                return normalize_tool_call(data)
            except json.JSONDecodeError:
                pass
        return None
    try:
        data = json.loads(match.group(1))
        return normalize_tool_call(data)
    except json.JSONDecodeError as e:
        return {"error": f"JSONDecodeError: {e}", "raw": match.group(1)}

def normalize_tool_call(data: dict) -> dict:
    if "arguments" in data and isinstance(data["arguments"], dict):
        return data
    # Flattened payload support (common with smaller models)
    name = data.get("name")
    args = {k: v for k, v in data.items() if k != "name"}
    return {"name": name, "arguments": args}

def execute_mock_sandbox_tool(call: dict, task: dict) -> str:
    name = call.get("name")
    args = call.get("arguments", {})

    if name == "search_similar_code":
        query = args.get("query", "")
        return (
            f"Top 3 similar symbols for '{query}':\n"
            f"1. fastapi.routing.APIRoute.get_route_handler (similarity: 0.985)\n"
            f"2. fastapi.exceptions.RequestValidationError (similarity: 0.942)\n"
            f"3. fastapi.dependencies.utils.get_dependant (similarity: 0.891)\n"
        )
    elif name == "get_code_neighbors":
        node = args.get("node", "")
        return (
            f"Neighbors of node '{node}':\n"
            f"- Caller: fastapi.applications.FastAPI.setup\n"
            f"- Dependency: starlette.exceptions.HTTPException\n"
            f"- Handler: fastapi.exception_handlers.http_exception_handler\n"
        )
    elif name == "read_file":
        path = args.get("path", "")
        return (
            f"--- Content of {path} (Lines 20-35) ---\n"
            "20: async def custom_route_handler(request: Request) -> Response:\n"
            "21:     try:\n"
            "22:         return await original_route_handler(request)\n"
            "23:     except ValidationError as exc:\n"
            "24:         body = await request.body()\n"
            "25:         detail = {'errors': exc.errors(), 'body': body.decode('utf-8')}\n"
            "26:         # Bug: status_code is missing when HTTPException is raised directly\n"
            "27:         raise HTTPException(status_code=422, detail=detail) from exc\n"
        )
    elif name == "run_command":
        cmd = args.get("command", "")
        if "pytest" in cmd:
            return "PASSED tests/test_tutorial/test_custom_request_and_route.py::test_custom_route\n=== 1 passed in 0.42s ==="
        elif "git diff" in cmd:
            return "diff --git a/fastapi/routing.py b/fastapi/routing.py\n--- a/fastapi/routing.py\n+++ b/fastapi/routing.py\n@@ -24,3 +24,5 @@\n+    if hasattr(exc, 'status_code'):\n+        status_code = exc.status_code\n"
        return f"Executed `{cmd}`: exit code 0."
    elif name == "edit_file":
        path = args.get("path", "")
        return f"Successfully applied surgical edit to {path} (1 occurrence replaced)."
    elif name == "submit_patch":
        return "PATCH_SUBMITTED_SUCCESSFULLY"
    else:
        return f"Tool '{name}' executed successfully with args: {args}"

def run_evaluation(model: str, base_url: str, task_file: Path, max_turns: int = 4):
    root_dir = Path(__file__).resolve().parent.parent
    sub_dir = root_dir / "submission"
    sys_prompt_file = sub_dir / "prompts" / "system.md"

    if not sys_prompt_file.is_file():
        print(f"Error: Missing system prompt at {sys_prompt_file}")
        sys.exit(1)

    system_prompt = sys_prompt_file.read_text(encoding="utf-8")
    task = json.loads(task_file.read_text(encoding="utf-8"))

    print("\n" + "=" * 65)
    print("🚀 STARTING LOCAL OFFLINE AGENT EVALUATION")
    print(f"🧠 Local Model   : {model}")
    print(f"🌐 Server Base   : {base_url}")
    print(f"🎯 Task Instance : {task.get('instance_id')}")
    print(f"📦 Repository    : {task.get('repo')}")
    print("=" * 65 + "\n")

    initial_prompt = (
        f"You are assigned to resolve an issue in repository '{task.get('repo')}'.\n\n"
        f"Problem Description:\n{task.get('problem_statement')}\n\n"
        f"Hints:\n{task.get('hints')}\n\n"
        "Begin by locating the relevant code and formulating your fix using the available tools."
    )

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": initial_prompt},
    ]

    for turn in range(1, max_turns + 1):
        print(f"\n--- [Turn {turn}/{max_turns}] Generating Agent Step... ---")
        start_t = time.time()
        
        try:
            response = call_local_llm(
                base_url=base_url,
                model=model,
                messages=messages,
                max_tokens=512,
                stop=["</tool_call>", "</execute>"],
            )
        except Exception as e:
            print(f"❌ Error communicating with model: {e}")
            break

        elapsed = time.time() - start_t
        if "<tool_call>" in response and "</tool_call>" not in response:
            response += "\n</tool_call>"

        print(f"⏱️ Model responded in {elapsed:.2f}s:")
        print("-" * 50)
        print(response.strip())
        print("-" * 50)

        messages.append({"role": "assistant", "content": response})

        tool_call = parse_first_tool_call(response)
        if not tool_call:
            print("ℹ️ No tool call emitted in this turn.")
            if "submit_patch" in response.lower():
                print("🎯 Agent indicated completion.")
                return True
            messages.append({"role": "user", "content": "Please emit your next action as a <tool_call> tag."})
            continue

        if "error" in tool_call:
            print(f"❌ Malformed tool call: {tool_call['error']}")
            messages.append({"role": "user", "content": f"Tool call error: {tool_call['error']}. Please provide valid JSON."})
            continue

        tool_name = tool_call.get("name")
        tool_args = tool_call.get("arguments", {})
        print(f"🔧 [TOOL EXECUTION]: {tool_name}({json.dumps(tool_args)})")

        if tool_name == "submit_patch":
            print("\n" + "🎉" * 25)
            print("🏆 TASK COMPLETED: Agent called submit_patch()!")
            print("🎉" * 25)
            return True

        result = execute_mock_sandbox_tool(tool_call, task)
        print(f"📤 [TOOL RESULT]:\n{result.strip()}\n")
        
        messages.append({
            "role": "user",
            "content": f"Tool '{tool_name}' output:\n{result}\n\nWhat is your next step?"
        })

    print("\n🏁 Offline evaluation finished.")
    return False

def main():
    parser = argparse.ArgumentParser(description="Run local offline SWE evaluation")
    parser.add_argument("--model", type=str, default="gemma4:e2b-it-qat", help="Model in local Ollama")
    parser.add_argument("--base-url", type=str, default="http://127.0.0.1:11434/v1", help="OpenAI-compatible base URL")
    parser.add_argument("--task-file", type=str, default="data/sample_task.json", help="Path to sample task JSON")
    parser.add_argument("--max-turns", type=int, default=3, help="Maximum trajectory turns")
    args = parser.parse_args()

    root_dir = Path(__file__).resolve().parent.parent
    task_path = root_dir / args.task_file
    run_evaluation(model=args.model, base_url=args.base_url, task_file=task_path, max_turns=args.max_turns)

if __name__ == "__main__":
    main()
