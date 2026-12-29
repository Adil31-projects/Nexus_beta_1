"""Keyboard adapter interface."""
class KeyboardController:
    def press(self, key): raise NotImplementedError
    def type_text(self, text): raise NotImplementedError
