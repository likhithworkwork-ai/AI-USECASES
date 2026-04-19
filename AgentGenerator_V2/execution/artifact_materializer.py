from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Tuple

from state.project_state import ProjectState, TaskResult


class ArtifactMaterializer:
    def __init__(self, base_dir: Path | None = None) -> None:
        self.base_dir = base_dir or Path("outputs") / "generated_projects"
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def ensure_project_dir(self, state: ProjectState) -> Path:
        if state.build_root_dir:
            path = Path(state.build_root_dir)
            path.mkdir(parents=True, exist_ok=True)
            return path

        slug = self._slugify(state.client_request)[:48] or "generated_app"
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        project_dir = self.base_dir / f"{slug}_{ts}"
        project_dir.mkdir(parents=True, exist_ok=True)
        state.build_root_dir = str(project_dir.resolve())
        return project_dir

    def materialize_from_result(self, state: ProjectState, result: TaskResult) -> List[str]:
        project_dir = self.ensure_project_dir(state)
        artifacts = self._extract_artifacts(result)
        written: List[str] = []
        for rel_path, content in artifacts:
            safe = self._safe_rel_path(rel_path)
            if not safe:
                continue
            target = project_dir / safe
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
            written.append(str(target.resolve()))
        state.materialized_files.extend([w for w in written if w not in state.materialized_files])
        return written

    def write_run_helpers(self, state: ProjectState) -> None:
        if not state.build_root_dir:
            return

        root = Path(state.build_root_dir)
        self.prepare_runnable_project(state)
        runnable_dir = self._resolve_runnable_dir(root)
        state.runnable_dir = str(runnable_dir.resolve())
        run_txt = root / "RUN_APP.txt"
        run_md = root / "HOW_TO_RUN.md"
        run_ps1 = root / "run_app.ps1"
        run_bat = root / "run_app.bat"

        node_projects = self._discover_node_projects(root)
        if node_projects:
            if len(node_projects) == 1:
                project = node_projects[0]
                rel = project["relative_dir"]
                scripts = project["scripts"]
                preferred = "npm run dev" if "dev" in scripts else ("npm start" if "start" in scripts else "npm run build")
                run_txt.write_text(
                    "Detected Node project.\n"
                    f"Project directory: {rel}\n"
                    "Run these commands in that folder:\n"
                    "1) npm install\n"
                    f"2) {preferred}\n",
                    encoding="utf-8",
                )
                run_ps1.write_text(
                    f"Set-Location \"{project['dir']}\"\n"
                    "npm install\n"
                    f"{preferred}\n",
                    encoding="utf-8",
                )
                run_bat.write_text(
                    "@echo off\r\n"
                    f"cd /d \"{project['dir']}\"\r\n"
                    "npm install\r\n"
                    f"{preferred}\r\n",
                    encoding="utf-8",
                )
                run_md.write_text(
                    self._build_single_node_run_guide(root=root, project=project, preferred_command=preferred),
                    encoding="utf-8",
                )
            else:
                lines = ["Detected multi-package Node project.", ""]
                ps_lines = [f'Set-Location "{root}"', 'Write-Host "Detected multi-package Node project."', ""]
                bat_lines = ['@echo off', f'cd /d "{root}"', 'echo Detected multi-package Node project.', ""]
                for project in node_projects:
                    rel = project["relative_dir"]
                    scripts = project["scripts"]
                    lines.append(f"[{rel}]")
                    lines.append("npm install")
                    if "dev" in scripts:
                        lines.append("npm run dev")
                    elif "start" in scripts:
                        lines.append("npm start")
                    elif "build" in scripts:
                        lines.append("npm run build")
                    else:
                        available = ", ".join(sorted(scripts.keys())) if scripts else "none"
                        lines.append(f"No standard run script. Available scripts: {available}")
                    lines.append("")
                    ps_lines.append(f'Write-Host "[{rel}]"')
                    ps_lines.append('Write-Host "npm install"')
                    if "dev" in scripts:
                        ps_lines.append('Write-Host "npm run dev"')
                    elif "start" in scripts:
                        ps_lines.append('Write-Host "npm start"')
                    elif "build" in scripts:
                        ps_lines.append('Write-Host "npm run build"')
                    else:
                        available = ", ".join(sorted(scripts.keys())) if scripts else "none"
                        ps_lines.append(f'Write-Host "Available scripts: {available}"')
                    ps_lines.append("")
                    bat_lines.append(f"echo [{rel}]")
                    bat_lines.append("echo npm install")
                    if "dev" in scripts:
                        bat_lines.append("echo npm run dev")
                    elif "start" in scripts:
                        bat_lines.append("echo npm start")
                    elif "build" in scripts:
                        bat_lines.append("echo npm run build")
                    else:
                        available = ", ".join(sorted(scripts.keys())) if scripts else "none"
                        bat_lines.append(f"echo Available scripts: {available}")
                    bat_lines.append("")
                run_txt.write_text("\n".join(lines).strip() + "\n", encoding="utf-8")
                run_md.write_text(
                    self._build_multi_node_run_guide(root=root, projects=node_projects),
                    encoding="utf-8",
                )
                run_ps1.write_text("\n".join(ps_lines).strip() + "\n", encoding="utf-8")
                run_bat.write_text("\r\n".join(bat_lines).strip() + "\r\n", encoding="utf-8")
        else:
            py_entry = self._detect_python_entrypoint(runnable_dir)
            if py_entry is not None:
                run_txt.write_text(
                    "Detected Python project.\n"
                    f"Entrypoint: {py_entry.name}\n"
                    "Run this command in the project directory:\n"
                    f"python {py_entry.name}\n",
                    encoding="utf-8",
                )
                run_ps1.write_text(
                    f"Set-Location \"{runnable_dir}\"\n"
                    f"python {py_entry.name}\n",
                    encoding="utf-8",
                )
                run_bat.write_text(
                    "@echo off\r\n"
                    f"cd /d \"{runnable_dir}\"\r\n"
                    f"python {py_entry.name}\r\n",
                    encoding="utf-8",
                )
                run_md.write_text(
                    self._build_python_run_guide(root=root, runnable_dir=runnable_dir, py_entry=py_entry),
                    encoding="utf-8",
                )
            else:
                run_txt.write_text(
                    "No package.json or Python entrypoint detected. Inspect files and run framework-specific commands.\n",
                    encoding="utf-8",
                )
                run_md.write_text(
                    self._build_unknown_run_guide(root=root, runnable_dir=runnable_dir),
                    encoding="utf-8",
                )

    def smoke_run_if_possible(self, state: ProjectState, timeout_sec: int = 240) -> None:
        if not state.build_root_dir:
            state.run_status = "not_attempted"
            return

        root = Path(state.build_root_dir)
        self.prepare_runnable_project(state)
        runnable_dir = self._resolve_runnable_dir(root)
        state.runnable_dir = str(runnable_dir.resolve())
        log_path = root / "run_log.txt"
        state.run_log_path = str(log_path.resolve())

        lines: List[str] = [f"Runnable dir: {runnable_dir}"]
        node_projects = self._discover_node_projects(root)
        if not node_projects:
            py_entry = self._detect_python_entrypoint(runnable_dir)
            if py_entry is None:
                state.run_status = "skipped_no_known_project_type"
                log_path.write_text(
                    "Skipped: package.json and Python entrypoint not found in build root or first-level subfolder.\n",
                    encoding="utf-8",
                )
                return
            self._python_smoke_check(runnable_dir, py_entry, lines, timeout_sec, state)
            log_path.write_text("\n".join(lines), encoding="utf-8")
            return

        try:
            build_targets = [p for p in node_projects if "build" in p["scripts"]]
            targets = build_targets or node_projects
            overall_ok = True

            for project in targets:
                project_dir = project["dir"]
                rel = project["relative_dir"]
                lines.append(f"=== node project: {rel} ===")

                install = subprocess.run(
                    ["npm", "install"],
                    cwd=project_dir,
                    capture_output=True,
                    text=True,
                    timeout=timeout_sec,
                    check=False,
                    shell=False,
                )
                lines.append("=== npm install ===")
                lines.append(install.stdout or "")
                lines.append(install.stderr or "")
                if install.returncode != 0:
                    overall_ok = False
                    lines.append(f"Install failed with code {install.returncode}")
                    continue

                if "build" not in project["scripts"]:
                    lines.append("No build script in this package; skipped build validation.")
                    continue

                build_ok = False
                for attempt in range(1, 4):
                    build = subprocess.run(
                        ["npm", "run", "build"],
                        cwd=project_dir,
                        capture_output=True,
                        text=True,
                        timeout=timeout_sec,
                        check=False,
                        shell=False,
                    )
                    lines.append(f"=== npm run build (attempt {attempt}) ===")
                    lines.append(build.stdout or "")
                    lines.append(build.stderr or "")

                    if build.returncode == 0:
                        build_ok = True
                        break

                    jsx_fixed = self._attempt_autofix_jsx_in_js_extension(
                        runnable_dir=project_dir,
                        build_output=f"{build.stdout}\n{build.stderr}",
                    )
                    if jsx_fixed:
                        lines.append(f"Auto-fix applied for JSX-in-.js files: {jsx_fixed}")

                    fixed = self._attempt_autofix_missing_imports(
                        runnable_dir=project_dir,
                        build_output=f"{build.stdout}\n{build.stderr}",
                    )
                    if not fixed:
                        if jsx_fixed:
                            continue
                        break
                    lines.append(f"Auto-fix applied for {len(fixed)} missing import(s): {fixed}")

                if not build_ok:
                    overall_ok = False

            if build_targets:
                state.run_status = "build_ok" if overall_ok else "build_failed_after_autofix"
            else:
                state.run_status = "node_projects_detected_no_build_script"
        except FileNotFoundError:
            state.run_status = "npm_not_found"
            lines.append("npm command not found in PATH.")
        except subprocess.TimeoutExpired:
            state.run_status = "timeout"
            lines.append("Timeout while running npm commands.")

        log_path.write_text("\n".join(lines), encoding="utf-8")

    def _python_smoke_check(
        self,
        runnable_dir: Path,
        py_entry: Path,
        lines: List[str],
        timeout_sec: int,
        state: ProjectState,
    ) -> None:
        py_files = sorted([p.name for p in runnable_dir.glob("*.py") if p.is_file()])
        if not py_files:
            state.run_status = "python_no_files"
            lines.append("No Python files found for compile check.")
            return

        try:
            cmd = [sys.executable, "-m", "py_compile", *py_files]
            result = subprocess.run(
                cmd,
                cwd=runnable_dir,
                capture_output=True,
                text=True,
                timeout=timeout_sec,
                check=False,
                shell=False,
            )
            lines.append(f"=== python smoke check ({' '.join(cmd)}) ===")
            lines.append(result.stdout or "")
            lines.append(result.stderr or "")
            if result.returncode == 0:
                state.run_status = "python_compile_ok"
                lines.append(f"Entrypoint detected: {py_entry.name}")
            else:
                state.run_status = f"python_compile_failed_{result.returncode}"
        except FileNotFoundError:
            state.run_status = "python_not_found"
            lines.append("Python executable not found.")
        except subprocess.TimeoutExpired:
            state.run_status = "timeout"
            lines.append("Timeout while running Python smoke check.")

    def prepare_runnable_project(self, state: ProjectState) -> None:
        if not state.build_root_dir:
            return
        root = Path(state.build_root_dir)
        src_dir = root / "src"
        if not src_dir.exists():
            return

        # Normalize JSX files early so Vite can parse them.
        self._normalize_jsx_extensions(root)

        # Accept common React entry filenames agents might produce.
        app_candidates = [
            src_dir / "App.jsx",
            src_dir / "App.tsx",
            src_dir / "App.js",
            src_dir / "App.ts",
        ]
        app_file = next((p for p in app_candidates if p.exists()), None)
        if app_file is None:
            return

        # If agents only produced src files (no scaffold), synthesize a minimal Vite scaffold.
        if not (root / "package.json").exists():
            (root / "public").mkdir(parents=True, exist_ok=True)
            (root / "index.html").write_text(
                "<!doctype html>\n"
                "<html lang=\"en\">\n"
                "  <head>\n"
                "    <meta charset=\"UTF-8\" />\n"
                "    <meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\" />\n"
                "    <title>Generated App</title>\n"
                "  </head>\n"
                "  <body>\n"
                "    <div id=\"root\"></div>\n"
                "    <script type=\"module\" src=\"/src/main.jsx\"></script>\n"
                "  </body>\n"
                "</html>\n",
                encoding="utf-8",
            )
            (root / "package.json").write_text(
                json.dumps(
                    {
                        "name": "generated-app",
                        "private": True,
                        "version": "0.0.0",
                        "type": "module",
                        "scripts": {
                            "dev": "vite",
                            "build": "vite build",
                            "preview": "vite preview",
                        },
                        "dependencies": {"react": "^18.3.1", "react-dom": "^18.3.1"},
                        "devDependencies": {"vite": "^5.4.0", "@vitejs/plugin-react": "^4.3.1"},
                    },
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )
            (root / "vite.config.js").write_text(
                "import { defineConfig } from 'vite';\n"
                "import react from '@vitejs/plugin-react';\n\n"
                "export default defineConfig({\n"
                "  plugins: [react()],\n"
                "});\n",
                 encoding="utf-8",
             )

        main_jsx = src_dir / "main.jsx"
        if not main_jsx.exists():
            # Prefer .jsx if present; otherwise import whatever app entry exists.
            app_import = "./App.jsx" if (src_dir / "App.jsx").exists() else f"./{app_file.name}"
            main_jsx.write_text(
                "import React from 'react';\n"
                "import ReactDOM from 'react-dom/client';\n"
                f"import App from '{app_import}';\n"
                "import './index.css';\n\n"
                "ReactDOM.createRoot(document.getElementById('root')).render(\n"
                "  <React.StrictMode>\n"
                "    <App />\n"
                "  </React.StrictMode>,\n"
                ");\n",
                encoding="utf-8",
            )
        index_css = src_dir / "index.css"
        if not index_css.exists():
            index_css.write_text("body { margin: 0; font-family: Arial, sans-serif; }\n", encoding="utf-8")

    def _normalize_jsx_extensions(self, root: Path) -> List[str]:
        """
        Vite's React plugin expects JSX to live in .jsx/.tsx files.
        Some agents output JSX inside .js files, which breaks build.
        Normalize those extensions and rewrite imports when safe.
        """
        src_dir = root / "src"
        if not src_dir.exists():
            return []

        renamed: List[Tuple[Path, Path]] = []
        changed: List[str] = []

        for js_file in list(src_dir.rglob("*.js")):
            try:
                text = js_file.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            if not self._looks_like_jsx(text):
                continue
            jsx_file = js_file.with_suffix(".jsx")
            if jsx_file.exists():
                # Don't clobber existing .jsx; leave as-is.
                continue
            js_file.rename(jsx_file)
            renamed.append((js_file, jsx_file))
            changed.append(str(jsx_file.relative_to(root)).replace("\\", "/"))

        for ts_file in list(src_dir.rglob("*.ts")):
            try:
                text = ts_file.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            if not self._looks_like_jsx(text):
                continue
            tsx_file = ts_file.with_suffix(".tsx")
            if tsx_file.exists():
                continue
            ts_file.rename(tsx_file)
            renamed.append((ts_file, tsx_file))
            changed.append(str(tsx_file.relative_to(root)).replace("\\", "/"))

        if renamed:
            self._rewrite_imports_for_renames(root, renamed)
        return changed

    @staticmethod
    def _looks_like_jsx(text: str) -> bool:
        # A cheap heuristic; good enough for JSX-in-.js detection.
        return bool(re.search(r"<[A-Za-z][^>]*>|</[A-Za-z]+>", text or ""))

    @staticmethod
    def _rewrite_imports_for_renames(root: Path, renames: List[Tuple[Path, Path]]) -> None:
        # Only rewrite explicit .js/.ts import specifiers.
        src_files = []
        for ext in ("*.js", "*.jsx", "*.ts", "*.tsx"):
            src_files.extend(list(root.rglob(ext)))

        for src in src_files:
            try:
                text = src.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            new_text = text
            for old_path, new_path in renames:
                old_no_ext = old_path.with_suffix("")
                # Replace relative path imports that explicitly use .js/.ts.
                rel = ArtifactMaterializer._relative_import(src.parent, old_no_ext)
                new_text = new_text.replace(rel + ".js", rel + ".jsx")
                new_text = new_text.replace(rel + ".ts", rel + ".tsx")
            if new_text != text:
                src.write_text(new_text, encoding="utf-8")

    @staticmethod
    def _relative_import(from_dir: Path, to_path_no_ext: Path) -> str:
        try:
            rel = to_path_no_ext.relative_to(from_dir)
            rel_str = str(rel).replace("\\", "/")
        except ValueError:
            rel_str = str(Path(os.path.relpath(to_path_no_ext, from_dir))).replace("\\", "/")
        if not rel_str.startswith("."):
            rel_str = "./" + rel_str
        return rel_str

    def _attempt_autofix_jsx_in_js_extension(self, runnable_dir: Path, build_output: str) -> List[str]:
        out = build_output or ""
        if "make sure to name the file with the .jsx or .tsx extension" not in out and "invalid JS syntax" not in out:
            return []
        root = runnable_dir
        return self._normalize_jsx_extensions(root)

    @staticmethod
    def _resolve_runnable_dir(root: Path) -> Path:
        if (root / "package.json").exists():
            return root

        candidates = sorted(
            [p for p in root.iterdir() if p.is_dir() and (p / "package.json").exists()],
            key=lambda p: len(str(p)),
        )
        return candidates[0] if candidates else root

    @staticmethod
    def _read_package_scripts(package_json: Path) -> dict[str, str]:
        try:
            data = json.loads(package_json.read_text(encoding="utf-8", errors="ignore"))
        except Exception:
            return {}
        scripts = data.get("scripts", {})
        return scripts if isinstance(scripts, dict) else {}

    def _discover_node_projects(self, root: Path) -> List[dict]:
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

        out: List[dict] = []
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
                rel = str(directory.resolve().relative_to(root.resolve())).replace("\\", "/") or "."
            except Exception:
                rel = str(directory)
            out.append(
                {
                    "dir": directory,
                    "relative_dir": rel,
                    "scripts": self._read_package_scripts(package_json),
                }
            )
        return out

    def _attempt_autofix_missing_imports(self, runnable_dir: Path, build_output: str) -> List[str]:
        pattern = re.compile(r'Failed to resolve import "([^"]+)" from "([^"]+)"')
        matches = pattern.findall(build_output)
        created: List[str] = []

        for imp, src in matches:
            target = self._resolve_import_target(runnable_dir, imp, src)
            if target is None or target.exists():
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            existing = self._find_best_existing_file(runnable_dir, target.name)
            if existing is not None and existing.exists():
                target.write_text(existing.read_text(encoding="utf-8", errors="ignore"), encoding="utf-8")
            else:
                target.write_text(self._placeholder_content(target), encoding="utf-8")
            created.append(str(target.resolve()))
        return created

    @staticmethod
    def _find_best_existing_file(runnable_dir: Path, filename: str) -> Path | None:
        src = runnable_dir / "src"
        if not src.exists():
            return None
        matches = [p for p in src.rglob(filename) if p.is_file()]
        if not matches:
            return None
        matches.sort(key=lambda p: (0 if "components" in [part.lower() for part in p.parts] else 1, len(str(p))))
        return matches[0]

    @staticmethod
    def _resolve_import_target(runnable_dir: Path, import_path: str, source_path: str) -> Path | None:
        if import_path.startswith("/"):
            return runnable_dir / "public" / import_path.lstrip("/")
        if import_path.startswith("."):
            src = Path(source_path)
            if src.is_absolute():
                try:
                    src.relative_to(runnable_dir.resolve())
                except ValueError:
                    src = runnable_dir / "src" / src.name
            else:
                src = runnable_dir / source_path
            target = (src.parent / import_path).resolve()
            try:
                target.relative_to(runnable_dir.resolve())
            except ValueError:
                return None
            return target
        return None

    @staticmethod
    def _placeholder_content(path: Path) -> str:
        suffix = path.suffix.lower()
        if suffix == ".svg":
            return (
                "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"120\" height=\"120\" viewBox=\"0 0 120 120\">"
                "<rect width=\"120\" height=\"120\" fill=\"#f3f4f6\"/>"
                "<text x=\"10\" y=\"64\" fill=\"#6b7280\" font-size=\"12\">placeholder</text>"
                "</svg>\n"
            )
        if suffix == ".css":
            return "/* auto-generated placeholder */\n"
        if suffix in {".js", ".jsx", ".ts", ".tsx"}:
            return "// auto-generated placeholder\nexport default {};\n"
        if suffix == ".json":
            return "{}\n"
        return ""

    @staticmethod
    def _extract_artifacts(result: TaskResult) -> List[Tuple[str, str]]:
        payload = result.raw_payload or {}
        if not payload:
            payload = ArtifactMaterializer._best_effort_json_parse(result.output)

        artifacts: Dict[str, str] = {}
        if not isinstance(payload, dict):
            return []

        file_contents = payload.get("file_contents")
        if isinstance(file_contents, dict):
            for path, content in file_contents.items():
                artifacts[str(path)] = ArtifactMaterializer._strip_code_fence(str(content))

        key_files = payload.get("key_file_contents_after_cleanup")
        if isinstance(key_files, dict):
            for path, content in key_files.items():
                artifacts[str(path)] = ArtifactMaterializer._strip_code_fence(str(content))

        file_created = payload.get("file_created")
        component_code = payload.get("component_code")
        if isinstance(file_created, str) and component_code is not None:
            artifacts[file_created] = ArtifactMaterializer._strip_code_fence(str(component_code))

        file_updated = payload.get("file_updated")
        if isinstance(file_updated, str) and component_code is not None:
            artifacts[file_updated] = ArtifactMaterializer._strip_code_fence(str(component_code))

        output = payload.get("output")
        if isinstance(output, dict):
            inner = TaskResult(
                task_id=result.task_id,
                agent_id=result.agent_id,
                status=result.status,
                output="",
                confidence=result.confidence,
                raw_payload=output,
            )
            for path, content in ArtifactMaterializer._extract_artifacts(inner):
                artifacts[path] = content

        return [(path, content) for path, content in artifacts.items() if content.strip()]

    @staticmethod
    def _best_effort_json_parse(text: str) -> Dict:
        if not text:
            return {}
        try:
            data = json.loads(text)
            return data if isinstance(data, dict) else {}
        except json.JSONDecodeError:
            match = re.search(r"\{[\s\S]*\}", text)
            if not match:
                return {}
            try:
                data = json.loads(match.group(0))
                return data if isinstance(data, dict) else {}
            except json.JSONDecodeError:
                return {}

    @staticmethod
    def _strip_code_fence(content: str) -> str:
        text = content.strip()
        if text.startswith("```") and text.endswith("```"):
            lines = text.splitlines()
            if len(lines) >= 3:
                return "\n".join(lines[1:-1]).strip() + "\n"
        return content

    @staticmethod
    def _safe_rel_path(path: str) -> str:
        normalized = path.replace("\\", "/").lstrip("/")
        parts = [p for p in normalized.split("/") if p and p != "."]
        if any(p == ".." for p in parts):
            return ""
        return "/".join(parts)

    @staticmethod
    def _slugify(text: str) -> str:
        clean = re.sub(r"[^a-zA-Z0-9]+", "-", text.strip().lower())
        clean = clean.strip("-")
        return clean or "generated-app"

    @staticmethod
    def _detect_python_entrypoint(runnable_dir: Path) -> Path | None:
        preferred = ["main.py", "app.py", "snake_game.py"]
        for name in preferred:
            candidate = runnable_dir / name
            if candidate.exists():
                return candidate
        py_files = sorted([p for p in runnable_dir.glob("*.py") if p.is_file()], key=lambda p: len(p.name))
        return py_files[0] if py_files else None

    @staticmethod
    def _relative_display(root: Path, target: Path) -> str:
        try:
            rel = target.resolve().relative_to(root.resolve())
            rel_str = str(rel).replace("\\", "/")
            return rel_str or "."
        except Exception:
            return str(target)

    def _common_files_for_dir(self, directory: Path) -> List[str]:
        files: List[str] = []
        preferred = [
            directory / "package.json",
            directory / "vite.config.ts",
            directory / "vite.config.js",
            directory / "tsconfig.json",
            directory / "src" / "main.tsx",
            directory / "src" / "main.jsx",
            directory / "src" / "App.tsx",
            directory / "src" / "App.jsx",
            directory / "src" / "App.ts",
            directory / "src" / "App.js",
            directory / "src" / "server.js",
            directory / "src" / "server.ts",
            directory / "main.py",
            directory / "app.py",
            directory / "snake_game.py",
        ]
        for path in preferred:
            if path.exists():
                files.append(path.name if path.parent == directory else str(path.relative_to(directory)).replace("\\", "/"))
        return files[:8]

    def _build_single_node_run_guide(self, *, root: Path, project: dict, preferred_command: str) -> str:
        project_dir: Path = project["dir"]
        rel = project["relative_dir"]
        scripts = project["scripts"]
        files = self._common_files_for_dir(project_dir)
        lines = [
            "# How To Run This Application",
            "",
            "## Detected Project Type",
            "Single-package Node/React application",
            "",
            "## Project Folder",
            f"- Root generated folder: `{root}`",
            f"- Run the app from: `{rel}`",
            "",
            "## Commands",
            "```powershell",
            f"cd \"{project_dir}\"",
            "npm install",
            preferred_command,
            "```",
            "",
            "## Available Scripts",
        ]
        if scripts:
            lines.extend([f"- `{name}`: `{cmd}`" for name, cmd in sorted(scripts.items())])
        else:
            lines.append("- No scripts found in `package.json`.")
        lines.extend(["", "## Key Files"])
        if files:
            lines.extend([f"- `{file}`" for file in files])
        else:
            lines.append("- No common entry files were detected.")
        lines.extend(
            [
                "",
                "## Notes",
                "- If `npm run dev` exists, use that for local development.",
                "- If only `npm start` exists, the app may be configured as a backend or production-style entrypoint.",
            ]
        )
        return "\n".join(lines).strip() + "\n"

    def _build_multi_node_run_guide(self, *, root: Path, projects: List[dict]) -> str:
        lines = [
            "# How To Run This Application",
            "",
            "## Detected Project Type",
            "Multi-package Node application",
            "",
            "## Root Generated Folder",
            f"`{root}`",
            "",
            "## Packages And Commands",
        ]
        for project in projects:
            project_dir: Path = project["dir"]
            rel = project["relative_dir"]
            scripts = project["scripts"]
            preferred = "npm run dev" if "dev" in scripts else ("npm start" if "start" in scripts else ("npm run build" if "build" in scripts else "npm run"))
            files = self._common_files_for_dir(project_dir)
            lines.extend(
                [
                    f"### `{rel}`",
                    "```powershell",
                    f"cd \"{project_dir}\"",
                    "npm install",
                    preferred,
                    "```",
                    "",
                    "Available scripts:",
                ]
            )
            if scripts:
                lines.extend([f"- `{name}`: `{cmd}`" for name, cmd in sorted(scripts.items())])
            else:
                lines.append("- No scripts found in `package.json`.")
            lines.append("")
            lines.append("Key files:")
            if files:
                lines.extend([f"- `{file}`" for file in files])
            else:
                lines.append("- No common entry files were detected.")
            lines.append("")
        lines.extend(
            [
                "## Notes",
                "- Full-stack projects often have separate backend and frontend folders.",
                "- Run commands inside the package folder that owns the relevant `package.json`.",
            ]
        )
        return "\n".join(lines).strip() + "\n"

    def _build_python_run_guide(self, *, root: Path, runnable_dir: Path, py_entry: Path) -> str:
        files = self._common_files_for_dir(runnable_dir)
        rel = self._relative_display(root, runnable_dir)
        lines = [
            "# How To Run This Application",
            "",
            "## Detected Project Type",
            "Python application",
            "",
            "## Project Folder",
            f"- Root generated folder: `{root}`",
            f"- Run the app from: `{rel}`",
            "",
            "## Commands",
            "```powershell",
            f"cd \"{runnable_dir}\"",
            f"python {py_entry.name}",
            "```",
            "",
            "## Key Files",
        ]
        if files:
            lines.extend([f"- `{file}`" for file in files])
        else:
            lines.append(f"- `{py_entry.name}`")
        lines.extend(
            [
                "",
                "## Notes",
                "- If the project needs dependencies, install them first using its requirements file if present.",
            ]
        )
        return "\n".join(lines).strip() + "\n"

    def _build_unknown_run_guide(self, *, root: Path, runnable_dir: Path) -> str:
        rel = self._relative_display(root, runnable_dir)
        return (
            "# How To Run This Application\n\n"
            "## Status\n"
            "The tool could not confidently detect a standard Node or Python entrypoint.\n\n"
            "## Inspect These Locations\n"
            f"- Root generated folder: `{root}`\n"
            f"- Suggested folder to inspect first: `{rel}`\n\n"
            "## What To Look For\n"
            "- `package.json` for Node-based apps\n"
            "- `main.py`, `app.py`, or another Python entry file for Python apps\n"
            "- framework config files such as `vite.config.*`, `requirements.txt`, or `docker-compose.yml`\n"
        )
