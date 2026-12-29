"""Skill execution boundary."""
class SkillManager:
    def __init__(self, registry): self.registry = registry
    def run(self, name, context):
        skill = self.registry.get(name)
        if skill is None: raise KeyError(f"Unknown skill: {name}")
        return skill.run(context)
