"""
进程内令牌桶速率限制器。
所有 Finnhub 调用应在调用前 acquire()，避免撞 429。
"""
import threading
import time
from collections import deque


class RateLimiter:
    def __init__(self, max_calls: int, period_seconds: float):
        self.max_calls = max(1, int(max_calls))
        self.period = float(period_seconds)
        self._calls: deque[float] = deque()
        self._lock = threading.Lock()

    def acquire(self) -> None:
        while True:
            with self._lock:
                now = time.monotonic()
                while self._calls and now - self._calls[0] >= self.period:
                    self._calls.popleft()
                if len(self._calls) < self.max_calls:
                    self._calls.append(now)
                    return
                wait_for = self.period - (now - self._calls[0])
            if wait_for > 0:
                time.sleep(wait_for)
