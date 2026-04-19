import json
import logging
import os
import re
import tempfile
import time
import uuid
import zipfile
from http.client import IncompleteRead
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from urllib import error as urllib_error
from urllib import request as urllib_request

from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from openpyxl import load_workbook
try:
    from huggingface_hub import InferenceClient
except ImportError:  # pragma: no cover
    InferenceClient = None

try:
    import xlrd
except ImportError:  # pragma: no cover
    xlrd = None

try:
    from oletools.olevba import VBA_Parser
except ImportError:  # pragma: no cover
    VBA_Parser = None


load_dotenv(Path(__file__).with_name(".env"))
OPENROUTER_API_URL = "https://openrouter.ai/api/v1/chat/completions"
logging.basicConfig(
    level=getattr(logging, os.getenv("LOG_LEVEL", "INFO").strip().upper(), logging.INFO),
    format="%(asctime)s %(levelname)s [macroapp] %(message)s",
)
logger = logging.getLogger("macroapp")

PROMPT_TEMPLATE = """### ROLE ###
You are a senior software engineer specializing in Excel macro analysis and system migration.

### TASK ###
Analyze the extracted workbook data and VBA code from Step 1 and derive the information required to build a full-stack application that can replace the Excel-based process.

### INPUT ###
The following payload is the direct output of Step 1 extraction code. Use only this extracted information as the source of truth.

Excel Data (JSON):
{excel_data}

VBA Code:
{vba_code}

### INSTRUCTIONS ###
Follow these steps strictly:

1. Understand the workbook structure from the extracted sheet data:
   - Infer what each sheet represents
   - Infer the relationships between sheets
   - Infer how users likely interact with the workbook
   - Use row counts, formulas, tables, merged cells, and defined names when helpful

2. Identify logical entities for backend/database design:
   - Convert sheets into database-like entities
   - Suggest a primary key
   - List important fields implied by the headers and sample data

3. Analyze VBA macros for business logic migration:
   - Extract macro name
   - Describe purpose
   - Identify inputs and outputs
   - Extract logic (conditions, loops, formulas)
   - Infer the user action or workflow each macro supports

4. Identify API mapping for a full-stack app:
   - Suggest backend APIs needed to replace the workbook flow
   - Map macro-driven actions to possible API endpoints
   - Mention request purpose for each API
   - Use realistic CRUD or workflow endpoints when appropriate

5. Extract business rules:
   - Conditions (if-else)
   - Calculations
   - Validations

6. Suggest frontend modules/screens needed for the application:
   - Forms
   - Tables/grids
   - Dashboards/reports
   - Action buttons or workflow triggers

7. Summarize the end-to-end application flow:
   - User input
   - Backend processing
   - Data persistence
   - Response/output shown back to the user

### OUTPUT FORMAT (STRICT) ###
Return ONLY valid JSON. No explanations.

{{
  "entities": [
    {{
      "name": "",
      "table_name": "",
      "primary_key": "",
      "fields": []
    }}
  ],
  "macros": [
    {{
      "name": "",
      "purpose": "",
      "inputs": [],
      "outputs": [],
      "logic": ""
    }}
  ],
  "api_mapping": [
    {{
      "name": "",
      "method": "",
      "endpoint": "",
      "purpose": ""
    }}
  ],
  "frontend_modules": [
    {{
      "name": "",
      "type": "",
      "purpose": ""
    }}
  ],
  "app_flow": [
    ""
  ],
  "business_rules": []
}}

### CONSTRAINTS ###
- Do NOT add extra fields
- Do NOT add explanations
- Do NOT skip any section
- If data is missing, return empty array []
- Ensure JSON is valid and parsable
"""

APP_BUILDER_PROMPT = """### ROLE ###
You are a lead full-stack engineer.

### TASK ###
Use the application analysis produced by Agent 1 to generate a build-ready MVP application design and code package.

### TARGET STACK ###
- Frontend: React
- Backend: Python FastAPI
- Database: SQLite3

### INPUT ###
The following JSON is the output from Agent 1 analysis. Use it as the source of truth.

Analysis JSON:
{analysis_json}

### INSTRUCTIONS ###
Build an MVP application that can replace the Excel workflow.

1. Convert the entities into a SQLite schema design.
2. Convert the API mapping and business rules into FastAPI endpoints and backend modules.
3. Convert the frontend modules and app flow into React components, pages, hooks or services, and routes.
4. Respect the business rules and macro intent when generating code.
5. Generate a realistic but concise project that is intended to run end to end after the developer installs dependencies and runs the provided commands.
6. Include all related dependent files that are typically required for the generated stack to start without obvious missing-file errors. This includes setup, entrypoint, dependency, configuration, schema, service, and shared utility files when needed.
7. Ensure backend, frontend, and database connectivity is explicit and consistent:
   - Frontend must call the backend endpoints defined in the generated API layer
   - Backend routes, request models, response models, and database operations must align with the entities and business rules
   - Database initialization or schema creation logic must match the generated backend
   - Use consistent names, ports, URLs, and file paths across all generated files
8. Generate the minimum required default files for each side when applicable, such as:
   - Frontend: package.json, src/main entry file, app/root component, API client/service, pages/components, and any required router/setup files
   - Backend: requirements.txt, main FastAPI entry file, routers/services/models or schemas as needed, and database connection/init files
   - Database: schema.sql and any startup initialization code needed by the backend
9. Avoid placeholder imports, fake references, or mentions of files that are not included in the output.
10. The result must be a coherent starter system that a developer can configure and run using the provided commands, even if some business details remain simplified.
11. In run_steps, include clear commands for:
   - backend dependency installation
   - frontend dependency installation
   - database initialization if needed
   - starting backend
   - starting frontend
12. If environment variables are required, include the related files such as .env.example and reference them consistently in the generated code.
13. Keep the implementation concise, but prefer completeness and runnable connectivity over brevity when there is a tradeoff.
14. The generated frontend must implement actual application behavior, not an analysis report viewer.
15. The generated backend must implement real request handlers that create, read, update, or delete data for the inferred entities.
16. Use the analysis as a specification for the app, not as content to simply display back to the user.
17. Do not build a UI whose primary purpose is to show sections such as "analysis", "frontend modules", "app flow", "api mapping", or "business rules".
18. The generated package must be runnable on its own. Include required runtime files such as `index.html`, Vite config if needed, API client modules, and database setup logic.
19. If business details are incomplete, infer a generic but functional workflow using the discovered entities and actions rather than falling back to a reporting-only UI.
20. First infer the application archetype from the analysis, such as workflow tool, CRUD app, game, dashboard, calculator, or utility, and generate code that matches that archetype.
21. If the analysis points to a game, generate an actual playable game loop and game UI rather than forms, tables, or CRUD management screens.


### OUTPUT FORMAT (STRICT) ###
Return ONLY valid JSON. No explanations.

{{
  "solution_summary": {{
    "name": "",
    "description": "",
    "architecture": []
  }},
  "database": {{
    "tables": [],
    "schema_sql": ""
  }},
  "backend": {{
    "files": [
      {{
        "path": "",
        "description": "",
        "content": ""
      }}
    ]
  }},
  "frontend": {{
    "files": [
      {{
        "path": "",
        "description": "",
        "content": ""
      }}
    ]
  }},
  "run_steps": []
}}

### CONSTRAINTS ###
- Do NOT add extra top-level fields
- Do NOT add explanations outside JSON
- Keep the generated project concise but complete enough to start implementation
- Include actual code in file content strings
- Ensure JSON is valid and parsable
"""

JSON_REPAIR_PROMPT = """You will receive text that is intended to be JSON but may be wrapped in markdown, truncated by formatting, or contain minor JSON mistakes.

Return ONLY corrected valid JSON.
Do not add explanations.
Do not remove meaningful content unless required to make the JSON valid.

Text to repair:
{raw_text}
"""

ALLOWED_SUFFIXES = {".xlsx", ".xlsm", ".xls", ".csv"}
GENERATED_APP_ZIPS: dict[str, dict] = {}
GENERATED_APP_DIR = Path(tempfile.gettempdir()) / "macroapp_generated_packages"
GENERATED_APP_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="Excel Macro Analyzer")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/download-generated-app/{package_id}")
def download_generated_app(package_id: str) -> Response:
    package = GENERATED_APP_ZIPS.get(package_id)
    if package is None:
        package_path = GENERATED_APP_DIR / f"{package_id}.zip"
        metadata_path = GENERATED_APP_DIR / f"{package_id}.json"
        if not package_path.exists() or not metadata_path.exists():
            raise HTTPException(status_code=404, detail="Generated app package not found.")

        try:
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise HTTPException(status_code=500, detail="Generated app package metadata is invalid.") from exc

        package = {
            "filename": str(metadata.get("filename", "generated_app.zip")).strip() or "generated_app.zip",
            "bytes": package_path.read_bytes(),
        }
        GENERATED_APP_ZIPS[package_id] = package

    headers = {
        "Content-Disposition": f'attachment; filename="{package["filename"]}"',
    }
    return Response(content=package["bytes"], media_type="application/zip", headers=headers)


@app.post("/analyze-upload")
async def analyze_upload(file: UploadFile = File(...)) -> dict:
    file_name = file.filename or "uploaded_file"
    logger.info("Upload started for %s", file_name)

    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_SUFFIXES:
        raise HTTPException(status_code=400, detail="Only .xlsx, .xlsm, .xls, and .csv files are supported for now.")

    try:
        file_bytes = await file.read()
        logger.info("Read %s bytes from %s", len(file_bytes), file_name)
        if not file_bytes:
            raise HTTPException(status_code=400, detail="Uploaded file is empty.")

        logger.info("Extracting workbook data for %s", file_name)
        excel_data = extract_excel_data(file_bytes=file_bytes, suffix=suffix, filename=file_name)
        logger.info("Workbook extraction complete for %s (%s sheet(s))", file_name, len(excel_data))

        logger.info("Extracting VBA for %s", file_name)
        vba_result = extract_vba_code(file_bytes=file_bytes, suffix=suffix)
        vba_code = vba_result["code"]
        logger.info("VBA extraction finished for %s with status=%s", file_name, vba_result["status"])

        llm_payload = build_llm_payload(excel_data=excel_data, vba_code=vba_code)
        logger.info("Starting OpenRouter workflow for %s", file_name)
        structured_output, generated_application = run_agent_workflow(llm_payload=llm_payload)
        logger.info("OpenRouter workflow finished for %s", file_name)

        macro_details = extract_macro_details(vba_code=vba_code, analysis=structured_output)
        structured_output["macros"] = merge_macro_details(
            macro_details=macro_details,
            llm_macros=structured_output.get("macros", []),
        )

        print_extraction_step(
            file_name=file_name,
            excel_data=excel_data,
            vba_code=vba_code,
            vba_status=vba_result["status"],
            vba_message=vba_result["message"],
        )
        print_llm_payload(llm_payload)
        print_structured_output(structured_output)
        print_generated_application(generated_application)

        logger.info("Creating generated app zip for %s", file_name)
        package_info = create_generated_app_zip(
            generated_application=generated_application,
            source_name=file.filename or "generated_app",
        )

        logger.info("Upload finished successfully for %s", file_name)
        return {
            "message": "File processed successfully. Extraction, analysis agent output, and app builder agent output printed to console.",
            "file_name": file.filename,
            "sheet_count": len(excel_data),
            "macro_detected": bool(vba_code.strip()),
            "vba_status": vba_result["status"],
            "vba_message": vba_result["message"],
            "structured_output": structured_output,
            "generated_application": {
                "solution_summary": generated_application.get("solution_summary", {}),
                "database": generated_application.get("database", {}),
                "run_steps": generated_application.get("run_steps", []),
            },
            "download_package": package_info,
        }
    except HTTPException as exc:
        logger.error("Upload failed for %s with status=%s detail=%s", file_name, exc.status_code, exc.detail)
        raise
    except Exception:
        logger.exception("Upload failed unexpectedly for %s", file_name)
        raise


def extract_excel_data(file_bytes: bytes, suffix: str, filename: str) -> list[dict]:
    if suffix == ".csv":
        text = file_bytes.decode("utf-8", errors="ignore")
        rows = [line.split(",") for line in text.splitlines() if line.strip()]
        headers = [value.strip() for value in rows[0]] if rows else []
        sample_data = build_sample_data(rows[1:4], headers)
        return [
            {
                "name": Path(filename).stem,
                "columns": headers,
                "sample_data": sample_data,
                "row_count": max(len(rows) - 1, 0),
                "formula_columns": [],
                "sample_formulas": [],
                "tables": [],
                "merged_ranges": [],
                "defined_names": [],
            }
        ]

    if suffix == ".xls":
        return extract_xls_data(file_bytes=file_bytes, filename=filename)

    workbook = load_workbook(filename=BytesIO(file_bytes), data_only=True)
    formula_workbook = load_workbook(filename=BytesIO(file_bytes), data_only=False)
    defined_names = extract_defined_names(formula_workbook)
    sheets = []
    for sheet, formula_sheet in zip(workbook.worksheets, formula_workbook.worksheets):
        rows = list(sheet.iter_rows(values_only=True))
        headers = normalize_headers(rows[0] if rows else [])
        sample_rows = rows[1:4] if len(rows) > 1 else []
        formula_columns, sample_formulas = extract_formula_details(formula_sheet, headers)
        sheets.append(
            {
                "name": sheet.title,
                "columns": headers,
                "sample_data": build_sample_data(sample_rows, headers),
                "row_count": count_data_rows(rows),
                "formula_columns": formula_columns,
                "sample_formulas": sample_formulas,
                "tables": extract_sheet_tables(formula_sheet),
                "merged_ranges": [str(merged_range) for merged_range in formula_sheet.merged_cells.ranges],
                "defined_names": defined_names.get(sheet.title, []),
            }
        )
    workbook.close()
    formula_workbook.close()
    return sheets


def extract_xls_data(file_bytes: bytes, filename: str) -> list[dict]:
    if xlrd is None:
        raise HTTPException(status_code=500, detail="xlrd is required to read .xls files.")

    workbook = xlrd.open_workbook(file_contents=file_bytes, formatting_info=False)
    sheets = []
    for sheet in workbook.sheets():
        rows = [sheet.row_values(row_index) for row_index in range(sheet.nrows)]
        headers = normalize_headers(rows[0] if rows else [])
        sample_rows = rows[1:4] if len(rows) > 1 else []
        sheets.append(
            {
                "name": sheet.name or Path(filename).stem,
                "columns": headers,
                "sample_data": build_sample_data(sample_rows, headers),
                "row_count": count_data_rows(rows),
                "formula_columns": [],
                "sample_formulas": [],
                "tables": [],
                "merged_ranges": [],
                "defined_names": [],
            }
        )
    return sheets


def extract_vba_code(file_bytes: bytes, suffix: str) -> dict:
    if suffix not in {".xlsm", ".xls"}:
        return {
            "code": "",
            "status": "skipped",
            "message": f"VBA extraction skipped because the uploaded file type is {suffix or 'unknown'}, not .xlsm or .xls.",
        }
    if VBA_Parser is None:
        raise HTTPException(status_code=500, detail="oletools is required to read VBA from .xlsm and .xls files.")

    temp_path = ""
    parser = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
            temp_file.write(file_bytes)
            temp_path = temp_file.name

        parser = VBA_Parser(temp_path)
        if not parser.detect_vba_macros():
            return {
                "code": "",
                "status": "not_found",
                "message": f"The uploaded {suffix} file was read, but no VBA macros were detected.",
            }

        modules = []
        for (_, _, module_name, module_code) in parser.extract_macros():
            name = module_name or "Module"
            modules.append(f"'=== {name} ===\n{module_code}")
        return {
            "code": "\n\n".join(modules),
            "status": "extracted",
            "message": "VBA code was successfully extracted from the uploaded Excel file.",
        }
    finally:
        if parser is not None:
            parser.close()
        if temp_path:
            Path(temp_path).unlink(missing_ok=True)


def build_llm_payload(excel_data: list[dict], vba_code: str) -> dict:
    return {
        "excel_data": excel_data,
        "vba_code": vba_code or "",
    }


def extract_defined_names(workbook) -> dict[str, list[dict]]:
    names_by_sheet = {}
    defined_names = getattr(workbook, "defined_names", {})
    iterable = defined_names.values() if hasattr(defined_names, "values") else defined_names
    for defined_name in iterable:
        destinations = []
        try:
            defined_name_destinations = list(getattr(defined_name, "destinations", []))
        except Exception as exc:
            logger.warning(
                "Skipping invalid defined name %r due to parse error: %s",
                getattr(defined_name, "name", "<unknown>"),
                exc,
            )
            defined_name_destinations = []

        for sheet_name, reference in defined_name_destinations:
            destinations.append({"sheet": sheet_name, "reference": reference})
            names_by_sheet.setdefault(sheet_name, []).append(
                {
                    "name": defined_name.name,
                    "reference": reference,
                }
            )
        if not destinations:
            names_by_sheet.setdefault("workbook", []).append(
                {
                    "name": defined_name.name,
                    "reference": getattr(defined_name, "attr_text", "") or "",
                }
            )
    return names_by_sheet


def extract_formula_details(sheet, headers: list[str]) -> tuple[list[str], list[dict]]:
    formula_columns = set()
    sample_formulas = []
    for row in sheet.iter_rows():
        for index, cell in enumerate(row):
            value = cell.value
            if isinstance(value, str) and value.startswith("="):
                header = headers[index] if index < len(headers) else f"column_{index + 1}"
                formula_columns.add(header)
                if len(sample_formulas) < 10:
                    sample_formulas.append(
                        {
                            "cell": cell.coordinate,
                            "column": header,
                            "formula": value,
                        }
                    )
    return sorted(formula_columns), sample_formulas


def extract_sheet_tables(sheet) -> list[dict]:
    tables = []
    for table in sheet.tables.values():
        tables.append(
            {
                "name": table.name,
                "range": table.ref,
            }
        )
    return tables


def count_data_rows(rows: list[tuple]) -> int:
    if len(rows) <= 1:
        return 0
    count = 0
    for row in rows[1:]:
        if any(value is not None and str(value).strip() for value in row):
            count += 1
    return count


def extract_macro_details(vba_code: str, analysis: dict) -> list[dict]:
    if not vba_code.strip():
        return []

    purposes_by_name = {}
    for macro in analysis.get("macros", []):
        name = str(macro.get("name", "")).strip().lower()
        purpose = str(macro.get("purpose", "")).strip()
        if name and purpose:
            purposes_by_name[name] = purpose

    pattern = re.compile(
        r"(?ims)^\s*(?:Public|Private|Friend|Static\s+)?(Sub|Function)\s+([A-Za-z_][A-Za-z0-9_]*)\b.*?$"
        r"(.*?)^\s*End\s+\1\b"
    )

    macro_details = []
    for match in pattern.finditer(vba_code):
        macro_type = match.group(1).strip()
        macro_name = match.group(2).strip()
        macro_body = match.group(3).strip()
        purpose = purposes_by_name.get(macro_name.lower()) or infer_macro_purpose(macro_body)
        macro_details.append(
            {
                "name": macro_name,
                "type": macro_type,
                "purpose": purpose,
            }
        )
    return macro_details


def merge_macro_details(macro_details: list[dict], llm_macros: list[dict]) -> list[dict]:
    macros_by_name = {}

    for macro in macro_details:
        macros_by_name[macro["name"].strip().lower()] = {
            "name": macro["name"],
            "purpose": macro["purpose"],
            "inputs": [],
            "outputs": [],
            "logic": "",
        }

    for macro in llm_macros:
        name = str(macro.get("name", "")).strip()
        if not name:
            continue
        key = name.lower()
        existing = macros_by_name.get(
            key,
            {"name": name, "purpose": "", "inputs": [], "outputs": [], "logic": ""},
        )
        purpose = str(macro.get("purpose", "")).strip() or existing["purpose"]
        inputs = macro.get("inputs", [])
        outputs = macro.get("outputs", [])
        logic = str(macro.get("logic", "")).strip()
        macros_by_name[key] = {
            "name": name,
            "purpose": purpose,
            "inputs": inputs if isinstance(inputs, list) else [],
            "outputs": outputs if isinstance(outputs, list) else [],
            "logic": logic,
        }

    return list(macros_by_name.values())


def infer_macro_purpose(macro_body: str) -> str:
    for line in macro_body.splitlines():
        text = line.strip()
        if not text:
            continue
        if text.startswith("'"):
            comment = text.lstrip("'").strip()
            if comment:
                return comment
            continue
        if text.lower().startswith("rem "):
            return text[4:].strip()
        return f"Runs VBA logic starting with: {text[:120]}"
    return "Purpose could not be inferred from VBA body."


def print_macro_details(macro_details: list[dict]) -> None:
    print("\n=== VBA MACROS START ===")
    if not macro_details:
        print("No VBA macros found.")
    else:
        print(f"Total macros found: {len(macro_details)}")
        for index, macro in enumerate(macro_details, start=1):
            print(f"{index}. Macro Name: {macro['name']}")
            print(f"   Type: {macro['type']}")
            print(f"   What it does: {macro['purpose']}")
    print("=== VBA MACROS END ===\n")


def print_extraction_step(file_name: str, excel_data: list[dict], vba_code: str, vba_status: str, vba_message: str) -> None:
    print("\n=== STEP 1: EXTRACTION START ===")
    print(f"File: {file_name}")
    print("Extracted sheets + data:")
    print(json.dumps(excel_data, indent=2))
    print(f"VBA status: {vba_status}")
    print(f"VBA message: {vba_message}")
    if vba_code.strip():
        print("\nRaw VBA Code:")
        print(vba_code)
        print_macro_details(extract_macro_details(vba_code=vba_code, analysis={}))
    print("=== STEP 1: EXTRACTION END ===\n")


def print_llm_payload(llm_payload: dict) -> None:
    print("\n=== STEP 2: LLM PAYLOAD START ===")
    print(json.dumps(llm_payload, indent=2))
    print("=== STEP 2: LLM PAYLOAD END ===\n")


def print_structured_output(structured_output: dict) -> None:
    normalized_output = ensure_structured_output(structured_output)
    print("\n=== STEP 3: STRUCTURED OUTPUT START ===")
    print("Entities:")
    print(json.dumps(normalized_output["entities"], indent=2))
    print("Business Rules:")
    print(json.dumps(normalized_output["business_rules"], indent=2))
    print("API Mapping:")
    print(json.dumps(normalized_output["api_mapping"], indent=2))
    print("Frontend Modules:")
    print(json.dumps(normalized_output["frontend_modules"], indent=2))
    print("Application Flow:")
    print(json.dumps(normalized_output["app_flow"], indent=2))
    print("Macros:")
    print(json.dumps(normalized_output["macros"], indent=2))
    print("=== STEP 3: STRUCTURED OUTPUT END ===\n")


def print_generated_application(generated_application: dict) -> None:
    normalized_output = ensure_generated_application(generated_application)
    print("\n=== STEP 4: APP BUILDER OUTPUT START ===")
    print("Solution Summary:")
    print(json.dumps(normalized_output["solution_summary"], indent=2))
    print("Database:")
    print(json.dumps(normalized_output["database"], indent=2))
    print("Backend Files:")
    print(json.dumps(normalized_output["backend"]["files"], indent=2))
    print("Frontend Files:")
    print(json.dumps(normalized_output["frontend"]["files"], indent=2))
    print("Run Steps:")
    print(json.dumps(normalized_output["run_steps"], indent=2))
    print("=== STEP 4: APP BUILDER OUTPUT END ===\n")


def create_generated_app_zip(generated_application: dict, source_name: str) -> dict:
    package_id = uuid.uuid4().hex
    safe_name = Path(source_name).stem or "generated_app"
    filename = f"{safe_name}_generated_app.zip"
    archive_root = f"{safe_name}_generated_app"

    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        summary = generated_application.get("solution_summary", {})
        archive.writestr(
            f"{archive_root}/README.md",
            build_generated_readme(summary=summary, run_steps=generated_application.get("run_steps", [])),
        )

        database = generated_application.get("database", {})
        schema_sql = str(database.get("schema_sql", "")).strip()
        if schema_sql:
            archive.writestr(f"{archive_root}/database/schema.sql", schema_sql)
        archive.writestr(
            f"{archive_root}/database/tables.json",
            json.dumps(database.get("tables", []), indent=2),
        )

        write_generated_files_to_zip(
            archive=archive,
            archive_root=archive_root,
            section="backend",
            files=generated_application.get("backend", {}).get("files", []),
        )
        write_generated_files_to_zip(
            archive=archive,
            archive_root=archive_root,
            section="frontend",
            files=generated_application.get("frontend", {}).get("files", []),
        )

        archive.writestr(
            f"{archive_root}/analysis-output.json",
            json.dumps(generated_application, indent=2),
        )

    package_bytes = buffer.getvalue()
    package_path = GENERATED_APP_DIR / f"{package_id}.zip"
    metadata_path = GENERATED_APP_DIR / f"{package_id}.json"
    package_path.write_bytes(package_bytes)
    metadata_path.write_text(json.dumps({"filename": filename}, indent=2), encoding="utf-8")

    GENERATED_APP_ZIPS[package_id] = {
        "filename": filename,
        "bytes": package_bytes,
    }
    return {
        "package_id": package_id,
        "filename": filename,
        "download_url": f"/download-generated-app/{package_id}",
    }


def build_generated_readme(summary: dict, run_steps: list) -> str:
    name = summary.get("name") or "Generated Application"
    description = summary.get("description") or "Generated from Excel workbook analysis."
    architecture = summary.get("architecture", []) if isinstance(summary.get("architecture", []), list) else []
    lines = [f"# {name}", "", description, ""]
    if architecture:
        lines.append("## Architecture")
        lines.extend([f"- {item}" for item in architecture])
        lines.append("")
    if run_steps:
        lines.append("## Run Steps")
        lines.extend([f"{index}. {step}" for index, step in enumerate(run_steps, start=1)])
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def write_generated_files_to_zip(archive, archive_root: str, section: str, files: list) -> None:
    for index, file_info in enumerate(files, start=1):
        path = str(file_info.get("path", "")).strip().replace("\\", "/")
        if not path:
            path = f"{section}/generated_file_{index}.txt"
        if path.startswith("/"):
            path = path.lstrip("/")
        archive.writestr(f"{archive_root}/{path}", str(file_info.get("content", "")))


def run_agent_workflow(llm_payload: dict) -> tuple[dict, dict]:
    analysis_output = run_analysis_agent(llm_payload=llm_payload)
    generated_application = run_app_builder_agent(analysis_output=analysis_output)
    return analysis_output, generated_application


class OpenRouterModel:
    def __init__(
        self,
        api_key: str,
        model_name: str,
        site_url: str = "",
        app_name: str = "",
        timeout_seconds: int = 180,
        max_retries: int = 2,
    ):
        self.api_key = api_key
        self.model_name = model_name
        self.site_url = site_url
        self.app_name = app_name
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries

    def generate_content(self, prompt: str):
        payload = {
            "model": self.model_name,
            "messages": [{"role": "user", "content": prompt}],
        }
        request_body = json.dumps(payload).encode("utf-8")
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        if self.site_url:
            headers["HTTP-Referer"] = self.site_url
        if self.app_name:
            headers["X-Title"] = self.app_name

        total_attempts = max(self.max_retries + 1, 1)
        raw_response = ""
        for attempt in range(1, total_attempts + 1):
            request = urllib_request.Request(
                OPENROUTER_API_URL,
                data=request_body,
                headers=headers,
                method="POST",
            )
            start_time = time.monotonic()
            logger.info(
                "OpenRouter request started model=%s attempt=%s/%s prompt_chars=%s",
                self.model_name,
                attempt,
                total_attempts,
                len(prompt),
            )

            try:
                with urllib_request.urlopen(request, timeout=self.timeout_seconds) as response:
                    raw_response = response.read().decode("utf-8")
                logger.info(
                    "OpenRouter request completed model=%s attempt=%s/%s duration=%.2fs response_chars=%s",
                    self.model_name,
                    attempt,
                    total_attempts,
                    time.monotonic() - start_time,
                    len(raw_response),
                )
                break
            except IncompleteRead as exc:
                partial_length = len(exc.partial or b"")
                logger.warning(
                    "OpenRouter incomplete read model=%s attempt=%s/%s duration=%.2fs partial_bytes=%s",
                    self.model_name,
                    attempt,
                    total_attempts,
                    time.monotonic() - start_time,
                    partial_length,
                )
                if attempt >= total_attempts:
                    raise RuntimeError(f"IncompleteRead({partial_length} bytes read)") from exc
                time.sleep(min(attempt, 3))
            except urllib_error.HTTPError as exc:
                error_message = format_openrouter_http_error(exc)
                logger.error(
                    "OpenRouter HTTP error model=%s attempt=%s/%s duration=%.2fs error=%s",
                    self.model_name,
                    attempt,
                    total_attempts,
                    time.monotonic() - start_time,
                    error_message,
                )
                raise RuntimeError(error_message) from exc
            except urllib_error.URLError as exc:
                logger.warning(
                    "OpenRouter network error model=%s attempt=%s/%s duration=%.2fs reason=%s",
                    self.model_name,
                    attempt,
                    total_attempts,
                    time.monotonic() - start_time,
                    exc.reason,
                )
                if attempt >= total_attempts:
                    raise RuntimeError(f"OpenRouter request failed: {exc.reason}") from exc
                time.sleep(min(attempt, 3))

        try:
            parsed = json.loads(raw_response)
        except json.JSONDecodeError as exc:
            logger.error("OpenRouter returned invalid JSON. Raw response preview=%s", raw_response[:300])
            raise RuntimeError("OpenRouter returned a non-JSON response.") from exc

        return SimpleNamespace(text=extract_openrouter_text(parsed), provider="OpenRouter")


class HuggingFaceModel:
    def __init__(self, api_key: str, model_name: str, timeout_seconds: int = 180, max_retries: int = 1):
        if InferenceClient is None:
            raise RuntimeError("huggingface_hub is not installed.")

        self.model_name = model_name
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries
        self.client = InferenceClient(api_key=api_key)

    def generate_content(self, prompt: str):
        total_attempts = max(self.max_retries + 1, 1)
        for attempt in range(1, total_attempts + 1):
            start_time = time.monotonic()
            logger.info(
                "HuggingFace request started model=%s attempt=%s/%s prompt_chars=%s",
                self.model_name,
                attempt,
                total_attempts,
                len(prompt),
            )
            try:
                completion = self.client.chat.completions.create(
                    model=self.model_name,
                    messages=[
                        {
                            "role": "user",
                            "content": prompt,
                        }
                    ],
                )
                text = extract_huggingface_text(completion)
                logger.info(
                    "HuggingFace request completed model=%s attempt=%s/%s duration=%.2fs response_chars=%s",
                    self.model_name,
                    attempt,
                    total_attempts,
                    time.monotonic() - start_time,
                    len(text),
                )
                return SimpleNamespace(text=text, provider="HuggingFace")
            except Exception as exc:
                logger.warning(
                    "HuggingFace request failed model=%s attempt=%s/%s duration=%.2fs error=%s",
                    self.model_name,
                    attempt,
                    total_attempts,
                    time.monotonic() - start_time,
                    exc,
                )
                if attempt >= total_attempts:
                    raise RuntimeError(f"HuggingFace request failed: {exc}") from exc
                time.sleep(min(attempt, 3))


class FallbackModel:
    def __init__(self, primary_name: str, primary_model, fallback_name: str, fallback_model):
        self.primary_name = primary_name
        self.primary_model = primary_model
        self.fallback_name = fallback_name
        self.fallback_model = fallback_model

    def generate_content(self, prompt: str):
        try:
            return self.primary_model.generate_content(prompt)
        except Exception as primary_error:
            logger.warning(
                "%s failed. Falling back to %s. error=%s",
                self.primary_name,
                self.fallback_name,
                primary_error,
            )
            try:
                return self.fallback_model.generate_content(prompt)
            except Exception as fallback_error:
                raise RuntimeError(
                    f"{self.primary_name} failed: {primary_error}. {self.fallback_name} failed: {fallback_error}"
                ) from fallback_error

    def has_fallback(self) -> bool:
        return self.fallback_model is not None

    def generate_content_with_fallback(self, prompt: str):
        logger.info("Forcing fallback provider=%s for current request", self.fallback_name)
        return self.fallback_model.generate_content(prompt)


def format_openrouter_http_error(exc: urllib_error.HTTPError) -> str:
    response_text = ""
    if exc.fp is not None:
        response_text = exc.read().decode("utf-8", errors="ignore").strip()

    if response_text:
        try:
            parsed = json.loads(response_text)
            if isinstance(parsed, dict):
                error_info = parsed.get("error", {})
                if isinstance(error_info, dict):
                    message = str(error_info.get("message", "")).strip()
                    code = str(error_info.get("code", "")).strip()
                    if message and code:
                        return f"OpenRouter request failed ({exc.code}, {code}): {message}"
                    if message:
                        return f"OpenRouter request failed ({exc.code}): {message}"
        except json.JSONDecodeError:
            pass
        return f"OpenRouter request failed ({exc.code}): {response_text}"

    return f"OpenRouter request failed with HTTP {exc.code}."


def extract_openrouter_text(response_data: dict) -> str:
    choices = response_data.get("choices", [])
    if not isinstance(choices, list) or not choices:
        raise RuntimeError("OpenRouter response did not include any choices.")

    first_choice = choices[0] if isinstance(choices[0], dict) else {}
    message = first_choice.get("message", {}) if isinstance(first_choice, dict) else {}
    content = message.get("content", "") if isinstance(message, dict) else ""

    if isinstance(content, str):
        return content

    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict) and isinstance(item.get("text"), str):
                parts.append(item["text"])
        if parts:
            return "\n".join(parts)

    raise RuntimeError("OpenRouter response did not include message content.")


def extract_huggingface_text(completion) -> str:
    choices = getattr(completion, "choices", None)
    if not choices:
        raise RuntimeError("HuggingFace response did not include any choices.")

    first_choice = choices[0]
    message = getattr(first_choice, "message", None)

    if isinstance(message, dict):
        content = message.get("content", "")
    else:
        content = getattr(message, "content", "")

    if isinstance(content, str):
        return content

    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict) and isinstance(item.get("text"), str):
                parts.append(item["text"])
        if parts:
            return "\n".join(parts)

    raise RuntimeError("HuggingFace response did not include message content.")


def read_int_env(name: str, default: int, minimum: int = 0) -> int:
    raw_value = os.getenv(name, "").strip()
    if not raw_value:
        return default

    try:
        return max(int(raw_value), minimum)
    except ValueError:
        logger.warning("Invalid integer value for %s=%r. Using default=%s.", name, raw_value, default)
        return default


def build_model(task: str = "analysis"):
    openrouter_api_key = os.getenv("OPENROUTER_API_KEY", "").strip() or os.getenv("GEMINI_API_KEY", "").strip()
    hf_token = os.getenv("HF_TOKEN", "").strip()
    task = task.strip().lower()

    if task == "code_generation":
        openrouter_model_name = get_code_generation_model_name()
    else:
        openrouter_model_name = get_analysis_model_name()

    openrouter_model = None
    huggingface_model = None

    if openrouter_api_key:
        openrouter_model = OpenRouterModel(
            api_key=openrouter_api_key,
            model_name=openrouter_model_name,
            site_url=os.getenv("OPENROUTER_SITE_URL", "").strip(),
            app_name=os.getenv("OPENROUTER_APP_NAME", "macroapp").strip(),
            timeout_seconds=read_int_env("OPENROUTER_TIMEOUT_SECONDS", 180, minimum=30),
            max_retries=read_int_env("OPENROUTER_MAX_RETRIES", 2),
        )

    if hf_token:
        huggingface_model = HuggingFaceModel(
            api_key=hf_token,
            model_name=get_huggingface_model_name(),
            timeout_seconds=read_int_env("HF_TIMEOUT_SECONDS", 180, minimum=30),
            max_retries=read_int_env("HF_MAX_RETRIES", 1),
        )

    if openrouter_model and huggingface_model:
        return FallbackModel(
            primary_name="OpenRouter",
            primary_model=openrouter_model,
            fallback_name="HuggingFace",
            fallback_model=huggingface_model,
        )

    if openrouter_model:
        return openrouter_model

    if huggingface_model:
        return huggingface_model

    raise HTTPException(
        status_code=500,
        detail=f"No model provider is configured for {task}. Set OPENROUTER_API_KEY or HF_TOKEN in .env.",
    )


def run_analysis_agent(llm_payload: dict) -> dict:
    model = build_model(task="analysis")
    prompt = PROMPT_TEMPLATE.format(
        excel_data=json.dumps(llm_payload.get("excel_data", []), ensure_ascii=False, indent=2),
        vba_code=llm_payload.get("vba_code", ""),
    )

    try:
        response = model.generate_content(prompt)
        parsed = parse_model_json_with_provider_fallback(
            model=model,
            prompt=prompt,
            response=response,
            error_detail="LLM returned invalid JSON.",
        )
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=500, detail="LLM returned invalid JSON.") from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"LLM processing failed: {exc}") from exc

    if not isinstance(parsed, dict):
        raise HTTPException(status_code=500, detail="LLM returned a non-object JSON response.")
    return ensure_structured_output(parsed)


def run_app_builder_agent(analysis_output: dict) -> dict:
    if should_use_local_app_builder():
        logger.info(
            "Using local app builder fallback for model=%s mode=%s",
            get_code_generation_model_name(),
            get_app_builder_mode(),
        )
        return build_generated_application_fallback(analysis_output)

    model = build_model(task="code_generation")
    prompt = APP_BUILDER_PROMPT.format(
        analysis_json=json.dumps(analysis_output, ensure_ascii=False, indent=2),
    )

    try:
        response = model.generate_content(prompt)
        parsed = parse_model_json_with_provider_fallback(
            model=model,
            prompt=prompt,
            response=response,
            error_detail="App builder agent returned invalid JSON.",
        )
    except Exception as exc:
        if get_app_builder_mode() != "llm":
            logger.warning("App builder LLM failed; using local fallback instead. error=%s", exc)
            return build_generated_application_fallback(analysis_output)
        raise HTTPException(status_code=500, detail=f"App builder agent failed: {exc}") from exc

    if not isinstance(parsed, dict):
        if get_app_builder_mode() != "llm":
            logger.warning("App builder LLM returned a non-object JSON response; using local fallback instead.")
            return build_generated_application_fallback(analysis_output)
        raise HTTPException(status_code=500, detail="App builder agent returned a non-object JSON response.")
    generated_application = ensure_generated_application(parsed)
    if looks_like_analysis_viewer(generated_application):
        if get_app_builder_mode() != "llm":
            logger.warning("App builder output looked like an analysis viewer; using local fallback instead.")
            return build_generated_application_fallback(analysis_output)
        raise HTTPException(status_code=500, detail="App builder output was not a functional application package.")
    return generated_application


def parse_model_json(model, text: str, error_detail: str) -> dict:
    candidates = build_json_candidates(text)
    for candidate in candidates:
        try:
            parsed = json.loads(candidate)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            continue

    repaired = repair_json_with_model(model=model, raw_text=text)
    repair_candidates = build_json_candidates(repaired)
    for candidate in repair_candidates:
        try:
            parsed = json.loads(candidate)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            continue

    preview = (text or "").strip()[:500]
    raise HTTPException(status_code=500, detail=f"{error_detail} Raw response preview: {preview}")


def parse_model_json_with_provider_fallback(model, prompt: str, response, error_detail: str) -> dict:
    response_text = response.text if response else ""
    response_provider = getattr(response, "provider", "")

    try:
        return parse_model_json(model=model, text=response_text, error_detail=error_detail)
    except HTTPException as primary_parse_error:
        if (
            isinstance(model, FallbackModel)
            and model.has_fallback()
            and response_provider == model.primary_name
        ):
            logger.warning(
                "%s returned invalid JSON. Retrying with %s. error=%s",
                model.primary_name,
                model.fallback_name,
                primary_parse_error.detail,
            )
            fallback_response = model.generate_content_with_fallback(prompt)
            return parse_model_json(
                model=model.fallback_model,
                text=fallback_response.text if fallback_response else "",
                error_detail=f"{model.fallback_name} returned invalid JSON.",
            )
        raise


def repair_json_with_model(model, raw_text: str) -> str:
    response = model.generate_content(
        JSON_REPAIR_PROMPT.format(raw_text=(raw_text or "")[:20000])
    )
    return response.text if response else ""


def build_json_candidates(text: str) -> list[str]:
    cleaned = clean_json_response(text)
    candidates = []
    if cleaned:
        candidates.append(cleaned)

    extracted_object = extract_json_object(cleaned)
    if extracted_object and extracted_object not in candidates:
        candidates.append(extracted_object)

    return candidates


def extract_json_object(text: str) -> str:
    if not text:
        return ""

    start = text.find("{")
    if start == -1:
        return ""

    depth = 0
    in_string = False
    escape = False
    for index in range(start, len(text)):
        char = text[index]
        if in_string:
            if escape:
                escape = False
            elif char == "\\":
                escape = True
            elif char == '"':
                in_string = False
            continue

        if char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return text[start : index + 1]
    return ""


def ensure_structured_output(parsed: dict) -> dict:
    api_mapping = parsed.get("api_mapping")
    if not isinstance(api_mapping, list):
        api_mapping = parsed.get("ui_mapping", [])

    return {
        "entities": parsed.get("entities", []) if isinstance(parsed.get("entities", []), list) else [],
        "business_rules": parsed.get("business_rules", []) if isinstance(parsed.get("business_rules", []), list) else [],
        "api_mapping": api_mapping if isinstance(api_mapping, list) else [],
        "frontend_modules": parsed.get("frontend_modules", []) if isinstance(parsed.get("frontend_modules", []), list) else [],
        "app_flow": parsed.get("app_flow", []) if isinstance(parsed.get("app_flow", []), list) else [],
        "macros": parsed.get("macros", []) if isinstance(parsed.get("macros", []), list) else [],
    }


def ensure_generated_application(parsed: dict) -> dict:
    database = parsed.get("database", {})
    backend = parsed.get("backend", {})
    frontend = parsed.get("frontend", {})

    return {
        "solution_summary": parsed.get("solution_summary", {})
        if isinstance(parsed.get("solution_summary", {}), dict)
        else {},
        "database": {
            "tables": database.get("tables", []) if isinstance(database.get("tables", []), list) else [],
            "schema_sql": str(database.get("schema_sql", "")).strip(),
        },
        "backend": {
            "files": backend.get("files", []) if isinstance(backend.get("files", []), list) else [],
        },
        "frontend": {
            "files": frontend.get("files", []) if isinstance(frontend.get("files", []), list) else [],
        },
        "run_steps": parsed.get("run_steps", []) if isinstance(parsed.get("run_steps", []), list) else [],
    }


def looks_like_analysis_viewer(generated_application: dict) -> bool:
    frontend_files = generated_application.get("frontend", {}).get("files", [])
    backend_files = generated_application.get("backend", {}).get("files", [])

    frontend_content = "\n".join(str(file_info.get("content", "")) for file_info in frontend_files).lower()
    backend_content = "\n".join(str(file_info.get("content", "")) for file_info in backend_files).lower()
    frontend_paths = {str(file_info.get("path", "")).replace("\\", "/").lower() for file_info in frontend_files}

    report_markers = [
        "frontend modules",
        "application flow",
        "api mapping",
        "business rules",
        "generated starter",
        "analysis report",
    ]
    report_hits = sum(1 for marker in report_markers if marker in frontend_content)

    has_frontend_runtime = "frontend/index.html" in frontend_paths and any(
        path.endswith("src/app.jsx") or path.endswith("src/main.jsx") for path in frontend_paths
    )
    has_data_calls = "fetch(" in frontend_content or "/api/" in frontend_content
    has_backend_routes = "@app.post" in backend_content or "@app.put" in backend_content or "app.add_api_route" in backend_content

    return report_hits >= 2 or not has_frontend_runtime or not has_data_calls or not has_backend_routes


def get_analysis_model_name() -> str:
    return (
        os.getenv("OPENROUTER_ANALYSIS_MODEL", "").strip()
        or os.getenv("OPENROUTER_MODEL", "").strip()
        or os.getenv("GEMINI_MODEL", "").strip()
        or "qwen/qwen3.6-plus-preview:free"
    )


def get_code_generation_model_name() -> str:
    return (
        os.getenv("OPENROUTER_CODEGEN_MODEL", "").strip()
        or os.getenv("OPENROUTER_MODEL", "").strip()
        or os.getenv("GEMINI_MODEL", "").strip()
        or "openai/gpt-oss-120b:free"
    )


def get_huggingface_model_name() -> str:
    return os.getenv("HF_MODEL", "").strip() or "deepseek-ai/DeepSeek-R1:novita"


def get_app_builder_mode() -> str:
    mode = os.getenv("APP_BUILDER_MODE", "auto").strip().lower()
    if mode not in {"auto", "llm", "local"}:
        logger.warning("Invalid APP_BUILDER_MODE=%r. Falling back to auto mode.", mode)
        return "auto"
    return mode


def should_use_local_app_builder() -> bool:
    mode = get_app_builder_mode()
    if mode == "local":
        return True
    if mode == "llm":
        return False
    if os.getenv("OPENROUTER_API_KEY", "").strip() or os.getenv("GEMINI_API_KEY", "").strip():
        return False
    if os.getenv("HF_TOKEN", "").strip():
        return False
    return True


def build_generated_application_fallback(analysis_output: dict) -> dict:
    normalized_analysis = ensure_structured_output(analysis_output)
    archetype = infer_app_archetype(normalized_analysis)
    if archetype == "game":
        return build_local_game_application(normalized_analysis)

    tables = build_local_table_definitions(normalized_analysis)
    schema_sql = build_local_schema_sql(tables)

    return {
        "solution_summary": build_local_solution_summary(normalized_analysis),
        "database": {
            "tables": tables,
            "schema_sql": schema_sql,
        },
        "backend": {
            "files": build_local_backend_files(normalized_analysis, schema_sql),
        },
        "frontend": {
            "files": build_local_frontend_files(normalized_analysis),
        },
        "run_steps": build_local_run_steps(),
    }


def build_local_solution_summary(analysis_output: dict) -> dict:
    entity_names = [str(entity.get("name", "")).strip() for entity in analysis_output.get("entities", []) if str(entity.get("name", "")).strip()]
    app_name = entity_names[0] if entity_names else "MacroReplacementMVP"
    description = (
        "Metadata-driven CRUD starter generated locally from the workbook analysis. "
        "It turns inferred entities into a runnable React + FastAPI + SQLite application."
    )

    return {
        "name": f"{to_pascal_case(app_name)}App",
        "description": description,
        "architecture": [
            "Frontend (React + Vite with generated forms and tables)",
            "Backend (FastAPI CRUD API driven by inferred entities)",
            "Database (SQLite3 schema created from inferred workbook structure)",
        ],
    }


def infer_app_archetype(analysis_output: dict) -> str:
    parts = []
    for key in ("frontend_modules", "app_flow", "business_rules", "macros", "api_mapping", "entities"):
        value = analysis_output.get(key, [])
        parts.append(json.dumps(value, ensure_ascii=False))
    combined = " ".join(parts).lower()

    game_markers = [
        "game",
        "player",
        "score",
        "level",
        "enemy",
        "maze",
        "puzzle",
        "board",
        "play",
        "win",
        "lose",
        "lives",
        "turn",
        "match",
        "timer",
        "snake",
        "tic tac toe",
        "memory",
        "arcade",
    ]
    if any(marker in combined for marker in game_markers):
        return "game"

    return "crud"


def build_local_table_definitions(analysis_output: dict) -> list[dict]:
    tables = []
    entities = analysis_output.get("entities", [])

    for index, entity in enumerate(entities, start=1):
        display_name = str(entity.get("name") or entity.get("table_name") or f"Entity {index}").strip() or f"Entity {index}"
        table_name = to_snake_case(entity.get("table_name") or entity.get("name") or f"entity_{index}")
        primary_key = to_snake_case(entity.get("primary_key") or "id")
        fields = entity.get("fields", []) if isinstance(entity.get("fields", []), list) else []

        columns = []
        seen = set()

        if primary_key == "id" or primary_key.endswith("_id"):
            columns.append(
                {
                    "name": primary_key,
                    "label": to_pascal_case(primary_key).replace("_", " "),
                    "sqlite_type": "INTEGER",
                    "primary_key": True,
                    "auto_increment": True,
                }
            )
        else:
            columns.append(
                {
                    "name": primary_key,
                    "label": to_pascal_case(primary_key).replace("_", " "),
                    "sqlite_type": infer_sqlite_type(primary_key),
                    "primary_key": True,
                    "auto_increment": False,
                }
            )
        seen.add(primary_key)

        for field in fields:
            column_name = to_snake_case(field)
            if not column_name or column_name in seen:
                continue
            columns.append(
                {
                    "name": column_name,
                    "label": str(field).strip() or to_pascal_case(column_name).replace("_", " "),
                    "sqlite_type": infer_sqlite_type(column_name),
                    "primary_key": False,
                    "auto_increment": False,
                }
            )
            seen.add(column_name)

        if len(columns) == 1:
            columns.extend(
                [
                    {
                        "name": "name",
                        "label": "Name",
                        "sqlite_type": "TEXT",
                        "primary_key": False,
                        "auto_increment": False,
                    },
                    {
                        "name": "notes",
                        "label": "Notes",
                        "sqlite_type": "TEXT",
                        "primary_key": False,
                        "auto_increment": False,
                    },
                ]
            )

        tables.append(
            {
                "name": table_name,
                "display_name": display_name,
                "route": table_name,
                "primary_key": primary_key,
                "columns": columns,
            }
        )

    if not tables:
        tables.append(
            {
                "name": "records",
                "display_name": "Records",
                "route": "records",
                "primary_key": "id",
                "columns": [
                    {
                        "name": "id",
                        "label": "Id",
                        "sqlite_type": "INTEGER",
                        "primary_key": True,
                        "auto_increment": True,
                    },
                    {
                        "name": "name",
                        "label": "Name",
                        "sqlite_type": "TEXT",
                        "primary_key": False,
                        "auto_increment": False,
                    },
                    {
                        "name": "notes",
                        "label": "Notes",
                        "sqlite_type": "TEXT",
                        "primary_key": False,
                        "auto_increment": False,
                    },
                ],
            }
        )

    return tables


def build_local_schema_sql(tables: list[dict]) -> str:
    statements = []
    for table in tables:
        table_name = str(table.get("name", "records")).strip() or "records"
        columns = table.get("columns", []) if isinstance(table.get("columns", []), list) else []
        if not columns:
            columns = [
                {"name": "id", "sqlite_type": "INTEGER", "primary_key": True, "auto_increment": True},
                {"name": "name", "sqlite_type": "TEXT", "primary_key": False, "auto_increment": False},
            ]
        column_sql = ",\n  ".join(column_to_sql(column) for column in columns)
        statements.append(f'CREATE TABLE IF NOT EXISTS "{table_name}" (\n  {column_sql}\n);')
    return "\n\n".join(statements)


def build_local_backend_files(analysis_output: dict, schema_sql: str) -> list[dict]:
    entity_payload = build_local_table_definitions(analysis_output)
    metadata_payload = {
        "solution_summary": build_local_solution_summary(analysis_output),
        "entities": entity_payload,
        "api_mapping": analysis_output.get("api_mapping", []),
        "business_rules": analysis_output.get("business_rules", []),
        "frontend_modules": analysis_output.get("frontend_modules", []),
        "app_flow": analysis_output.get("app_flow", []),
        "macros": analysis_output.get("macros", []),
    }
    metadata_json = json.dumps(metadata_payload, indent=2, ensure_ascii=False)

    main_py = f'''import json
import sqlite3
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

DB_PATH = Path(__file__).with_name("app.db")
SCHEMA_SQL = """{schema_sql}"""
APP_METADATA = json.loads(r"""{metadata_json}""")
ENTITY_CONFIG = APP_METADATA["entities"]

app = FastAPI(title="Generated Macro Replacement MVP")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_connection() -> sqlite3.Connection:
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def init_db() -> None:
    with get_connection() as connection:
        connection.executescript(SCHEMA_SQL)


def get_columns(entity: dict) -> list[dict]:
    return entity.get("columns", []) if isinstance(entity.get("columns", []), list) else []


def get_primary_key(entity: dict) -> dict:
    for column in get_columns(entity):
        if column.get("primary_key"):
            return column
    return {{"name": entity.get("primary_key", "id"), "sqlite_type": "TEXT", "auto_increment": False}}


def normalize_value(column: dict, value):
    if value in (None, ""):
        return None

    sqlite_type = str(column.get("sqlite_type", "TEXT")).upper()
    if sqlite_type == "INTEGER":
        try:
            return int(value)
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"Invalid integer value for {{column['name']}}.") from exc
    if sqlite_type == "REAL":
        try:
            return float(value)
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"Invalid number value for {{column['name']}}.") from exc
    return str(value)


def row_to_dict(row):
    return dict(row) if row is not None else None


def fetch_record(connection: sqlite3.Connection, entity: dict, record_id):
    table_name = entity["name"]
    primary_key = get_primary_key(entity)["name"]
    query = f'SELECT * FROM "{{table_name}}" WHERE "{{primary_key}}" = ?'
    return connection.execute(query, (record_id,)).fetchone()


def make_list_handler(entity: dict):
    def list_records():
        table_name = entity["name"]
        primary_key = get_primary_key(entity)["name"]
        query = f'SELECT * FROM "{{table_name}}" ORDER BY "{{primary_key}}" DESC'
        with get_connection() as connection:
            rows = connection.execute(query).fetchall()
        return [dict(row) for row in rows]

    return list_records


def make_create_handler(entity: dict):
    def create_record(payload: dict):
        columns = get_columns(entity)
        primary_key = get_primary_key(entity)
        insert_columns = []
        placeholders = []
        values = []

        for column in columns:
            column_name = column["name"]
            if column_name == primary_key["name"] and primary_key.get("auto_increment"):
                continue
            insert_columns.append(column_name)
            placeholders.append("?")
            values.append(normalize_value(column, payload.get(column_name)))

        if not insert_columns:
            raise HTTPException(status_code=400, detail="No writable columns are configured for this entity.")

        table_name = entity["name"]
        columns_sql = ", ".join(f'"{{column_name}}"' for column_name in insert_columns)
        placeholders_sql = ", ".join(placeholders)
        query = f'INSERT INTO "{{table_name}}" ({{columns_sql}}) VALUES ({{placeholders_sql}})'

        with get_connection() as connection:
            cursor = connection.execute(query, values)
            connection.commit()
            record_id = cursor.lastrowid if primary_key.get("auto_increment") else payload.get(primary_key["name"])
            record = fetch_record(connection, entity, record_id)

        return row_to_dict(record)

    return create_record


def make_update_handler(entity: dict):
    def update_record(record_id: str, payload: dict):
        columns = get_columns(entity)
        primary_key = get_primary_key(entity)
        updates = []
        values = []

        for column in columns:
            column_name = column["name"]
            if column_name == primary_key["name"]:
                continue
            updates.append(f'"{{column_name}}" = ?')
            values.append(normalize_value(column, payload.get(column_name)))

        if not updates:
            raise HTTPException(status_code=400, detail="No updatable columns are configured for this entity.")

        normalized_id = normalize_value(primary_key, record_id)
        table_name = entity["name"]
        query = f'UPDATE "{{table_name}}" SET {{", ".join(updates)}} WHERE "{{primary_key["name"]}}" = ?'

        with get_connection() as connection:
            cursor = connection.execute(query, values + [normalized_id])
            if cursor.rowcount == 0:
                raise HTTPException(status_code=404, detail="Record not found.")
            connection.commit()
            record = fetch_record(connection, entity, normalized_id)

        return row_to_dict(record)

    return update_record


def make_delete_handler(entity: dict):
    def delete_record(record_id: str):
        primary_key = get_primary_key(entity)
        normalized_id = normalize_value(primary_key, record_id)
        table_name = entity["name"]
        query = f'DELETE FROM "{{table_name}}" WHERE "{{primary_key["name"]}}" = ?'
        with get_connection() as connection:
            cursor = connection.execute(query, (normalized_id,))
            if cursor.rowcount == 0:
                raise HTTPException(status_code=404, detail="Record not found.")
            connection.commit()
        return {{"deleted": True, "record_id": normalized_id}}

    return delete_record


@app.on_event("startup")
def startup() -> None:
    init_db()


@app.get("/health")
def health() -> dict:
    return {{"status": "ok"}}


@app.get("/meta")
def meta() -> dict:
    return APP_METADATA


@app.get("/dashboard")
def dashboard() -> dict:
    counts = []
    with get_connection() as connection:
        for entity in ENTITY_CONFIG:
            table_name = entity["name"]
            total = connection.execute(f'SELECT COUNT(*) AS total FROM "{{table_name}}"').fetchone()["total"]
            counts.append(
                {{
                    "name": entity.get("display_name", table_name),
                    "route": entity.get("route", table_name),
                    "table": table_name,
                    "total": total,
                }}
            )
    return {{"entities": counts}}


for entity in ENTITY_CONFIG:
    route_name = entity["route"]
    app.add_api_route(f"/api/{{route_name}}", make_list_handler(entity), methods=["GET"], name=f"list_{{route_name}}")
    app.add_api_route(f"/api/{{route_name}}", make_create_handler(entity), methods=["POST"], name=f"create_{{route_name}}")
    app.add_api_route(f"/api/{{route_name}}/{{{{record_id}}}}", make_update_handler(entity), methods=["PUT"], name=f"update_{{route_name}}")
    app.add_api_route(f"/api/{{route_name}}/{{{{record_id}}}}", make_delete_handler(entity), methods=["DELETE"], name=f"delete_{{route_name}}")
'''

    requirements = """fastapi>=0.115.0
uvicorn>=0.34.0
"""
    readme = """# Backend Starter

This backend was generated locally from workbook analysis.
It exposes:
- `/health` for health checks
- `/meta` for generated entity and workflow metadata
- `/dashboard` for record counts
- CRUD APIs under `/api/<entity-route>`
"""

    return [
        {
            "path": "backend/main.py",
            "description": "FastAPI CRUD backend generated from inferred entities.",
            "content": main_py,
        },
        {
            "path": "backend/requirements.txt",
            "description": "Backend requirements.",
            "content": requirements,
        },
        {
            "path": "backend/.env.example",
            "description": "Sample backend environment file.",
            "content": "PORT=8000\n",
        },
        {
            "path": "backend/README.md",
            "description": "Backend starter notes.",
            "content": readme,
        },
    ]


def build_local_frontend_files(analysis_output: dict) -> list[dict]:
    summary = build_local_solution_summary(analysis_output)
    index_html = """<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>Generated Macro Replacement</title>
  </head>
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.jsx"></script>
  </body>
</html>
"""

    app_jsx = f'''import {{ useEffect, useMemo, useState }} from "react";
import {{ createRecord, deleteRecord, fetchDashboard, fetchEntityRecords, fetchMeta, updateRecord }} from "./api";
import "./styles.css";

const summary = {json.dumps(summary, ensure_ascii=False, indent=2)};

function buildEmptyForm(entity) {{
  const values = {{}};
  (entity?.columns || []).forEach((column) => {{
    if (column.auto_increment) return;
    values[column.name] = "";
  }});
  return values;
}}

export default function App() {{
  const [meta, setMeta] = useState(null);
  const [dashboard, setDashboard] = useState([]);
  const [activeRoute, setActiveRoute] = useState("");
  const [records, setRecords] = useState([]);
  const [formState, setFormState] = useState({{}});
  const [editingRecordId, setEditingRecordId] = useState(null);
  const [status, setStatus] = useState("Loading generated application...");
  const [error, setError] = useState("");

  const entities = meta?.entities || [];
  const activeEntity = useMemo(
    () => entities.find((entity) => entity.route === activeRoute) || entities[0] || null,
    [entities, activeRoute]
  );

  useEffect(() => {{
    async function loadApp() {{
      try {{
        const [metaPayload, dashboardPayload] = await Promise.all([fetchMeta(), fetchDashboard()]);
        setMeta(metaPayload);
        setDashboard(dashboardPayload.entities || []);
        const firstRoute = metaPayload.entities?.[0]?.route || "";
        setActiveRoute(firstRoute);
        setFormState(buildEmptyForm(metaPayload.entities?.[0]));
        setStatus("Application ready.");
      }} catch (loadError) {{
        setError(loadError.message || "Failed to load generated application.");
        setStatus("");
      }}
    }}

    loadApp();
  }}, []);

  useEffect(() => {{
    async function loadRecords() {{
      if (!activeEntity) {{
        setRecords([]);
        return;
      }}

      try {{
        const rows = await fetchEntityRecords(activeEntity.route);
        setRecords(rows);
        setFormState((current) => (Object.keys(current).length ? current : buildEmptyForm(activeEntity)));
      }} catch (loadError) {{
        setError(loadError.message || "Failed to load records.");
      }}
    }}

    loadRecords();
  }}, [activeEntity]);

  function handleEntityChange(route) {{
    setActiveRoute(route);
    const entity = entities.find((item) => item.route === route);
    setEditingRecordId(null);
    setFormState(buildEmptyForm(entity));
    setError("");
    setStatus(entity ? `Working with ${{entity.display_name}}.` : "");
  }}

  function handleInputChange(fieldName, value) {{
    setFormState((current) => ({{ ...current, [fieldName]: value }}));
  }}

  function startCreate() {{
    if (!activeEntity) return;
    setEditingRecordId(null);
    setFormState(buildEmptyForm(activeEntity));
  }}

  function startEdit(record) {{
    if (!activeEntity) return;
    const nextState = buildEmptyForm(activeEntity);
    Object.keys(nextState).forEach((key) => {{
      nextState[key] = record?.[key] ?? "";
    }});
    setEditingRecordId(record?.[activeEntity.primary_key] ?? null);
    setFormState(nextState);
  }}

  async function handleSubmit(event) {{
    event.preventDefault();
    if (!activeEntity) return;

    try {{
      setError("");
      if (editingRecordId === null) {{
        await createRecord(activeEntity.route, formState);
        setStatus(`${{activeEntity.display_name}} record created.`);
      }} else {{
        await updateRecord(activeEntity.route, editingRecordId, formState);
        setStatus(`${{activeEntity.display_name}} record updated.`);
      }}

      const [rows, dashboardPayload] = await Promise.all([fetchEntityRecords(activeEntity.route), fetchDashboard()]);
      setRecords(rows);
      setDashboard(dashboardPayload.entities || []);
      setEditingRecordId(null);
      setFormState(buildEmptyForm(activeEntity));
    }} catch (submitError) {{
      setError(submitError.message || "Failed to save record.");
    }}
  }}

  async function handleDelete(recordId) {{
    if (!activeEntity) return;

    try {{
      setError("");
      await deleteRecord(activeEntity.route, recordId);
      const [rows, dashboardPayload] = await Promise.all([fetchEntityRecords(activeEntity.route), fetchDashboard()]);
      setRecords(rows);
      setDashboard(dashboardPayload.entities || []);
      if (editingRecordId === recordId) {{
        setEditingRecordId(null);
        setFormState(buildEmptyForm(activeEntity));
      }}
      setStatus(`${{activeEntity.display_name}} record deleted.`);
    }} catch (deleteError) {{
      setError(deleteError.message || "Failed to delete record.");
    }}
  }}

  const visibleColumns = activeEntity?.columns || [];

  return (
    <div className="appShell">
      <main className="page">
        <section className="hero">
          <p className="eyebrow">Generated App</p>
          <h1>{{summary.name}}</h1>
          <p className="subtitle">{{summary.description}}</p>
        </section>

        <section className="dashboardGrid">
          {{dashboard.map((item) => (
            <article className="statCard" key={{item.route}}>
              <p className="sectionTag">{{item.name}}</p>
              <strong>{{item.total}}</strong>
              <span>{{item.table}}</span>
            </article>
          ))}}
        </section>

        <section className="workspace">
          <aside className="sidebar">
            <div className="sidebarHeader">
              <p className="sectionTag">Data Modules</p>
              <h2>Entities</h2>
            </div>
            <div className="entityList">
              {{entities.map((entity) => (
                <button
                  key={{entity.route}}
                  type="button"
                  className={{`entityButton ${{activeEntity?.route === entity.route ? "active" : ""}}`}}
                  onClick={{() => handleEntityChange(entity.route)}}
                >
                  <strong>{{entity.display_name}}</strong>
                  <span>{{entity.name}}</span>
                </button>
              ))}}
            </div>
          </aside>

          <section className="content">
            <div className="panelHeader">
              <div>
                <p className="sectionTag">Workspace</p>
                <h2>{{activeEntity?.display_name || "No entity available"}}</h2>
              </div>
              <button className="secondaryButton" type="button" onClick={{startCreate}} disabled={{!activeEntity}}>
                New Record
              </button>
            </div>

            {{status ? <p className="status success">{{status}}</p> : null}}
            {{error ? <p className="status error">{{error}}</p> : null}}

            {{activeEntity ? (
              <div className="contentGrid">
                <section className="panel">
                  <h3>{{editingRecordId === null ? "Create record" : "Edit record"}}</h3>
                  <form className="recordForm" onSubmit={{handleSubmit}}>
                    {{visibleColumns.map((column) => {{
                      if (column.auto_increment) return null;
                      return (
                        <label className="field" key={{column.name}}>
                          <span>{{column.label}}</span>
                          <input
                            value={{formState[column.name] ?? ""}}
                            onChange={{(event) => handleInputChange(column.name, event.target.value)}}
                            placeholder={{`Enter ${{column.label.toLowerCase()}}`}}
                          />
                        </label>
                      );
                    }})}}

                    <div className="formActions">
                      <button className="primaryButton" type="submit">
                        {{editingRecordId === null ? "Create" : "Save changes"}}
                      </button>
                      <button className="secondaryButton" type="button" onClick={{startCreate}}>
                        Reset
                      </button>
                    </div>
                  </form>
                </section>

                <section className="panel">
                  <h3>Records</h3>
                  {{records.length ? (
                    <div className="tableWrap">
                      <table>
                        <thead>
                          <tr>
                            {{visibleColumns.map((column) => (
                              <th key={{column.name}}>{{column.label}}</th>
                            ))}}
                            <th>Actions</th>
                          </tr>
                        </thead>
                        <tbody>
                          {{records.map((record) => (
                            <tr key={{record[activeEntity.primary_key]}}>
                              {{visibleColumns.map((column) => (
                                <td key={{column.name}}>{{formatCell(record[column.name])}}</td>
                              ))}}
                              <td className="rowActions">
                                <button type="button" className="tableButton" onClick={{() => startEdit(record)}}>
                                  Edit
                                </button>
                                <button type="button" className="tableButton danger" onClick={{() => handleDelete(record[activeEntity.primary_key])}}>
                                  Delete
                                </button>
                              </td>
                            </tr>
                          ))}}
                        </tbody>
                      </table>
                    </div>
                  ) : (
                    <p className="emptyState">No records yet. Create the first one using the form.</p>
                  )}}
                </section>
              </div>
            ) : (
              <section className="panel">
                <p className="emptyState">No entities were inferred from the workbook analysis.</p>
              </section>
            )}}
          </section>
        </section>
      </main>
    </div>
  );
}}

function formatCell(value) {{
  if (value === null || value === undefined || value === "") return "-";
  return String(value);
}}
'''

    api_js = '''const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || "http://localhost:8000").replace(/\\/$/, "");

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {})
    },
    ...options
  });

  const contentType = response.headers.get("content-type") || "";
  const data = contentType.includes("application/json") ? await response.json() : await response.text();

  if (!response.ok) {
    const message = typeof data === "object" && data?.detail ? data.detail : "Request failed.";
    throw new Error(message);
  }

  return data;
}

export function fetchMeta() {
  return request("/meta");
}

export function fetchDashboard() {
  return request("/dashboard");
}

export function fetchEntityRecords(route) {
  return request(`/api/${route}`);
}

export function createRecord(route, payload) {
  return request(`/api/${route}`, {
    method: "POST",
    body: JSON.stringify(payload)
  });
}

export function updateRecord(route, recordId, payload) {
  return request(`/api/${route}/${recordId}`, {
    method: "PUT",
    body: JSON.stringify(payload)
  });
}

export function deleteRecord(route, recordId) {
  return request(`/api/${route}/${recordId}`, {
    method: "DELETE"
  });
}
'''

    main_jsx = '''import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App";

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
'''

    styles_css = """:root {
  --surface: rgba(255, 251, 244, 0.92);
  --surface-strong: #fffdf9;
  --text: #1f2933;
  --muted: #5d6975;
  --line: rgba(44, 62, 80, 0.12);
  --accent: #0d6b61;
  --accent-deep: #0a5048;
  --shadow: 0 22px 60px rgba(39, 30, 18, 0.12);
  font-family: "Aptos", "Segoe UI", sans-serif;
  color: var(--text);
}

* {
  box-sizing: border-box;
}

body {
  margin: 0;
  min-height: 100vh;
  background:
    radial-gradient(circle at top left, rgba(200, 125, 51, 0.2), transparent 25%),
    radial-gradient(circle at bottom right, rgba(13, 107, 97, 0.2), transparent 24%),
    linear-gradient(180deg, #fbf6ed 0%, #efe4d2 100%);
}

button,
input {
  font: inherit;
}

.appShell {
  min-height: 100vh;
}

.page {
  width: min(1200px, calc(100vw - 2rem));
  margin: 0 auto;
  padding: 2rem 0 3rem;
}

.hero,
.panel,
.sidebar,
.statCard {
  border: 1px solid var(--line);
  border-radius: 24px;
  background: var(--surface);
  box-shadow: var(--shadow);
}

.hero,
.panel,
.sidebar,
.statCard,
.content {
  padding: 1.25rem;
}

.eyebrow,
.sectionTag {
  margin: 0;
  text-transform: uppercase;
  letter-spacing: 0.16em;
  font-size: 0.74rem;
  color: var(--accent-deep);
}

h1 {
  margin: 0.6rem 0 0.75rem;
  font-size: clamp(2.5rem, 5vw, 4.8rem);
  line-height: 0.96;
  font-family: Georgia, "Times New Roman", serif;
}

h2,
h3 {
  margin-top: 0;
}

.subtitle,
.entityButton span,
.statCard span,
.field span,
.emptyState {
  color: var(--muted);
}

.dashboardGrid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 1rem;
  margin-top: 1rem;
}

.statCard strong {
  display: block;
  margin-top: 0.4rem;
  font-size: 2rem;
}

.workspace {
  display: grid;
  grid-template-columns: 280px minmax(0, 1fr);
  gap: 1rem;
  margin-top: 1rem;
}

.entityList,
.recordForm {
  display: grid;
  gap: 0.75rem;
}

.entityButton {
  width: 100%;
  padding: 0.9rem 1rem;
  border: 1px solid var(--line);
  border-radius: 18px;
  background: var(--surface-strong);
  text-align: left;
  cursor: pointer;
}

.entityButton strong,
.entityButton span {
  display: block;
}

.entityButton.active {
  border-color: rgba(13, 107, 97, 0.4);
  background: rgba(13, 107, 97, 0.1);
}

.panelHeader,
.formActions,
.rowActions {
  display: flex;
  justify-content: space-between;
  gap: 0.75rem;
  flex-wrap: wrap;
}

.contentGrid {
  display: grid;
  grid-template-columns: minmax(280px, 360px) minmax(0, 1fr);
  gap: 1rem;
}

.field {
  display: grid;
  gap: 0.35rem;
}

.field input {
  width: 100%;
  padding: 0.82rem 0.95rem;
  border: 1px solid var(--line);
  border-radius: 14px;
  background: #fffdf9;
}

.primaryButton,
.secondaryButton,
.tableButton {
  border-radius: 999px;
  padding: 0.75rem 1.1rem;
  cursor: pointer;
  font-weight: 700;
}

.primaryButton {
  border: 0;
  background: linear-gradient(135deg, var(--accent-deep), var(--accent));
  color: #fff;
}

.secondaryButton,
.tableButton {
  border: 1px solid var(--line);
  background: var(--surface-strong);
  color: var(--text);
}

.tableButton.danger {
  color: #8b2e1e;
}

.status {
  margin: 1rem 0;
  padding: 0.85rem 1rem;
  border-radius: 16px;
  font-weight: 600;
}

.status.success {
  border: 1px solid rgba(13, 107, 97, 0.22);
  background: rgba(13, 107, 97, 0.1);
  color: var(--accent-deep);
}

.status.error {
  border: 1px solid rgba(167, 57, 35, 0.24);
  background: rgba(167, 57, 35, 0.08);
  color: #8f2d1d;
}

.tableWrap {
  overflow-x: auto;
}

table {
  width: 100%;
  border-collapse: collapse;
}

th,
td {
  padding: 0.85rem 0.75rem;
  border-bottom: 1px solid var(--line);
  text-align: left;
  vertical-align: top;
}

th {
  color: var(--accent-deep);
  font-size: 0.86rem;
  text-transform: uppercase;
  letter-spacing: 0.06em;
}

@media (max-width: 900px) {
  .workspace,
  .contentGrid {
    grid-template-columns: 1fr;
  }
}
"""

    vite_config = '''import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()]
});
'''

    package_json = json.dumps(
        {
            "name": "generated-frontend",
            "private": True,
            "version": "0.1.0",
            "type": "module",
            "scripts": {
                "dev": "vite",
                "build": "vite build",
                "preview": "vite preview",
            },
            "dependencies": {
                "react": "^18.3.1",
                "react-dom": "^18.3.1",
            },
            "devDependencies": {
                "@vitejs/plugin-react": "^4.3.4",
                "vite": "^5.4.10",
            },
        },
        indent=2,
    )

    return [
        {
            "path": "frontend/index.html",
            "description": "Frontend HTML entry point.",
            "content": index_html,
        },
        {
            "path": "frontend/package.json",
            "description": "React/Vite package manifest.",
            "content": package_json,
        },
        {
            "path": "frontend/vite.config.js",
            "description": "Vite configuration.",
            "content": vite_config,
        },
        {
            "path": "frontend/.env.example",
            "description": "Sample frontend environment file.",
            "content": "VITE_API_BASE_URL=http://localhost:8000\n",
        },
        {
            "path": "frontend/src/api.js",
            "description": "Frontend API client for the generated backend.",
            "content": api_js,
        },
        {
            "path": "frontend/src/App.jsx",
            "description": "Generated metadata-driven CRUD workspace.",
            "content": app_jsx,
        },
        {
            "path": "frontend/src/main.jsx",
            "description": "React entry file.",
            "content": main_jsx,
        },
        {
            "path": "frontend/src/styles.css",
            "description": "Styles for the generated frontend.",
            "content": styles_css,
        },
    ]


def build_local_game_application(analysis_output: dict) -> dict:
    concept = build_game_concept(analysis_output)
    schema_sql = build_game_schema_sql()

    return {
        "solution_summary": {
            "name": concept["app_name"],
            "description": concept["description"],
            "architecture": [
                "Frontend (React + Vite playable game UI)",
                "Backend (FastAPI game config and leaderboard API)",
                "Database (SQLite leaderboard storage)",
            ],
        },
        "database": {
            "tables": [
                {
                    "name": "scores",
                    "columns": [
                        {"name": "id", "sqlite_type": "INTEGER", "primary_key": True, "auto_increment": True},
                        {"name": "player_name", "sqlite_type": "TEXT", "primary_key": False, "auto_increment": False},
                        {"name": "score", "sqlite_type": "INTEGER", "primary_key": False, "auto_increment": False},
                        {"name": "duration_seconds", "sqlite_type": "INTEGER", "primary_key": False, "auto_increment": False},
                        {"name": "created_at", "sqlite_type": "TEXT", "primary_key": False, "auto_increment": False},
                    ],
                }
            ],
            "schema_sql": schema_sql,
        },
        "backend": {
            "files": build_local_game_backend_files(concept, schema_sql),
        },
        "frontend": {
            "files": build_local_game_frontend_files(concept),
        },
        "run_steps": build_local_run_steps(),
    }


def build_game_concept(analysis_output: dict) -> dict:
    modules = analysis_output.get("frontend_modules", [])
    app_flow = analysis_output.get("app_flow", [])
    macros = analysis_output.get("macros", [])
    entities = analysis_output.get("entities", [])
    source_text = " ".join(
        [
            json.dumps(modules, ensure_ascii=False),
            json.dumps(app_flow, ensure_ascii=False),
            json.dumps(macros, ensure_ascii=False),
            json.dumps(entities, ensure_ascii=False),
        ]
    ).lower()

    title_seed = ""
    for entity in entities:
        title_seed = str(entity.get("name") or entity.get("table_name") or "").strip()
        if title_seed:
            break
    app_name = f"{to_pascal_case(title_seed or 'Arcade')}Game"

    if "snake" in source_text:
        theme = "Snake"
        objective = "Grow the snake, avoid crashing, and chase the highest score."
        mechanic = "snake"
    elif "tic tac toe" in source_text or "nought" in source_text:
        theme = "Tic-Tac-Toe"
        objective = "Take turns, line up three marks, and restart instantly for another round."
        mechanic = "board"
    elif "memory" in source_text or "match" in source_text:
        theme = "Memory Match"
        objective = "Flip tiles, match pairs quickly, and finish with the lowest time."
        mechanic = "memory"
    else:
        theme = "Target Rush"
        objective = "Hit moving targets before the timer runs out and submit your score to the leaderboard."
        mechanic = "clicker"

    return {
        "app_name": app_name,
        "theme": theme,
        "objective": objective,
        "description": f"Playable {theme.lower()} experience generated from the workbook analysis with a live game loop and leaderboard.",
        "mechanic": mechanic,
    }


def build_game_schema_sql() -> str:
    return """CREATE TABLE IF NOT EXISTS scores (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  player_name TEXT NOT NULL,
  score INTEGER NOT NULL,
  duration_seconds INTEGER NOT NULL,
  created_at TEXT NOT NULL
);"""


def build_local_game_backend_files(concept: dict, schema_sql: str) -> list[dict]:
    config_json = json.dumps(concept, ensure_ascii=False, indent=2)
    main_py = f'''import json
import sqlite3
from datetime import datetime, UTC
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

DB_PATH = Path(__file__).with_name("app.db")
SCHEMA_SQL = """{schema_sql}"""
GAME_CONFIG = json.loads(r"""{config_json}""")

app = FastAPI(title=GAME_CONFIG["app_name"])
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_connection() -> sqlite3.Connection:
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def init_db() -> None:
    with get_connection() as connection:
        connection.executescript(SCHEMA_SQL)


@app.on_event("startup")
def startup() -> None:
    init_db()


@app.get("/health")
def health() -> dict:
    return {{"status": "ok"}}


@app.get("/config")
def config() -> dict:
    return GAME_CONFIG


@app.get("/scores")
def list_scores() -> list[dict]:
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT id, player_name, score, duration_seconds, created_at FROM scores ORDER BY score DESC, id ASC LIMIT 10"
        ).fetchall()
    return [dict(row) for row in rows]


@app.post("/scores")
def create_score(payload: dict) -> dict:
    player_name = str(payload.get("player_name", "Player")).strip() or "Player"
    score = int(payload.get("score", 0))
    duration_seconds = int(payload.get("duration_seconds", 0))
    created_at = datetime.now(UTC).isoformat()

    with get_connection() as connection:
        cursor = connection.execute(
            "INSERT INTO scores (player_name, score, duration_seconds, created_at) VALUES (?, ?, ?, ?)",
            (player_name[:40], score, duration_seconds, created_at),
        )
        connection.commit()
        row = connection.execute(
            "SELECT id, player_name, score, duration_seconds, created_at FROM scores WHERE id = ?",
            (cursor.lastrowid,),
        ).fetchone()
    return dict(row)
'''

    return [
        {"path": "backend/main.py", "description": "FastAPI backend for game config and leaderboard.", "content": main_py},
        {"path": "backend/requirements.txt", "description": "Backend requirements.", "content": "fastapi>=0.115.0\nuvicorn>=0.34.0\n"},
        {"path": "backend/.env.example", "description": "Sample backend environment file.", "content": "PORT=8000\n"},
    ]


def build_local_game_frontend_files(concept: dict) -> list[dict]:
    config_json = json.dumps(concept, ensure_ascii=False, indent=2)
    index_html = """<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>Generated Game</title>
  </head>
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.jsx"></script>
  </body>
</html>
"""
    api_js = '''const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || "http://localhost:8000").replace(/\\/$/, "");

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {})
    },
    ...options
  });
  const data = await response.json();
  if (!response.ok) {
    throw new Error(data?.detail || "Request failed.");
  }
  return data;
}

export const fetchConfig = () => request("/config");
export const fetchScores = () => request("/scores");
export const saveScore = (payload) => request("/scores", { method: "POST", body: JSON.stringify(payload) });
'''
    app_jsx = f'''import {{ useEffect, useMemo, useState }} from "react";
import {{ fetchConfig, fetchScores, saveScore }} from "./api";
import "./styles.css";

const fallbackConcept = {config_json};

function randomTarget() {{
  return {{
    x: Math.round(Math.random() * 80) + 5,
    y: Math.round(Math.random() * 60) + 10,
    size: Math.round(Math.random() * 36) + 44
  }};
}}

export default function App() {{
  const [config, setConfig] = useState(fallbackConcept);
  const [scores, setScores] = useState([]);
  const [playerName, setPlayerName] = useState("Player");
  const [running, setRunning] = useState(false);
  const [score, setScore] = useState(0);
  const [secondsLeft, setSecondsLeft] = useState(30);
  const [target, setTarget] = useState(randomTarget());
  const [status, setStatus] = useState("");

  useEffect(() => {{
    fetchConfig().then(setConfig).catch(() => setConfig(fallbackConcept));
    fetchScores().then(setScores).catch(() => setScores([]));
  }}, []);

  useEffect(() => {{
    if (!running) return;
    if (secondsLeft <= 0) {{
      finishGame();
      return;
    }}
    const timer = window.setTimeout(() => setSecondsLeft((current) => current - 1), 1000);
    return () => window.clearTimeout(timer);
  }}, [running, secondsLeft]);

  const accuracyLabel = useMemo(() => {{
    if (score >= 20) return "Elite run";
    if (score >= 10) return "Strong run";
    return "Warm up";
  }}, [score]);

  function startGame() {{
    setRunning(true);
    setScore(0);
    setSecondsLeft(30);
    setTarget(randomTarget());
    setStatus("");
  }}

  async function finishGame() {{
    setRunning(false);
    const payload = {{ player_name: playerName, score, duration_seconds: 30 }};
    try {{
      const saved = await saveScore(payload);
      setScores((current) => [saved, ...current].sort((a, b) => b.score - a.score).slice(0, 10));
      setStatus("Score submitted to the leaderboard.");
    }} catch (error) {{
      setStatus(error.message || "Could not save score.");
    }}
  }}

  function hitTarget() {{
    if (!running) return;
    setScore((current) => current + 1);
    setTarget(randomTarget());
  }}

  return (
    <main className="page">
      <section className="hero">
        <p className="eyebrow">Generated Game</p>
        <h1>{{config.app_name || fallbackConcept.app_name}}</h1>
        <p className="subtitle">{{config.objective || fallbackConcept.objective}}</p>
      </section>

      <section className="hud">
        <article className="card"><span>Score</span><strong>{{score}}</strong></article>
        <article className="card"><span>Time Left</span><strong>{{secondsLeft}}s</strong></article>
        <article className="card"><span>Run Quality</span><strong>{{accuracyLabel}}</strong></article>
      </section>

      <section className="layout">
        <section className="panel">
          <div className="panelHeader">
            <div>
              <p className="sectionTag">Play</p>
              <h2>{{config.theme || fallbackConcept.theme}}</h2>
            </div>
            <button className="primaryButton" type="button" onClick={{startGame}}>
              {{running ? "Restart" : "Start Game"}}
            </button>
          </div>

          <label className="field">
            <span>Player Name</span>
            <input value={{playerName}} onChange={{(event) => setPlayerName(event.target.value)}} maxLength={{40}} />
          </label>

          <div className="arena">
            <button
              type="button"
              className={{`target ${{running ? "live" : ""}}`}}
              style={{{{ left: `${{target.x}}%`, top: `${{target.y}}%`, width: `${{target.size}}px`, height: `${{target.size}}px` }}}}
              onClick={{hitTarget}}
            >
              +
            </button>
            {{!running ? <p className="overlay">Press Start Game to begin.</p> : null}}
          </div>

          {{status ? <p className="status">{{status}}</p> : null}}
        </section>

        <section className="panel">
          <p className="sectionTag">Leaderboard</p>
          <h2>Top Scores</h2>
          {{scores.length ? (
            <ol className="leaderboard">
              {{scores.map((item) => (
                <li key={{item.id}}>
                  <strong>{{item.player_name}}</strong>
                  <span>{{item.score}} pts</span>
                </li>
              ))}}
            </ol>
          ) : (
            <p className="emptyText">No scores yet. Be the first to play.</p>
          )}}
        </section>
      </section>
    </main>
  );
}}
'''
    styles_css = """:root {
  --bg: #0e1a22;
  --surface: rgba(14, 26, 34, 0.82);
  --surface-strong: #132734;
  --text: #f3f7fb;
  --muted: #b3c0cb;
  --accent: #ff8b3d;
  --accent-2: #35d0ba;
  font-family: "Segoe UI", sans-serif;
  color: var(--text);
}
* { box-sizing: border-box; }
body {
  margin: 0;
  min-height: 100vh;
  background:
    radial-gradient(circle at top, rgba(53, 208, 186, 0.18), transparent 30%),
    radial-gradient(circle at bottom right, rgba(255, 139, 61, 0.22), transparent 28%),
    linear-gradient(180deg, #091118 0%, #0f1b24 100%);
}
.page { width: min(1120px, calc(100vw - 2rem)); margin: 0 auto; padding: 2rem 0 3rem; }
.hero, .panel, .card { background: var(--surface); border: 1px solid rgba(255,255,255,0.08); border-radius: 24px; }
.hero, .panel { padding: 1.4rem; box-shadow: 0 20px 50px rgba(0,0,0,0.2); }
.eyebrow, .sectionTag { margin: 0; text-transform: uppercase; letter-spacing: 0.15em; font-size: 0.74rem; color: var(--accent-2); }
h1 { margin: 0.55rem 0 0.7rem; font-size: clamp(2.4rem, 5vw, 4.6rem); line-height: 0.95; }
.subtitle, .emptyText, .status, .field span { color: var(--muted); }
.hud, .layout { display: grid; gap: 1rem; margin-top: 1rem; }
.hud { grid-template-columns: repeat(3, minmax(0, 1fr)); }
.layout { grid-template-columns: minmax(0, 1.6fr) minmax(280px, 0.9fr); }
.card { padding: 1rem; }
.card span { display: block; color: var(--muted); }
.card strong { display: block; margin-top: 0.3rem; font-size: 2rem; }
.panelHeader { display: flex; justify-content: space-between; gap: 1rem; align-items: start; }
.field { display: grid; gap: 0.35rem; margin-top: 1rem; }
.field input { width: 100%; padding: 0.8rem 0.95rem; border-radius: 14px; border: 1px solid rgba(255,255,255,0.12); background: var(--surface-strong); color: var(--text); }
.primaryButton { border: 0; border-radius: 999px; padding: 0.8rem 1.15rem; font-weight: 700; background: linear-gradient(135deg, var(--accent), #ffb066); color: #10202c; cursor: pointer; }
.arena { position: relative; overflow: hidden; min-height: 420px; margin-top: 1rem; border-radius: 22px; background: linear-gradient(180deg, #173649, #102330); }
.target { position: absolute; transform: translate(-50%, -50%); border: 0; border-radius: 999px; background: radial-gradient(circle at 30% 30%, #fff6d5, var(--accent)); color: #12212b; font-size: 1.8rem; font-weight: 900; cursor: pointer; box-shadow: 0 12px 28px rgba(255, 139, 61, 0.28); }
.target.live:hover { transform: translate(-50%, -50%) scale(1.04); }
.overlay { position: absolute; inset: 0; display: grid; place-items: center; color: var(--muted); }
.leaderboard { padding-left: 1.2rem; }
.leaderboard li { display: flex; justify-content: space-between; gap: 1rem; padding: 0.55rem 0; border-bottom: 1px solid rgba(255,255,255,0.08); }
@media (max-width: 900px) { .hud, .layout { grid-template-columns: 1fr; } }
"""
    vite_config = '''import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()]
});
'''
    package_json = json.dumps(
        {
            "name": "generated-game-frontend",
            "private": True,
            "version": "0.1.0",
            "type": "module",
            "scripts": {"dev": "vite", "build": "vite build", "preview": "vite preview"},
            "dependencies": {"react": "^18.3.1", "react-dom": "^18.3.1"},
            "devDependencies": {"@vitejs/plugin-react": "^4.3.4", "vite": "^5.4.10"},
        },
        indent=2,
    )
    return [
        {"path": "frontend/index.html", "description": "Frontend HTML entry point.", "content": index_html},
        {"path": "frontend/package.json", "description": "React/Vite package manifest.", "content": package_json},
        {"path": "frontend/vite.config.js", "description": "Vite configuration.", "content": vite_config},
        {"path": "frontend/.env.example", "description": "Sample frontend environment file.", "content": "VITE_API_BASE_URL=http://localhost:8000\n"},
        {"path": "frontend/src/api.js", "description": "Frontend API client.", "content": api_js},
        {"path": "frontend/src/App.jsx", "description": "Playable generated game UI.", "content": app_jsx},
        {"path": "frontend/src/main.jsx", "description": "React entry file.", "content": 'import React from "react";\nimport ReactDOM from "react-dom/client";\nimport App from "./App";\n\nReactDOM.createRoot(document.getElementById("root")).render(<React.StrictMode><App /></React.StrictMode>);\n'},
        {"path": "frontend/src/styles.css", "description": "Game styles.", "content": styles_css},
    ]


def build_local_run_steps() -> list[str]:
    return [
        "From the generated backend folder, create and activate a Python virtual environment, then install dependencies with `pip install -r requirements.txt`.",
        "From the generated backend folder, start the API with `uvicorn main:app --reload --port 8000`.",
        "From the generated frontend folder, copy `.env.example` to `.env` if needed and set `VITE_API_BASE_URL` to the backend URL.",
        "From the generated frontend folder, install dependencies with `npm install`.",
        "From the generated frontend folder, run the UI with `npm run dev`.",
    ]


def infer_sqlite_type(field_name: str) -> str:
    name = str(field_name or "").strip().lower()
    if any(token in name for token in ["amount", "price", "cost", "total", "rate", "balance", "qty", "quantity"]):
        return "REAL"
    if any(token in name for token in ["count", "number", "age", "year", "id"]):
        return "INTEGER"
    return "TEXT"


def column_to_sql(column: dict) -> str:
    if isinstance(column, str):
        return column

    column_name = str(column.get("name", "field")).strip() or "field"
    sqlite_type = str(column.get("sqlite_type", "TEXT")).strip().upper() or "TEXT"
    if column.get("primary_key") and column.get("auto_increment") and sqlite_type == "INTEGER":
        return f'"{column_name}" INTEGER PRIMARY KEY AUTOINCREMENT'
    if column.get("primary_key"):
        return f'"{column_name}" {sqlite_type} PRIMARY KEY'
    return f'"{column_name}" {sqlite_type}'


def to_snake_case(value) -> str:
    text = re.sub(r"[^A-Za-z0-9]+", "_", str(value or "").strip()).strip("_").lower()
    return text or "field"


def to_pascal_case(value) -> str:
    parts = [part for part in re.split(r"[^A-Za-z0-9]+", str(value or "").strip()) if part]
    return "".join(part[:1].upper() + part[1:] for part in parts) or "Generated"


def normalize_headers(row: tuple | list) -> list[str]:
    headers = []
    for index, value in enumerate(row, start=1):
        text = str(value).strip() if value is not None else ""
        headers.append(text or f"column_{index}")
    return headers


def build_sample_data(rows: list, headers: list[str]) -> list[dict]:
    sample_data = []
    for row in rows[:3]:
        values = list(row)
        record = {}
        for index, header in enumerate(headers):
            value = values[index] if index < len(values) else None
            record[header] = "" if value is None else str(value)
        if any(str(value).strip() for value in record.values()):
            sample_data.append(record)
    return sample_data


def clean_json_response(text: str) -> str:
    cleaned = (text or "").strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:].strip()
    return cleaned
