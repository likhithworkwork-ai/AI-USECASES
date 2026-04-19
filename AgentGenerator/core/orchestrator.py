# core/orchestrator.py

from core.manager import Manager
from core.worker import WorkerAgent
from core.state import ProjectState
from config import MAX_ITERATIONS, MAX_PIVOTS
from utils.logger import log

def run_project(user_input):

    state = ProjectState(user_input)
    manager = Manager()
    worker = WorkerAgent()

    for _ in range(MAX_ITERATIONS):

        state.iteration += 1
        log(f"\n=== Iteration {state.iteration} ===")

        decision = manager.decide(state)

        action = decision.get("action")

        if action == "spawn_agent":

            result = worker.execute(
                decision["role"],
                decision["task_description"],
                state
            )

            state.completed_deliverables.append(result)

        elif action == "pivot_strategy":

            if state.pivot_count >= MAX_PIVOTS:
                log("Max pivot limit reached. Stopping project.")
                break

            state.current_strategy = decision["new_strategy"]
            state.pivot_count += 1

            log(f"Strategy Pivoted To: {state.current_strategy}")

        elif action == "complete_project":

            state.status = "completed"
            log("Project Completed Successfully.")
            return decision["final_summary"]

        else:
            log("Unknown action received. Stopping.")
            break

    return "Project stopped due to iteration/pivot limits."