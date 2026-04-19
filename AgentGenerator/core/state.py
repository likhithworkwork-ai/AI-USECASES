# core/state.py

class ProjectState:
    def __init__(self, user_request):
        self.original_request = user_request
        self.current_strategy = "Not defined yet"
        self.assumptions = []
        self.completed_deliverables = []
        self.deprecated_deliverables = []
        self.risks = []
        self.iteration = 0
        self.pivot_count = 0
        self.status = "in_progress"

    def to_dict(self):
        return {
            "original_request": self.original_request,
            "current_strategy": self.current_strategy,
            "assumptions": self.assumptions,
            "completed_deliverables": self.completed_deliverables,
            "deprecated_deliverables": self.deprecated_deliverables,
            "risks": self.risks,
            "iteration": self.iteration,
            "pivot_count": self.pivot_count,
            "status": self.status
        }