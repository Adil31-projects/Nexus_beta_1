"""Window enumeration and activation adapter interface."""
class WindowController:
    def list_windows(self): raise NotImplementedError
    def activate(self, window_id): raise NotImplementedError
