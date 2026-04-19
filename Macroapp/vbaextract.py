import re
import tempfile
from pathlib import Path

import streamlit as st
from oletools.olevba import VBA_Parser


DEFAULT_SAMPLE = "master-chef-clock.xlsm"
SUPPORTED_TYPES = ["xlsm", "xlam", "xls", "docm", "dotm", "pptm"]


def extract_vba_from_file(file_bytes: bytes, suffix: str) -> tuple[str, list[dict], str]:
    normalized_suffix = suffix.lower().lstrip(".")
    if normalized_suffix not in SUPPORTED_TYPES:
        supported = ", ".join(f".{item}" for item in SUPPORTED_TYPES)
        return "", [], f"Please upload a supported macro-enabled Office file: {supported}."

    temp_path = ""
    parser = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=f".{normalized_suffix}") as temp_file:
            temp_file.write(file_bytes)
            temp_path = temp_file.name

        parser = VBA_Parser(temp_path)
        if not parser.detect_vba_macros():
            return "", [], "The file was opened, but no VBA macros were detected."

        modules = []
        module_rows = []
        for (_, _, vba_filename, vba_code) in parser.extract_macros():
            module_name = vba_filename or "Module"
            module_code = vba_code or ""
            modules.append(f"'=== {module_name} ===\n{module_code}")
            module_rows.append(
                {
                    "module": module_name,
                    "lines": len(module_code.splitlines()),
                    "procedures": len(extract_procedures(module_code)),
                }
            )

        return "\n\n".join(modules), module_rows, "VBA code extracted successfully with olevba."
    finally:
        if parser is not None:
            parser.close()
        if temp_path:
            Path(temp_path).unlink(missing_ok=True)


def extract_procedures(vba_code: str) -> list[dict]:
    pattern = re.compile(
        r"(?ims)^\s*(?:Public|Private|Friend|Static\s+)?(Sub|Function)\s+([A-Za-z_][A-Za-z0-9_]*)\b.*?$"
        r"(.*?)^\s*End\s+\1\b"
    )
    procedures = []
    for match in pattern.finditer(vba_code or ""):
        procedure_type = match.group(1).strip()
        name = match.group(2).strip()
        body = match.group(3).strip()
        procedures.append(
            {
                "type": procedure_type,
                "name": name,
                "purpose": infer_purpose(body),
                "logic": summarize_logic(body),
            }
        )
    return procedures


def infer_purpose(macro_body: str) -> str:
    for raw_line in macro_body.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("'"):
            comment = line.lstrip("'").strip()
            if comment:
                return comment
            continue
        if line.lower().startswith("rem "):
            return line[4:].strip()
        return f"Starts by executing: {line[:100]}"
    return "Purpose could not be inferred from the extracted VBA body."


def summarize_logic(macro_body: str) -> str:
    lowered = macro_body.lower()
    flags = []
    if "if " in lowered or "select case" in lowered:
        flags.append("contains conditions")
    if "for " in lowered or "do while" in lowered or "do until" in lowered:
        flags.append("uses loops")
    if "range(" in lowered or "cells(" in lowered:
        flags.append("reads or writes worksheet cells")
    if "worksheetfunction" in lowered or "=" in macro_body:
        flags.append("performs calculations or formula work")
    if "msgbox" in lowered or "inputbox" in lowered:
        flags.append("interacts with the user")
    if "save" in lowered or "export" in lowered or "print" in lowered:
        flags.append("creates output or persists data")
    return ", ".join(flags) if flags else "No obvious logic pattern detected."


def analyze_vba(vba_code: str) -> tuple[list[dict], dict]:
    procedures = extract_procedures(vba_code)
    summary = {
        "module_count": vba_code.count("'==="),
        "procedure_count": len(procedures),
        "has_conditions": any("contains conditions" in item["logic"] for item in procedures),
        "has_loops": any("uses loops" in item["logic"] for item in procedures),
        "touches_sheets": any("worksheet cells" in item["logic"] for item in procedures),
        "user_interaction": any("interacts with the user" in item["logic"] for item in procedures),
    }
    return procedures, summary


def read_sample_file() -> tuple[bytes | None, str]:
    sample_path = Path(__file__).with_name(DEFAULT_SAMPLE)
    if not sample_path.exists():
        return None, f"Sample file not found: {sample_path.name}"
    return sample_path.read_bytes(), sample_path.suffix


def render_instructions() -> None:
    st.subheader("Workflow")
    st.markdown(
        """
1. Install the `oletools` package from PyPI.
2. Open or upload the Office document that contains the macro.
3. Use `olevba` through this UI to extract the VBA source.
4. Review the extracted code and the generated logic summary.
5. Use the extracted code for deeper manual analysis or downstream app planning.
        """
    )
    st.caption("For package documentation, see the oletools project and the `olevba` examples included with it.")


def main() -> None:
    st.set_page_config(page_title="olevba UI", page_icon="XLS", layout="wide")

    st.title("olevba Macro Extractor")
    st.write("Inspect VBA code from macro-enabled Office documents and get a quick logic summary in the UI.")
    render_instructions()

    use_sample = st.checkbox("Use bundled sample workbook", value=True)
    uploaded_file = None if use_sample else st.file_uploader(
        "Upload a macro-enabled Office file",
        type=SUPPORTED_TYPES,
    )

    file_bytes = None
    suffix = ""
    file_name = ""

    if use_sample:
        file_bytes, suffix = read_sample_file()
        file_name = DEFAULT_SAMPLE
        if file_bytes is None:
            st.error(suffix)
            return
    elif uploaded_file is not None:
        file_bytes = uploaded_file.getvalue()
        suffix = Path(uploaded_file.name).suffix
        file_name = uploaded_file.name

    if st.button("Extract And Analyze VBA", type="primary", disabled=file_bytes is None):
        vba_code, modules, message = extract_vba_from_file(file_bytes=file_bytes, suffix=suffix)

        st.subheader("Extraction Status")
        if vba_code:
            st.success(message)
        else:
            st.warning(message)

        st.write(f"**File:** {file_name or 'No file selected'}")

        left, right = st.columns([1, 2])

        with left:
            st.subheader("Detected Modules")
            if modules:
                st.dataframe(modules, use_container_width=True, hide_index=True)
            else:
                st.info("No VBA modules were returned.")

        with right:
            st.subheader("VBA Analysis")
            if vba_code:
                procedures, summary = analyze_vba(vba_code)
                metric_cols = st.columns(4)
                metric_cols[0].metric("Modules", summary["module_count"])
                metric_cols[1].metric("Procedures", summary["procedure_count"])
                metric_cols[2].metric("Conditions", "Yes" if summary["has_conditions"] else "No")
                metric_cols[3].metric("Loops", "Yes" if summary["has_loops"] else "No")

                st.write("**High-level signals**")
                st.write(
                    {
                        "touches_sheets": summary["touches_sheets"],
                        "user_interaction": summary["user_interaction"],
                    }
                )

                st.write("**Detected procedures**")
                if procedures:
                    st.dataframe(procedures, use_container_width=True, hide_index=True)
                else:
                    st.info("No individual Sub or Function blocks were detected in the extracted code.")
            else:
                st.info("Analysis will appear here after successful extraction.")

        st.subheader("Extracted VBA Code")
        if vba_code:
            st.code(vba_code, language="vb")
        else:
            st.info("No VBA code to display.")


if __name__ == "__main__":
    main()
