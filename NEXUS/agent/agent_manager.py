"""Coordinates validation, planning and execution."""
class AgentManager:
    def __init__(self, validator, planner, executor):
        self.validator, self.planner, self.executor = validator, planner, executor
    def plan(self, prompt):
        return self.planner.make_plan(self.validator.validate(prompt))
