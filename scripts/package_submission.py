#!/usr/bin/env python3
"""
package_submission.py
Validates the declarative agent configuration against the swegemma / adk-submission
contract (including !include directives, single base model rule, tool names, and
generation constraints) and bundles submission/ into submission.zip ready for Kaggle.
"""

from __future__ import annotations
import re
import sys
import zipfile
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError:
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

ALLOWED_EXTENSIONS = {".yaml", ".yml", ".md", ".txt", ".py", ".json", ".safetensors"}
MAX_TOTAL_SIZE_BYTES = 3 * 1024 * 1024 * 1024  # 3 GiB


def parse_yaml_with_includes(yaml_path: Path, root_dir: Path, depth: int = 0) -> dict[str, Any]:
    """Parses a YAML file supporting the sandboxed !include directive."""
    if depth > 10:
        raise ValueError(f"Include depth exceeded 10 at {yaml_path}")

    raw_text = yaml_path.read_text(encoding="utf-8")

    if yaml is not None:
        class IncludeLoader(yaml.SafeLoader):
            pass

        def include_constructor(loader: yaml.SafeLoader, node: yaml.Node) -> Any:
            rel_target = loader.construct_scalar(node).strip()
            if ".." in Path(rel_target).parts:
                pass  # relative within submission root is checked below
            target_path = (yaml_path.parent / rel_target).resolve()
            if not str(target_path).startswith(str(root_dir.resolve())):
                raise ValueError(f"PathTraversalError: !include '{rel_target}' escapes {root_dir}")
            if not target_path.is_file():
                raise FileNotFoundError(f"!include target does not exist: {target_path}")
            if target_path.suffix in {".md", ".txt"}:
                return target_path.read_text(encoding="utf-8")
            elif target_path.suffix in {".yaml", ".yml"}:
                return parse_yaml_with_includes(target_path, root_dir, depth + 1)
            raise ValueError(f"Unsupported !include file extension: {target_path.suffix}")

        IncludeLoader.add_constructor("!include", include_constructor)
        return yaml.load(raw_text, Loader=IncludeLoader)

    # Fallback lightweight parser when PyYAML is not installed in system Python
    result: dict[str, Any] = {}
    tools_list: list[Any] = []
    skills_list: list[str] = []
    in_tools = False
    in_skills = False
    current_agent_tool: dict[str, Any] | None = None

    for line in raw_text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue

        # Check !include directives anywhere in the file
        inc_match = re.search(r"!include\s+(\S+)", stripped)
        if inc_match:
            rel_target = inc_match.group(1)
            target_path = (yaml_path.parent / rel_target).resolve()
            if not str(target_path).startswith(str(root_dir.resolve())):
                raise ValueError(f"PathTraversalError: !include '{rel_target}' escapes {root_dir}")
            if not target_path.is_file():
                raise FileNotFoundError(f"!include target does not exist: {target_path}")
            key = stripped.split(":", 1)[0].strip()
            if target_path.suffix in {".md", ".txt"}:
                result[key] = target_path.read_text(encoding="utf-8")
            elif target_path.suffix in {".yaml", ".yml"}:
                result[key] = parse_yaml_with_includes(target_path, root_dir, depth + 1)
            continue

        if stripped == "tools:":
            in_tools = True
            in_skills = False
            continue

        if stripped == "skills:":
            in_skills = True
            in_tools = False
            continue

        if in_skills:
            if not line.startswith(" ") and not line.startswith("-"):
                in_skills = False
            elif stripped.startswith("- "):
                skills_list.append(stripped[2:].strip().strip('"').strip("'"))
                continue

        if in_tools:
            if not line.startswith(" ") and not line.startswith("-"):
                in_tools = False
            elif stripped.startswith("- agent_tool:"):
                current_agent_tool = {}
                tools_list.append({"agent_tool": current_agent_tool})
                continue
            elif stripped.startswith("- "):
                current_agent_tool = None
                tools_list.append(stripped[2:].strip())
                continue
            elif current_agent_tool is not None and ":" in stripped:
                k, v = stripped.split(":", 1)
                val: Any = v.strip().strip('"').strip("'")
                if val.lower() == "true":
                    val = True
                elif val.lower() == "false":
                    val = False
                current_agent_tool[k.strip()] = val
                continue

        if ":" in stripped and not line.startswith(" "):
            k, v = stripped.split(":", 1)
            val_str = v.strip().strip('"').strip("'")
            result[k.strip()] = val_str

    if tools_list:
        result["tools"] = tools_list
    if skills_list:
        result["skills"] = skills_list
    return result


def validate_agent_node(
    config: dict[str, Any],
    sub_dir: Path,
    declared_models: set[str],
    source_label: str,
) -> bool:
    name = config.get("name")
    if not name:
        print(f"❌ Error [{source_label}]: Missing required 'name' field")
        return False

    model = config.get("model")
    if not model:
        print(f"❌ Error [{source_label}]: Missing required 'model' field")
        return False
    declared_models.add(model)

    if model not in ALLOWED_MODELS:
        print(f"❌ Error [{source_label}]: Model '{model}' is not in ALLOWED_MODELS: {ALLOWED_MODELS}")
        return False

    instruction = config.get("instruction")
    if not instruction or not isinstance(instruction, str):
        print(f"❌ Error [{source_label}]: Missing or empty 'instruction' prompt")
        return False

    # Check tools and recursive agent_tools
    tools = config.get("tools", [])
    for t in tools:
        if isinstance(t, str):
            if t not in ALLOWED_TOOLS:
                print(f"❌ Error [{source_label}]: Tool '{t}' is not in host ToolRegistry: {ALLOWED_TOOLS}")
                return False
        elif isinstance(t, dict) and "agent_tool" in t:
            at = t["agent_tool"]
            cfg_rel = at.get("config_path")
            if not cfg_rel:
                print(f"❌ Error [{source_label}]: agent_tool missing 'config_path'")
                return False
            sub_path = (sub_dir / cfg_rel).resolve()
            if not sub_path.is_file():
                print(f"❌ Error [{source_label}]: agent_tool config_path '{cfg_rel}' does not exist")
                return False
            sub_cfg = parse_yaml_with_includes(sub_path, sub_dir)
            if not validate_agent_node(sub_cfg, sub_dir, declared_models, cfg_rel):
                return False
        else:
            print(f"❌ Error [{source_label}]: Unrecognized tool entry: {t}")
            return False

    # Validate ADK skills directories & SKILL.md frontmatter
    skills = config.get("skills", [])
    for skill_rel in skills:
        skill_dir = (sub_dir / skill_rel).resolve()
        if not str(skill_dir).startswith(str(sub_dir.resolve())):
            print(f"❌ Error [{source_label}]: Skill path '{skill_rel}' escapes submission root")
            return False
        if not skill_dir.is_dir():
            print(f"❌ Error [{source_label}]: Skill directory '{skill_rel}' does not exist")
            return False
        dir_name = skill_dir.name
        if not re.match(r"^[a-z0-9]+(-[a-z0-9]+)*$", dir_name):
            print(f"❌ Error [{source_label}]: Skill directory '{dir_name}' must be strict kebab-case")
            return False
        skill_md = skill_dir / "SKILL.md"
        if not skill_md.is_file():
            print(f"❌ Error [{source_label}]: Missing SKILL.md in '{skill_rel}'")
            return False
        md_text = skill_md.read_text(encoding="utf-8")
        if not md_text.startswith("---\n"):
            print(f"❌ Error [{source_label}]: '{skill_rel}/SKILL.md' must start with YAML frontmatter '---'")
            return False
        fm_end = md_text.find("\n---\n", 4)
        if fm_end == -1:
            print(f"❌ Error [{source_label}]: '{skill_rel}/SKILL.md' missing closing '---' frontmatter")
            return False
        fm_block = md_text[4:fm_end]
        m_name = re.search(r"^name:\s*(\S+)\s*$", fm_block, re.M)
        m_desc = re.search(r"^description:\s*(.+)$", fm_block, re.M)
        if not m_name or m_name.group(1).strip('"').strip("'") != dir_name:
            print(f"❌ Error [{source_label}]: '{skill_rel}/SKILL.md' frontmatter name must match folder '{dir_name}'")
            return False
        if not m_desc or m_desc.group(1).strip() in {">-", "|", ">"}:
            print(f"❌ Error [{source_label}]: '{skill_rel}/SKILL.md' must have a single-line description")
            return False

    return True


def validate_submission(sub_dir: Path) -> bool:
    root_candidates = [
        p for p in [
            sub_dir / "agent.yaml",
            sub_dir / "agent.yml",
            sub_dir / "root_agent.yaml",
            sub_dir / "root_agent.yml",
        ]
        if p.is_file()
    ]
    if len(root_candidates) == 0:
        print(f"❌ Error: Missing root config (agent.yaml) in {sub_dir}")
        return False
    if len(root_candidates) > 1:
        print(f"❌ Error: Multiple root configs found: {root_candidates}")
        return False

    # Verify file extensions and total size
    total_bytes = 0
    for p in sub_dir.rglob("*"):
        if p.name.startswith("."):
            continue
        if p.is_symlink():
            print(f"❌ Error: Symlinks are forbidden in submissions: {p}")
            return False
        if p.is_file():
            total_bytes += p.stat().st_size
            if p.suffix not in ALLOWED_EXTENSIONS:
                print(f"❌ Error: Disallowed file extension '{p.suffix}' at {p.relative_to(sub_dir)}")
                return False

    if total_bytes >= MAX_TOTAL_SIZE_BYTES:
        print(f"❌ Error: Total unpacked size ({total_bytes:,} bytes) exceeds 3 GiB limit")
        return False

    try:
        root_cfg = parse_yaml_with_includes(root_candidates[0], sub_dir)
    except Exception as exc:
        print(f"❌ Error parsing YAML / !include directives: {exc}")
        return False

    declared_models: set[str] = set()
    if not validate_agent_node(root_cfg, sub_dir, declared_models, "agent.yaml"):
        return False

    # Single Base Model Rule check across all YAML files in submission
    if len(declared_models) != 1:
        print(f"❌ Error: Single Base Model Rule violated. Found models: {declared_models}")
        return False

    print(f"✅ All swegemma / adk-submission validation checks passed! (Base model: {next(iter(declared_models))})")
    return True


def build_zip(sub_dir: Path, output_zip: Path) -> None:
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


def main() -> None:
    root_dir = Path(__file__).resolve().parent.parent
    sub_dir = root_dir / "submission"
    output_zip = root_dir / "submission.zip"

    if not validate_submission(sub_dir):
        sys.exit(1)

    build_zip(sub_dir, output_zip)


if __name__ == "__main__":
    main()
