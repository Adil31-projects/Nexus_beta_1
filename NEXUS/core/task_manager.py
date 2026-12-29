"""Task state tracking independent from the UI."""
from dataclasses import dataclass, field
from enum import Enum
from time import time
from uuid import uuid4

class TaskState(str, Enum):
    PENDING="pending"; RUNNING="running"; SUCCEEDED="succeeded"; FAILED="failed"; CANCELLED="cancelled"

@dataclass
class Task:
    prompt: str
    id: str = field(default_factory=lambda: uuid4().hex)
    state: TaskState = TaskState.PENDING
    created_at: float = field(default_factory=time)
    result: object = None
    error: str | None = None

class TaskManager:
    def __init__(self):
        self._tasks: dict[str, Task] = {}
    def create(self, prompt: str) -> Task:
        task = Task(prompt=prompt); self._tasks[task.id] = task; return task
    def get(self, task_id: str) -> Task | None:
        return self._tasks.get(task_id)
