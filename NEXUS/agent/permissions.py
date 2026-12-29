class PermissionDenied(PermissionError): pass
class PermissionManager:
    def __init__(self, allowed=None): self.allowed=set(allowed or ())
    def require(self, action):
        if action not in self.allowed: raise PermissionDenied(f"Permission required: {action}")
