"""Risk limits and conduct rules. Every order passes through here.

The execution agent can only trade its mandate, never show more than it has
left to trade, and never pull an order early. Together these rule out spoofing.
"""


class Gate:
    def __init__(self):
        self.mandates = {}   # owner -> (side, total lots)
        self.limits = {}     # owner -> largest absolute inventory
        self.min_rest = {}   # owner -> ticks an order must stay

    def watches(self, owner):
        return owner in self.mandates or owner in self.limits

    def allowed(self, owner, side, qty, inventory, resting):
        """Trim qty to the largest legal size. `resting` is own open lots on
        this side."""
        if owner in self.mandates:
            wanted, total = self.mandates[owner]
            if side != wanted:
                return 0
            qty = min(qty, total - abs(inventory) - resting)
        if owner in self.limits:
            qty = min(qty, self.limits[owner] - side * inventory - resting)
        return max(0, qty)

    def may_cancel(self, order, tick):
        return tick - order.tick >= self.min_rest.get(order.owner, 0)
