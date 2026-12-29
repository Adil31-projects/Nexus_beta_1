"""API key selection boundary; secret values are never included in repr/logs."""
class KeyManager:
    def __init__(self, credential_store): self.store = credential_store
    def get_key(self, provider): return self.store.get(f"provider:{provider}")
    def set_key(self, provider, value): return self.store.set(f"provider:{provider}", value)
