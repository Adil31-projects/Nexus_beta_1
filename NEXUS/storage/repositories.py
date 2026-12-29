"""Repository contracts for persisted conversations and settings."""
class ConversationRepository:
    def __init__(self, database): self.database = database
    def get_conversation(self, conversation_id):
        raise NotImplementedError("Bind this repository to the current schema during migration")
    def save_conversation(self, conversation):
        raise NotImplementedError("Bind this repository to the current schema during migration")
