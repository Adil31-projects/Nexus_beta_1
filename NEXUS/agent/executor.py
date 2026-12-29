class Executor:
    def __init__(self, tools, permissions): self.tools, self.permissions = tools, permissions
    def execute(self, tool_name, action, *args, **kwargs):
        self.permissions.require(action)
        tool = self.tools.get(tool_name)
        if tool is None: raise KeyError(f"Unknown tool: {tool_name}")
        return tool(*args, **kwargs)
