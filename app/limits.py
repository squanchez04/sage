from collections import Counter
from datetime import datetime, timezone

VISITOR_LIMIT = 25
DAILY_LIMIT = 500

class UsageLimiter:
    def __init__(self) -> None:
        self.day = None
        self.total = 0
        self.by_visitor: Counter[str] = Counter()

    def use(self, visitor: str) -> str | None:
        """Count one question. Returns a message if a limit is reached."""
        today = datetime.now(timezone.utc).date()
        if self.day != today:              # a new day, so start again
            self.day = today
            self.total = 0
            self.by_visitor.clear()
        if self.total >= DAILY_LIMIT:
            return "The demo has reached its daily limit. Please try again tomorrow."
        if self.by_visitor[visitor] >= VISITOR_LIMIT:
            return "You've used your questions for today. Please try again tomorrow."
        self.total += 1                            # count it in the total
        self.by_visitor[visitor] += 1              # count it for this visitor
        return None