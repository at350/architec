from __future__ import annotations

import uuid
from datetime import UTC, datetime
from threading import Lock

from .db import Database


class AIBudgetReached(Exception):
    def __init__(self) -> None:
        super().__init__(
            "This site reached its AI limit for this month, so it cannot read these bills now. Try again next month."
        )


class AIBudget:
    """Records the cost of each AI call and stops new calls at the monthly limit (calendar month, UTC)."""

    def __init__(
        self,
        conn: Database,
        *,
        monthly_limit_usd: float,
        input_usd_per_million: float,
        output_usd_per_million: float,
    ) -> None:
        self.conn = conn
        self.monthly_limit_usd = monthly_limit_usd
        self.input_usd_per_million = input_usd_per_million
        self.output_usd_per_million = output_usd_per_million
        self._lock = Lock()

    def cost(self, input_tokens: int, output_tokens: int) -> float:
        return (input_tokens * self.input_usd_per_million + output_tokens * self.output_usd_per_million) / 1_000_000

    def spent_this_month(self) -> float:
        month_start = datetime.now(UTC).replace(day=1, hour=0, minute=0, second=0, microsecond=0).isoformat()
        row = self.conn.execute(
            "SELECT COALESCE(SUM(cost_usd), 0) AS total FROM api_usage WHERE created_at >= ?", (month_start,)
        ).fetchone()
        return float(row["total"])

    def reserve(self, *, model: str, input_tokens: int, max_output_tokens: int) -> str:
        """Record the largest expected cost before the call. It stays if the true cost never becomes known."""
        cost = self.cost(input_tokens, max_output_tokens)
        with self._lock:
            if self.spent_this_month() + cost > self.monthly_limit_usd:
                raise AIBudgetReached
            usage_id = str(uuid.uuid4())
            self.conn.execute(
                "INSERT INTO api_usage (usage_id, model, input_tokens, output_tokens, cost_usd, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (usage_id, model, input_tokens, max_output_tokens, cost, datetime.now(UTC).isoformat()),
            )
            self.conn.commit()
            return usage_id

    def settle(self, usage_id: str, *, input_tokens: int, output_tokens: int) -> None:
        """Replace the reserved cost with the true cost."""
        with self._lock:
            self.conn.execute(
                "UPDATE api_usage SET input_tokens = ?, output_tokens = ?, cost_usd = ? WHERE usage_id = ?",
                (input_tokens, output_tokens, self.cost(input_tokens, output_tokens), usage_id),
            )
            self.conn.commit()
