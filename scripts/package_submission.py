#!/usr/bin/env python3
"""
package_submission.py
Validates the declarative agent configuration and bundles submission/ into submission.zip
ready for upload to Kaggle.
"""

import sys
import zipfile
from pathlib import Path

try:
    import yaml
except ImportError:
    print("Warning: PyYAML not installed. Install via: pip install pyyaml")
    yaml = None

ALLOWED_MODELS = {
    "gemma-4-31b-it-qat-w4a16-ct",
    "gemma-4-12b-it-qat-w4a16-ct",
    "gemma-4-e4b-it-qat-w4a16-ct",
    "gemma-4-e2b-it-qat-w4a16-ct",
}

ALLOWED_TOOLS = {
    "read_file",
    "edit_file",
    "write_file",
    "run_command",
    "get_status",
    "submit_patch",
    "get_code_neighbors",
    "get_code_subgraph",
    "search_similar_code",
}

def validate_submission(sub_dir: Path) -> bool:
    agent_yaml = sub_dir / "agent.yaml"
    if not agent_yaml.is_file():
        print(f"❌ Error: Missing root configuration at {agent_yaml}")
        return False

    if yaml is None:
        print("⚠️ Skipping deep schema validation (PyYAML missing). Creating archive...")
        return True

    with open(agent_yaml, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)

    # 1. Model check
    model = data.get("model")
    if model not in ALLOWED_MODELS:
        print(f"⚠️ Warning: Model '{model}' is not in standard competition set: {ALLOWED_MODELS}")

    # 2. System prompt check
    sys_prompt = data.get("system_prompt")
    if not sys_prompt or not (sub_dir / sys_prompt).is_file():
        print(f"❌ Error: system_prompt path '{sys_prompt}' does not exist inside submission/")
        return False

    # 3. Sampling config check
    sampling = data.get("sampling_config")
    if sampling and not (sub_dir / sampling).is_file():
        print(f"❌ Error: sampling_config path '{sampling}' does not exist inside submission/")
        return False

    # 4. Sub-agents check
    sub_agents = data.get("sub_agents", {})
    for role, path_str in sub_agents.items():
        sub_path = sub_dir / path_str
        if not sub_path.is_file():
            print(f"❌ Error: sub_agent '{role}' path '{path_str}' does not exist inside submission/")
            return False

    # 5. Tools whitelist check
    tools = data.get("tools", [])
    unknown_tools = set(tools) - ALLOWED_TOOLS
    if unknown_tools:
        print(f"⚠️ Warning: Found unrecognized tools not in host ToolRegistry: {unknown_tools}")

    print("✅ All validation checks passed!")
    return True

def build_zip(sub_dir: Path, output_zip: Path):
    print(f"\n📦 Packaging '{sub_dir}' into '{output_zip}'...")
    count = 0
    with zipfile.ZipFile(output_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(sub_dir.rglob("*")):
            if p.is_file() and not p.name.startswith("."):
                rel_path = p.relative_to(sub_dir)
                zf.write(p, arcname=rel_path)
                print(f"   + {rel_path} ({p.stat().st_size:,} bytes)")
                count += 1

    size_kb = output_zip.stat().st_size / 1024
    print(f"\n🎉 Successfully created '{output_zip.name}' ({count} files, {size_kb:.1f} KB)")
    print("👉 Upload this archive to the Kaggle Gemma 4 Developer Agent competition!")

def main():
    root_dir = Path(__file__).resolve().parent.parent
    sub_dir = root_dir / "submission"
    output_zip = root_dir / "submission.zip"

    if not validate_submission(sub_dir):
        sys.exit(1)

    build_zip(sub_dir, output_zip)

if __name__ == "__main__":
    main()
