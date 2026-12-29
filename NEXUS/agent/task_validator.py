class TaskValidator:
    def validate(self, prompt):
        value=(prompt or "").strip()
        if not value: raise ValueError("Task description cannot be empty")
        return value
