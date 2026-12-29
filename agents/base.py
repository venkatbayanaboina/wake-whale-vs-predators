class Agent:
    """Reads public data and its own account; sends orders through the session."""

    every = 1
    offset = 0

    def __init__(self, name):
        self.name = name

    def start(self, market):
        self.rng = market.stream(self.name)
        self.order_rng = market.stream(self.name + "/order")

    def act(self, market):
        raise NotImplementedError

    def close(self, market):
        pass
