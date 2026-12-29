"""SQLite connection factory; callers own transaction boundaries."""
import sqlite3
class Database:
    def __init__(self, path): self.path = str(path)
    def connect(self):
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        return connection
