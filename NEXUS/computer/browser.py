"""Browser automation adapter interface."""
class BrowserController:
    def open(self, url): raise NotImplementedError
    def close(self): raise NotImplementedError
