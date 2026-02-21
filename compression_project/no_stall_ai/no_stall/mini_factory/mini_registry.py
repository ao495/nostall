from typing import Dict


class MiniRegistry:
    def __init__(self):
        self._registry: Dict[str, object] = {}

    def register(self, mini):
        mini_id = mini.metadata.get("mini_id")
        if mini_id:
            self._registry[mini_id] = mini

    def list(self):
        return list(self._registry.values())

    def get(self, mini_id: str):
        return self._registry.get(mini_id)
