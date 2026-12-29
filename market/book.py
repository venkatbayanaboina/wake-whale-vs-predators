"""Limit order book with price-time priority. Integers only."""
from bisect import bisect_left, insort
from collections import deque

BUY, SELL = 1, -1


class Order:
    __slots__ = ("id", "owner", "side", "price", "qty", "left", "tick")

    def __init__(self, id, owner, side, price, qty, tick):
        self.id, self.owner, self.side = id, owner, side
        self.price, self.qty, self.left, self.tick = price, qty, qty, tick


class Book:
    def __init__(self):
        self._queues = {BUY: {}, SELL: {}}   # price -> deque[Order]
        self._prices = {BUY: [], SELL: []}   # ascending
        self.orders = {}                     # resting orders by id
        self._next = 0

    def best(self, side):
        p = self._prices[side]
        return None if not p else (p[-1] if side == BUY else p[0])

    def depth(self, side, levels=5):
        p = self._prices[side]
        top = p[-levels:][::-1] if side == BUY else p[:levels]
        return [(x, sum(o.left for o in self._queues[side][x])) for x in top]

    def submit(self, owner, side, price, qty, tick, rest=True):
        """Match, then rest or drop the remainder.

        Returns (order, fills, self_cancelled); a fill is (resting order, price, qty).
        """
        if qty <= 0:
            raise ValueError("quantity must be positive")
        self._next += 1
        order = Order(self._next, owner, side, price, qty, tick)
        fills, dropped = [], []
        while order.left:
            best = self.best(-side)
            if best is None or (best - price) * side > 0:
                break
            head = self._queues[-side][best][0]
            if head.owner == owner:          # never trade with yourself
                dropped.append(self.cancel(head.id))
                continue
            n = min(order.left, head.left)
            order.left -= n
            head.left -= n
            fills.append((head, best, n))
            if not head.left:
                self._remove(head)
        if order.left and rest:
            queue = self._queues[side].get(price)
            if queue is None:
                queue = self._queues[side][price] = deque()
                insort(self._prices[side], price)
            queue.append(order)
            self.orders[order.id] = order
        return order, fills, dropped

    def cancel(self, order_id):
        order = self.orders.get(order_id)
        if order:
            self._remove(order)
        return order

    def _remove(self, order):
        queue = self._queues[order.side][order.price]
        queue.remove(order)
        del self.orders[order.id]
        if not queue:
            del self._queues[order.side][order.price]
            prices = self._prices[order.side]
            prices.pop(bisect_left(prices, order.price))
