import os
import json
import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from datetime import datetime, timedelta

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.agents import create_react_agent, AgentExecutor
from langchain.tools import tool
from langchain.prompts import PromptTemplate

load_dotenv()

# ===============================
# LLM
# ===============================

llm = ChatGoogleGenerativeAI(
    model="gemini-2.0-flash",
    temperature=0
)

# ===============================
# TOOLS
# ===============================

@tool
def DynamicPlanner(project_json: str) -> str:
    """Creates full solution phase, WBS, tasks, estimates, assignments and risks."""
    data = st.session_state["project_data"]
    data = json.loads(project_json)

    team = data["team"]
    members = [m["name"] for m in team]

    # Ask LLM to create dynamic plan
    planning_prompt = f"""
You are an autonomous project planning engine.

Create:
1. Solution Phase
2. Work Breakdown Structure
3. Detailed task list
4. Skill-based assignments
5. Estimated hours
6. Risk analysis
7. Safety policies

Return STRICT JSON with structure:
{{
  "solution": "...",
  "tasks": [
      {{
        "task_id": int,
        "task_name": "...",
        "assigned_to": "...",
        "estimated_hours": int
      }}
  ],
  "risks": ["..."],
  "safety_policies": ["..."]
}}

Team:
{json.dumps(team, indent=2)}

Project:
{json.dumps(data["project"], indent=2)}
"""

    response = llm.invoke(planning_prompt).content

    return json.dumps({
        "status": "success",
        "data": json.loads(response)
    })


@tool
def ValidateWorkload(input_json: str) -> str:
    """Validates workload distribution."""

    data = json.loads(input_json)
    plan = data["project_plan"]
    team = data["team"]

    workload = {member["name"]: 0 for member in team}

    for task in plan["tasks"]:
        assigned = task["assigned_to"]
        hours = task["estimated_hours"]

        if assigned == "All":
            split = hours / len(team)
            for member in team:
                workload[member["name"]] += split
        else:
            workload[assigned] += hours

    return json.dumps({
        "status": "success",
        "data": {
            "project_plan": plan,
            "workload_summary": workload
        }
    })


@tool
def BuildSchedule(input_json: str) -> str:
    """Builds weekly schedule."""

    data = json.loads(input_json)
    plan = data["project_plan"]
    weeks = data.get("weeks", 4)

    start_date = datetime.today()
    total_days = weeks * 7

    daily_capacity = total_days / len(plan["tasks"])

    for i, task in enumerate(plan["tasks"]):
        task["start_date"] = (start_date + timedelta(days=i*daily_capacity)).strftime("%Y-%m-%d")
        task["end_date"] = (start_date + timedelta(days=(i+1)*daily_capacity)).strftime("%Y-%m-%d")

    return json.dumps({
        "status": "success",
        "data": plan
    })


@tool
def ExportToExcel(input_json: str) -> str:
    """Exports plan to Excel file."""

    data = json.loads(input_json)
    plan = data["project_plan"]

    df = pd.DataFrame(plan["tasks"])
    file_path = "project_plan.xlsx"
    df.to_excel(file_path, index=False)

    return json.dumps({
        "status": "success",
        "data": {
            "file_path": file_path
        }
    })


# ===============================
# AGENT PROMPT
# ===============================

# prompt = PromptTemplate.from_template("""
# You are an Autonomous Project Manager Agent.

# You MUST follow this sequence EXACTLY:

# 1. Call DynamicPlanner
# 2. Call ValidateWorkload
# 3. Call BuildSchedule
# 4. Call ExportToExcel
# 5. If ExportToExcel returns status=success, STOP and return Final Answer.

# NEVER repeat a tool call if status=success.

# Project Input:
# {input}

# {agent_scratchpad}
# """)
prompt = PromptTemplate.from_template("""
You are an Autonomous Project Manager Agent.

You have access to the following tools:

{tools}

Tool Names:
{tool_names}

You MUST follow this exact sequence:

1. Call DynamicPlanner
2. Call ValidateWorkload
3. Call BuildSchedule
4. Call ExportToExcel
5. If ExportToExcel returns status=success, STOP and return Final Answer.

Never repeat a tool call if it already returned status=success.

Use the following format:

Thought: you should think about what to do
Action: one of [{tool_names}]
Action Input: the JSON input
Observation: result of the action
... (repeat as needed)
Thought: I now have the final result
Final Answer: summary of execution

Project Input:
{input}

{agent_scratchpad}
""")
# ===============================
# CREATE AGENT
# ===============================

tools = [DynamicPlanner, ValidateWorkload, BuildSchedule, ExportToExcel]

agent = create_react_agent(
    llm=llm,
    tools=tools,
    prompt=prompt
)

agent_executor = AgentExecutor(
    agent=agent,
    tools=tools,
    verbose=True,
    max_iterations=8
)

# ===============================
# STREAMLIT UI
# ===============================

st.title("🧠 Autonomous AI Project Planner")

uploaded_file = st.file_uploader("Upload Project JSON File", type=["json"])

if uploaded_file:
    input_data = json.load(uploaded_file)
    st.session_state["project_data"] = input_data
    if st.button("Generate Plan"):
        with st.spinner("Agent Thinking..."):
            result = agent_executor.invoke({
                "input": json.dumps(input_data)
            })

        st.subheader("Agent Final Output")
        st.write(result["output"])

        if os.path.exists("project_plan.xlsx"):
            with open("project_plan.xlsx", "rb") as f:
                st.download_button(
                    "Download Excel Plan",
                    f,
                    file_name="project_plan.xlsx"
                )