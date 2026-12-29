class ToolRegistry:
    def __init__(self): self._tools={}
    def register(self,name,tool):
        if name in self._tools: raise ValueError(f"Tool already registered: {name}")
        self._tools[name]=tool
    def get(self,name): return self._tools.get(name)
    def names(self): return tuple(sorted(self._tools))
