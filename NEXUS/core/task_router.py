"""Task routing contracts; provider and task policy are injected."""
from dataclasses import dataclass
from typing import Any

@dataclass(frozen=True)
class TaskRoute:
    category: str
    quality: str
    provider: str | None = None
    model: str | None = None

class TaskRouter:
    def classify(self, prompt: str) -> TaskRoute:
        text = (prompt or "").strip()
        if not text:
            return TaskRoute("empty", "fast")
        long_task = len(text) > 500 or any(x in text.lower() for x in
            ("презентац", "исследован", "разработ", "проанализ", "presentation", "research"))
        return TaskRoute("complex" if long_task else "simple",
                         "quality" if long_task else "fast")
