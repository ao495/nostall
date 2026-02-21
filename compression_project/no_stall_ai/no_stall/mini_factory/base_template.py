class MiniInstance:
    """Represents a configured Mini ready to be dispatched."""

    def __init__(self):
        self.metadata: dict = {}
        self.thresholds: dict = {}
        self.run = lambda *args, **kwargs: {}


class MiniTemplate:
    """Base class for Mini templates."""

    def __init__(self, meta: dict):
        self.meta = meta

    def instantiate(self, tuning_params):
        raise NotImplementedError
