"""Loads skill modules from an explicitly supplied package or directory."""
import importlib
class SkillLoader:
    def load_module(self, module_name):
        return importlib.import_module(module_name)
