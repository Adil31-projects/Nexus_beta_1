"""Typed dependency container shared by application services."""
from dataclasses import dataclass
from typing import Any, Optional

@dataclass
class Dependencies:
    config: Any
    ai_manager: Optional[Any] = None
    task_manager: Optional[Any] = None
    event_bus: Optional[Any] = None
    storage: Optional[Any] = None
    voice_manager: Optional[Any] = None
