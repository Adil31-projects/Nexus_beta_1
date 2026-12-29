"""File storage boundary; paths must be validated by the caller."""
from pathlib import Path
class FileStore:
    def read_text(self, path, encoding="utf-8"):
        return Path(path).read_text(encoding=encoding)
    def write_text(self, path, content, encoding="utf-8"):
        target = Path(path); target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding=encoding)
        return target
