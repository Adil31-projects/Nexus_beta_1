"""Conversation state service; persistence is provided by a repository."""
class ConversationManager:
    def __init__(self, repository):
        self.repository = repository
    def load(self, conversation_id):
        return self.repository.get_conversation(conversation_id)
    def save(self, conversation):
        return self.repository.save_conversation(conversation)
