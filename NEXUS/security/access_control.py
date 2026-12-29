class AccessControl:
    def __init__(self, grants=None): self._grants = set(grants or ())
    def allowed(self, capability): return capability in self._grants
    def grant(self, capability): self._grants.add(capability)
    def revoke(self, capability): self._grants.discard(capability)
