"""Mouse adapter interface with permission checks delegated to the agent layer."""
class MouseController:
    def click(self, x, y): raise NotImplementedError
    def move(self, x, y): raise NotImplementedError
