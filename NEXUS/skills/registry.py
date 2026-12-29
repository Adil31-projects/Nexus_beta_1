"""Skill registry independent of the legacy skill implementation."""
class SkillRegistry:
    def __init__(self): self._skills = {}
    def register(self, skill):
        name = getattr(skill, "name", None)
        if not name: raise ValueError("A skill must have a non-empty name")
        self._skills[name] = skill
    def get(self, name): return self._skills.get(name)
    def names(self): return tuple(sorted(self._skills))
