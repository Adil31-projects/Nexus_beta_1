"""Memory abstraction; storage backend is injected."""
class MemoryManager:
    def __init__(self, repository):
        self.repository = repository
    def add(self, item):
        return self.repository.add_memory(item)
    def search(self, query, limit=10):
        return self.repository.search_memories(query, limit=limit)
