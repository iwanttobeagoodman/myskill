#!/usr/bin/env python3
"""Collect concise context for repairing a generated mobile task.

Examples:
  python collect_repair_context.py --repo /path/to/repo --task /path/to/task.py
  python collect_repair_context.py --output-root /path/to/pipeline_output_v1 --feature "发送文本消息"
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import re
from pathlib import Path
from typing import Any


def read_text(path: Path, limit: int | None = None) -> str:
    text = path.read_text(encoding="utf-8", errors="replace")
    return text if limit is None else text[:limit]


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8", errors="replace"))


def py_string_assignments(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    except SyntaxError:
        return out
    names = {
        "ATOMIC_FEATURE_NAME", "PROJECT_PREFIX", "DIFFICULTY", "TASK_ID",
        "PACKAGE_NAME", "APP_DISPLAY_NAME", "DB_FILENAME", "TARGET_DB_PATH",
        "DEFAULT_LOGIN_PHONE", "DEFAULT_LOGIN_PASSWORD", "goal", "relevant_information",
    }
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            value = node.value
            if isinstance(value, ast.Constant) and isinstance(value.value, str):
                for target in node.targets:
                    if isinstance(target, ast.Name) and target.id in names:
                        out[target.id] = value.value
        elif isinstance(node, ast.AnnAssign):
            target = node.target
            value = node.value
            if isinstance(target, ast.Name) and target.id in names and isinstance(value, ast.Constant) and isinstance(value.value, str):
                out[target.id] = value.value
    return out


def find_output_root(task: Path | None, output_root: Path | None) -> Path | None:
    if output_root:
        return output_root.resolve()
    if not task:
        return None
    p = task.resolve()
    for parent in [p.parent, *p.parents]:
        if (parent / "atomic_docs").is_dir() and (parent / "verify_tasks").is_dir():
            return parent
    # task is often <output_root>/verify_tasks/single/foo.py
    for parent in p.parents:
        if parent.name == "verify_tasks" and (parent.parent / "atomic_docs").is_dir():
            return parent.parent
    return None


def find_repo(root: Path | None, explicit: Path | None) -> Path | None:
    if explicit:
        return explicit.resolve()
    if root:
        p = root.resolve()
        for parent in [p, *p.parents]:
            if (parent / "gyms" / "run_pipeline.py").exists():
                return parent
    cwd = Path.cwd().resolve()
    for parent in [cwd, *cwd.parents]:
        if (parent / "gyms" / "run_pipeline.py").exists():
            return parent
    return None


def rows_from_doc(path: Path, key: str, value: str) -> list[dict[str, Any]]:
    if not path.exists() or not value:
        return []
    data = load_json(path)
    rows = data.get("rows", []) if isinstance(data, dict) else data if isinstance(data, list) else []
    return [r for r in rows if isinstance(r, dict) and str(r.get(key) or "").strip() == value]


def rows_containing(path: Path, needles: list[str], max_rows: int = 8) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    data = load_json(path)
    rows = data.get("rows", []) if isinstance(data, dict) else data if isinstance(data, list) else []
    norm_needles = [n.lower() for n in needles if n]
    out = []
    for r in rows:
        if not isinstance(r, dict):
            continue
        blob = json.dumps(r, ensure_ascii=False).lower()
        if any(n in blob for n in norm_needles):
            out.append(r)
            if len(out) >= max_rows:
                break
    return out


def cache_hits(layer: Any, needles: list[str], max_hits: int = 12) -> list[Any]:
    hits: list[Any] = []
    norm_needles = [n.lower() for n in needles if n]
    if not norm_needles:
        return hits
    def walk(x: Any) -> None:
        if len(hits) >= max_hits:
            return
        if isinstance(x, dict):
            blob = json.dumps(x, ensure_ascii=False).lower()
            if any(n in blob for n in norm_needles):
                hits.append(x)
                return
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(layer)
    return hits


def grep_source(repo: Path | None, needles: list[str], max_hits: int = 20) -> list[str]:
    if not repo:
        return []
    src = repo / "gyms"
    # Prefer app source under known outputs is not always local. Use repo search for docs/pipeline only if cheap.
    roots = [repo / "gyms" / "mockapps_docs", repo / "gyms"]
    hits: list[str] = []
    for root in roots:
        if not root.exists():
            continue
        for p in root.rglob("*"):
            if len(hits) >= max_hits:
                return hits
            if not p.is_file() or p.suffix.lower() not in {".md", ".kt", ".java", ".json", ".py", ".sql"}:
                continue
            try:
                text = p.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            for n in needles:
                if n and n in text:
                    rel = p.relative_to(repo)
                    line_no = next((i for i, line in enumerate(text.splitlines(), 1) if n in line), 1)
                    hits.append(f"{rel}:{line_no}: contains {n!r}")
                    break
    return hits


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, help="label-agent-mobile_task_agent repo root")
    ap.add_argument("--output-root", type=Path, help="pipeline output root, e.g. gyms/<app>/pipeline_output_v1")
    ap.add_argument("--task", type=Path, help="generated task .py file")
    ap.add_argument("--feature", help="ATOMIC_FEATURE_NAME / 功能名称 if no task file is available")
    ap.add_argument("--max-task-chars", type=int, default=12000)
    args = ap.parse_args()

    task = args.task.resolve() if args.task else None
    output_root = find_output_root(task, args.output_root)
    repo = find_repo(output_root, args.repo)

    assignments: dict[str, str] = py_string_assignments(task) if task and task.exists() else {}
    feature = args.feature or assignments.get("ATOMIC_FEATURE_NAME", "")
    app_display = assignments.get("APP_DISPLAY_NAME", "")

    report: dict[str, Any] = {
        "paths": {
            "repo": str(repo) if repo else None,
            "output_root": str(output_root) if output_root else None,
            "task": str(task) if task else None,
        },
        "task_constants": assignments,
        "feature": feature,
        "recommended_files_to_read": [],
        "atomic_docs": {},
        "layer_cache_hits": {},
        "mockapps_readme": None,
        "source_or_doc_hits": [],
    }

    if task and task.exists():
        report["task_excerpt"] = read_text(task, args.max_task_chars)
        report["recommended_files_to_read"].append(str(task))

    if output_root:
        atomic_dir = output_root / "atomic_docs"
        paths = {
            "atomic": atomic_dir / "atomic_function_points.json",
            "verify": atomic_dir / "verify_atomic_function_points.json",
            "init": atomic_dir / "init_atomic_function_points.json",
        }
        for name, p in paths.items():
            if p.exists():
                report["recommended_files_to_read"].append(str(p))
        atomic_rows = rows_from_doc(paths["atomic"], "功能名称", feature)
        report["atomic_docs"]["atomic_rows"] = atomic_rows
        report["atomic_docs"]["verify_rows"] = rows_from_doc(paths["verify"], "功能名称", feature)
        desc = atomic_rows[0].get("变更说明", "") if atomic_rows else ""
        table_key = atomic_rows[0].get("影响表", "") if atomic_rows else ""
        report["atomic_docs"]["init_rows"] = rows_containing(paths["init"], [feature, desc, table_key])

        needles = [feature, desc, table_key, assignments.get("TARGET_DB_PATH", ""), assignments.get("DB_FILENAME", "")]
        for i in (1, 2, 3):
            p = output_root / ".layer_cache" / f"layer{i}.json"
            if p.exists():
                report["recommended_files_to_read"].append(str(p))
                try:
                    report["layer_cache_hits"][f"layer{i}"] = cache_hits(load_json(p), needles)
                except Exception as e:  # noqa: BLE001
                    report["layer_cache_hits"][f"layer{i}_error"] = str(e)

    if repo:
        if app_display:
            readme = repo / "gyms" / "mockapps_docs" / app_display / "README.md"
            if readme.exists():
                report["mockapps_readme"] = str(readme)
                report["recommended_files_to_read"].append(str(readme))
        report["recommended_files_to_read"].extend([
            str(repo / "gyms" / "run_pipeline.py"),
            str(repo / "gyms" / "RUN_PIPELINE_USAGE.md"),
            str(repo / "skills" / "public" / "task-authoring" / "SKILL.md"),
            str(repo / "skills" / "public" / "atomic-feature-gen" / "SKILL.md"),
        ])
        report["source_or_doc_hits"] = grep_source(repo, [feature, app_display, assignments.get("DB_FILENAME", "")])

    # Deduplicate recommended files preserving order.
    seen = set()
    deduped = []
    for p in report["recommended_files_to_read"]:
        if p and p not in seen and Path(p).exists():
            seen.add(p)
            deduped.append(p)
    report["recommended_files_to_read"] = deduped

    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
