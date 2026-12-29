"""Key rotation coordinator."""
class KeyRotation:
    def __init__(self, key_manager): self.key_manager = key_manager
    def rotate(self, provider, new_key):
        if not new_key: raise ValueError("New API key cannot be empty")
        self.key_manager.set_key(provider, new_key)
