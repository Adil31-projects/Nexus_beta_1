"""Bounded context assembly for conversations."""
class ContextManager:
    def __init__(self, max_messages: int = 40):
        self.max_messages = max(1, int(max_messages))
    def trim(self, messages):
        return list(messages)[-self.max_messages:]
