# core/worker.py

from utils.gemini_client import call_gemini
from utils.json_parser import parse_json
from utils.logger import log

class WorkerAgent:

    def execute(self, role, task_description, project_state):
        prompt = self._build_prompt(role, task_description, project_state)

        log(f"Spawning Worker: {role}")
        log(f"Task: {task_description}")

        response = call_gemini(prompt)
        log(f"Worker Raw Response:\n{response}")

        result = parse_json(response)
        log(f"Worker Parsed Result:\n{result}")

        return result

    def _build_prompt(self, role, task, state):
        with open("prompts/worker_prompt.txt", "r", encoding="utf-8") as f:
            template = f.read()

        return (
            template
            .replace("{ROLE}", role)
            .replace("{TASK_DESCRIPTION}", task)
            .replace("{PROJECT_STATE}", str(state.to_dict()))
        )