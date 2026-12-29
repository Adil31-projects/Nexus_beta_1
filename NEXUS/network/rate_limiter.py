from threading import Lock
from time import monotonic
class RateLimiter:
    def __init__(self, rate, capacity=None):
        self.rate=max(0.001,float(rate)); self.capacity=max(1.0,float(capacity or rate))
        self.tokens=self.capacity; self.updated=monotonic(); self.lock=Lock()
    def acquire(self, amount=1.0):
        with self.lock:
            now=monotonic(); self.tokens=min(self.capacity,self.tokens+(now-self.updated)*self.rate); self.updated=now
            if self.tokens < amount: return False
            self.tokens-=amount; return True
