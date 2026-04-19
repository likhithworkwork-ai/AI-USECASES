# core/manager.py

from utils.gemini_client import call_gemini
from utils.json_parser import parse_json
from utils.logger import log

class Manager:

    def decide(self, project_state):
        prompt = self._build_prompt(project_state)
        log("Manager Prompt Sent")

        response = call_gemini(prompt)
        log(f"Manager Raw Response:\n{response}")

        decision = parse_json(response)
        log(f"Manager Decision Parsed:\n{decision}")

        return decision

    def _build_prompt(self, state):
        with open("prompts/manager_prompt.txt", "r", encoding="utf-8") as f:
            template = f.read()

        return template.replace("{PROJECT_STATE_JSON}", str(state.to_dict()))