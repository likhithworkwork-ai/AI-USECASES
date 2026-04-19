from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List


def collect_project_diagnostics(runnable_dir: Path, issue_text: str) -> Dict[str, Any]:
    issue_text = issue_text or ""
    diagnostics: Dict[str, Any] = {
        "runnable_dir": str(runnable_dir.resolve()),
        "project_type": "unknown",
        "node_runtime": _read_command_version(["node", "-v"]),
        "npm_runtime": _read_command_version(["npm", "-v"]),
        "node_packages": [],
        "python_files": [],
        "issue_signals": _extract_issue_signals(issue_text),
        "filesystem_checks": [],
    }

    node_packages = _discover_node_packages(runnable_dir)
    if node_packages:
        diagnostics["project_type"] = "node"
        diagnostics["node_packages"] = node_packages
    else:
        py_files = sorted([p.name for p in runnable_dir.glob("*.py") if p.is_file()])
        if py_files:
            diagnostics["project_type"] = "python"
            diagnostics["python_files"] = py_files[:20]

    diagnostics["filesystem_checks"] = _perform_filesystem_checks(
        runnable_dir=runnable_dir,
        signals=diagnostics["issue_signals"],
    )
    diagnostics["summary"] = _summarize_diagnostics(diagnostics)
    return diagnostics


def _read_command_version(command: List[str]) -> str:
    try:
        out = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
            shell=False,
        )
        text = (out.stdout or out.stderr or "").strip()
        return text.splitlines()[0].strip() if text else "unavailable"
    except Exception:
        return "unavailable"


def _discover_node_packages(root: Path) -> List[Dict[str, Any]]:
    candidates = [root]
    try:
        candidates.extend(
            [
                p
                for p in root.iterdir()
                if p.is_dir() and p.name not in {"node_modules", ".git", "dist", "build", "__pycache__"}
            ]
        )
    except FileNotFoundError:
        return []

    found: List[Dict[str, Any]] = []
    seen: set[str] = set()
    for directory in candidates:
        package_json = directory / "package.json"
        if not package_json.exists():
            continue
        resolved = str(directory.resolve())
        if resolved in seen:
            continue
        seen.add(resolved)
        try:
            data = json.loads(package_json.read_text(encoding="utf-8", errors="ignore"))
        except Exception:
            data = {}
        scripts = data.get("scripts", {}) if isinstance(data.get("scripts"), dict) else {}
        dependencies = data.get("dependencies", {}) if isinstance(data.get("dependencies"), dict) else {}
        dev_dependencies = data.get("devDependencies", {}) if isinstance(data.get("devDependencies"), dict) else {}
        try:
            rel = str(directory.resolve().relative_to(root.resolve())).replace("\\", "/") or "."
        except Exception:
            rel = str(directory)
        found.append(
            {
                "relative_dir": rel,
                "has_node_modules": (directory / "node_modules").exists(),
                "scripts": scripts,
                "dependency_names": sorted(list(dependencies.keys()))[:30],
                "dev_dependency_names": sorted(list(dev_dependencies.keys()))[:30],
            }
        )
    return found


def _extract_issue_signals(issue_text: str) -> Dict[str, Any]:
    signals: Dict[str, Any] = {}

    missing_module = re.search(r"Cannot find module ['\"]([^'\"]+)['\"]", issue_text)
    if missing_module:
        signals["missing_module"] = missing_module.group(1)

    failed_import = re.search(r'Failed to resolve import "([^"]+)" from "([^"]+)"', issue_text)
    if failed_import:
        signals["failed_import"] = {
            "import_path": failed_import.group(1),
            "source_path": failed_import.group(2),
        }

    missing_script = re.search(r'Missing script:\s*"([^"]+)"', issue_text)
    if missing_script:
        signals["missing_script"] = missing_script.group(1)

    require_stack = re.findall(r"^[ \t]*'([^']+)'", issue_text, flags=re.MULTILINE)
    if require_stack:
        signals["require_stack"] = require_stack[:12]

    file_paths = re.findall(r"([A-Za-z]:\\[^\r\n]+)", issue_text)
    if file_paths:
        signals["paths_in_issue"] = file_paths[:20]

    build_errors = _extract_build_errors(issue_text)
    if build_errors:
        signals["build_errors"] = build_errors
        failing_files = []
        for item in build_errors:
            source_path = str(item.get("source_path", "")).strip()
            if source_path:
                failing_files.append(source_path)
        if failing_files:
            signals["failing_source_files"] = failing_files[:20]

    return signals


def _extract_build_errors(issue_text: str) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    if not issue_text:
        return out

    # CRA/Webpack style:
    # ERROR in ./src/App.js ... Can't resolve './logo.svg'
    cra_pattern = re.compile(
        r"ERROR in\s+(?P<source>\./[^\s]+).*?Can't resolve '(?P<import>[^']+)'",
        flags=re.IGNORECASE | re.DOTALL,
    )
    for match in cra_pattern.finditer(issue_text):
        out.append(
            {
                "kind": "webpack_module_not_found",
                "source_path": match.group("source"),
                "import_path": match.group("import"),
            }
        )

    # Vite style:
    # Failed to resolve import "x" from "src/App.tsx"
    vite_pattern = re.compile(r'Failed to resolve import "(?P<import>[^"]+)" from "(?P<source>[^"]+)"')
    for match in vite_pattern.finditer(issue_text):
        out.append(
            {
                "kind": "vite_import_not_found",
                "source_path": match.group("source"),
                "import_path": match.group("import"),
            }
        )

    deduped: List[Dict[str, Any]] = []
    seen: set[str] = set()
    for item in out:
        key = json.dumps(item, sort_keys=True)
        if key in seen:
            continue
        seen.add(key)
        deduped.append(item)
    return deduped


def _perform_filesystem_checks(runnable_dir: Path, signals: Dict[str, Any]) -> List[Dict[str, Any]]:
    checks: List[Dict[str, Any]] = []

    missing_script = str(signals.get("missing_script") or "").strip()
    if missing_script:
        for pkg in _discover_node_packages(runnable_dir):
            checks.append(
                {
                    "kind": "missing_script_lookup",
                    "package": pkg["relative_dir"],
                    "script": missing_script,
                    "present": missing_script in pkg.get("scripts", {}),
                    "available_scripts": sorted((pkg.get("scripts") or {}).keys()),
                }
            )

    failed_import = signals.get("failed_import")
    if isinstance(failed_import, dict):
        import_path = str(failed_import.get("import_path", "")).strip()
        source_path = str(failed_import.get("source_path", "")).strip()
        checks.append(_check_relative_resolution(runnable_dir, import_path, source_path, kind="vite_import_resolution"))

    build_errors = signals.get("build_errors")
    if isinstance(build_errors, list):
        for item in build_errors[:8]:
            if not isinstance(item, dict):
                continue
            import_path = str(item.get("import_path", "")).strip()
            source_path = str(item.get("source_path", "")).strip()
            if not import_path or not source_path:
                continue
            checks.append(
                _check_relative_resolution(
                    runnable_dir,
                    import_path,
                    source_path,
                    kind=str(item.get("kind") or "build_error_resolution"),
                )
            )

    missing_module = str(signals.get("missing_module") or "").strip()
    require_stack = signals.get("require_stack")
    if missing_module and isinstance(require_stack, list) and require_stack:
        checks.append(
            _check_relative_resolution(
                runnable_dir,
                missing_module,
                require_stack[0],
                kind="node_require_resolution",
            )
        )

    return checks


def _check_relative_resolution(runnable_dir: Path, import_path: str, source_path: str, *, kind: str) -> Dict[str, Any]:
    result: Dict[str, Any] = {
        "kind": kind,
        "import_path": import_path,
        "source_path": source_path,
        "source_exists": False,
        "candidate_paths": [],
    }
    if not import_path.startswith("."):
        result["note"] = "Non-relative import; check package dependency resolution."
        return result

    source = Path(source_path)
    if not source.is_absolute():
        source = runnable_dir / source
    result["source_exists"] = source.exists()
    if not source.exists():
        result["note"] = "Source file from stack trace does not exist locally."
        return result

    base = source.parent / import_path
    candidates = [
        base,
        base.with_suffix(".js"),
        base.with_suffix(".jsx"),
        base.with_suffix(".ts"),
        base.with_suffix(".tsx"),
        base.with_suffix(".json"),
        base / "index.js",
        base / "index.jsx",
        base / "index.ts",
        base / "index.tsx",
        base / "index.json",
    ]
    seen: set[str] = set()
    items: List[Dict[str, Any]] = []
    for candidate in candidates:
        key = str(candidate.resolve()) if candidate.exists() else str(candidate)
        if key in seen:
            continue
        seen.add(key)
        items.append(
            {
                "path": str(candidate),
                "exists": candidate.exists(),
                "is_dir": candidate.is_dir(),
            }
        )
    result["candidate_paths"] = items
    return result


def _summarize_diagnostics(diagnostics: Dict[str, Any]) -> List[str]:
    lines: List[str] = []
    project_type = diagnostics.get("project_type", "unknown")
    lines.append(f"Detected project type: {project_type}")

    node_runtime = diagnostics.get("node_runtime")
    npm_runtime = diagnostics.get("npm_runtime")
    if node_runtime and node_runtime != "unavailable":
        lines.append(f"Node runtime: {node_runtime}")
    if npm_runtime and npm_runtime != "unavailable":
        lines.append(f"npm runtime: {npm_runtime}")

    node_packages = diagnostics.get("node_packages", [])
    if isinstance(node_packages, list) and node_packages:
        for pkg in node_packages[:5]:
            rel = pkg.get("relative_dir", ".")
            scripts = ", ".join(sorted((pkg.get("scripts") or {}).keys())) or "none"
            has_nm = "yes" if pkg.get("has_node_modules") else "no"
            lines.append(f"Package `{rel}` scripts: {scripts}; node_modules: {has_nm}")

    for check in diagnostics.get("filesystem_checks", [])[:6]:
        if not isinstance(check, dict):
            continue
        kind = check.get("kind")
        if kind == "missing_script_lookup":
            pkg = check.get("package", ".")
            script = check.get("script", "")
            present = check.get("present")
            lines.append(f"Script `{script}` present in `{pkg}`: {present}")
        elif kind in {"vite_import_resolution", "node_require_resolution"}:
            existing = [item.get("path") for item in check.get("candidate_paths", []) if item.get("exists")]
            lines.append(f"{kind}: existing candidates for `{check.get('import_path','')}` -> {existing[:5] or ['none']}")
        elif "resolution" in str(kind):
            existing = [item.get("path") for item in check.get("candidate_paths", []) if item.get("exists")]
            lines.append(
                f"{kind}: source `{check.get('source_path','')}` candidates for `{check.get('import_path','')}` -> {existing[:5] or ['none']}"
            )

    return lines[:12]
