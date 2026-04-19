from unittest import result

import streamlit as st
import json
import os
from typing import Dict, Any

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.agents import create_react_agent, initialize_agent, Tool
from langchain.agents import AgentType
from langchain.agents import create_tool_calling_agent, AgentExecutor
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from dotenv import load_dotenv
import os

load_dotenv() 

GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
# ========== CONFIG ==========
llm = ChatGoogleGenerativeAI(
    model="gemini-2.0-flash",
    temperature=0.3

)

# ========== TOOL 1: Dynamic Planning Tool (LLM-driven) ==========

def dynamic_planner(project_json: str) -> str:
    prompt = f"""
You are an autonomous project planning engine.

STEP 1:
Design a high-level solution strategy for this project.
Explain architecture, core approach, and major technical decisions.

STEP 2:
Based strictly on the chosen solution strategy,
derive:

- Work Breakdown Structure
- Task list
- Task assignments
- Estimated hours
- Phase grouping
- Risk analysis
- Safety policies

IMPORTANT:
- All tasks must directly support the solution strategy.
- Do not invent unrelated tasks.
- Ensure consistency between solution, tasks, and risks.
- Output STRICT JSON.

Project Data:
{project_json}
"""
    return llm.predict(prompt)

# ========== TOOL 2: Workload Validator (Deterministic) ==========

# def validate_workload(plan_json: str) -> str:
    try:
        plan = json.loads(plan_json)
    except:
        return plan_json  # If invalid, return raw

    workload = {}

    for phase in plan.get("phases", []):
        for task in phase.get("tasks", []):
            member = task["assigned_to"]
            hours = task["estimated_hours"]
            workload[member] = workload.get(member, 0) + hours

    plan["workload_summary"] = workload
    return json.dumps(plan, indent=2)

def validate_workload(plan_json: str) -> str:
    try:
        plan = json.loads(plan_json)
    except:
        return plan_json

    workload = {}

    # Build hours lookup
    hours_lookup = {
        item["task"]: item["hours"]
        for item in plan.get("estimated_hours_per_task", [])
    }

    for assignment in plan.get("task_assignments", []):
        task_name = assignment["task"]
        assignee = assignment["assignee"]

        task_hours = hours_lookup.get(task_name, 0)

        workload[assignee] = workload.get(assignee, 0) + task_hours

    plan["workload_summary"] = workload

    return json.dumps(plan, indent=2)

#--------- TOOL 3: Schedule Builder (Deterministic) ==========
from datetime import datetime, timedelta

def build_schedule(plan_json: str) -> str:
    try:
        plan = json.loads(plan_json)
    except:
        return plan_json

    start_date = datetime.today()

    schedule_rows = []
    current_date = start_date

    for task in plan.get("task_list", []):
        hours = task["estimated_hours"]
        days_needed = max(1, hours // 8)

        end_date = current_date + timedelta(days=days_needed)

        schedule_rows.append({
            "Task Name": task["task_name"],
            "Sub Task": task.get("description", ""),
            "Assigned To": task["assigned_to"],
            "Estimated Hours": hours,
            "Start Date": current_date.strftime("%Y-%m-%d"),
            "End Date": end_date.strftime("%Y-%m-%d")
        })

        current_date = end_date

    plan["excel_schedule"] = schedule_rows
    return json.dumps(plan, indent=2)

#--------- TOOL 4: Excel Exporter (Deterministic) ==========
from openpyxl import Workbook

def export_to_excel(plan_json: str) -> str:
    try:
        plan = json.loads(plan_json)
    except:
        return "Invalid JSON"

    wb = Workbook()
    ws = wb.active
    ws.title = "Project Plan"

    # Write Solution Phase
    ws.append(["SOLUTION PHASE"])
    ws.append([json.dumps(plan.get("solution_strategy", {}), indent=2)])
    ws.append([])

    # Header
    ws.append([
        "Task Name",
        "Sub Task",
        "Assigned To",
        "Estimated Hours",
        "Start Date",
        "End Date"
    ])

    for row in plan.get("excel_schedule", []):
        ws.append([
            row["Task Name"],
            row["Sub Task"],
            row["Assigned To"],
            row["Estimated Hours"],
            row["Start Date"],
            row["End Date"]
        ])

    file_path = "project_plan.xlsx"
    wb.save(file_path)

    return f"Excel generated at {file_path}"
# ========== REGISTER TOOLS ==========

tools = [
    Tool(
        name="DynamicPlanner",
        func=dynamic_planner,
        description="Generate full autonomous project plan dynamically"
    ),
    Tool(
        name="ValidateWorkload",
        func=validate_workload,
        description="Validate and summarize workload distribution"
    ), 
    Tool(
    name="BuildSchedule",
    func=build_schedule,
    description="Create start and end dates for each task"
),
Tool(
    name="ExportToExcel",
    func=export_to_excel,
    description="Export project plan into Excel format"
)
]

# agent = initialize_agent(
#     tools,
#     llm,
#     agent=AgentType.ZERO_SHOT_REACT_DESCRIPTION,
#     verbose=True
# )
prompt = ChatPromptTemplate.from_template("""
You are an autonomous project planning agent.

You have access to the following tools:

{tools}

Use this format:

Question: {input}
Thought: think step by step
Action: one of [{tool_names}]
Action Input: input for tool
Observation: result
... (repeat as needed)
Thought: I now have the final answer
Final Answer: return final result

Begin.

Question: {input}
{agent_scratchpad}
""")

agent = create_react_agent(llm, tools, prompt)

agent_executor = AgentExecutor(
    agent=agent,
    tools=tools,
    verbose=True
)
# agent = create_tool_calling_agent(llm, tools, prompt)

# agent_executor = AgentExecutor(
#     agent=agent,
#     tools=tools,
#     verbose=True
# )
# ========== STREAMLIT UI ==========

st.set_page_config(page_title="Autonomous Planning Agent", layout="wide")
st.title("🧠 Fully Dynamic LangChain Project Planning Agent")

uploaded_file = st.file_uploader("Upload Project JSON", type=["json"])

if uploaded_file:
    project_data = json.load(uploaded_file)

    st.subheader("📄 Uploaded Input")
    st.json(project_data)

    if st.button("Run Autonomous Agent"):
        with st.spinner("Agent reasoning autonomously..."):

            input_text = json.dumps(project_data)
            result = agent_executor.invoke({"input": input_text})
            plan = result["output"]
            
            schedule = build_schedule(plan)
            export_to_excel(schedule)
#             result = agent_executor.invoke({  
#                 "input": f"""
# You must execute the following steps strictly:

# 1. Call DynamicPlanner
# 2. Call BuildSchedule
# 3. Call ValidateWorkload
# 4. Call ExportToExcel
# 5. Return confirmation message

# Project JSON:
# {input_text}
# """})

        st.subheader("📊 Final Plan Output")
        st.code(result["output"], language="json")
    if os.path.exists("project_plan.xlsx"):
        with open("project_plan.xlsx", "rb") as f:
            st.download_button(
            "Download Excel Plan",
            f,
            file_name="project_plan.xlsx"
        )
    else:
        st.warning("Excel file not generated. Check agent logs.")   