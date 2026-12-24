"""Provider request quotas backed by Redis with a process-local fallback."""

from datetime import datetime, timezone
import logging

logger = logging.getLogger(__name__)

_PERIOD_FORMATS = {
    "minute": "%Y%m%d%H%M",
    "day": "%Y%m%d",
    "month": "%Y%m",
}


class ProviderQuotaLimiter:
    """Reserve request slots across configured time windows."""

    def __init__(self, provider: str, redis, windows: tuple[tuple[str, int, int], ...]):
        self.provider = provider
        self.redis = redis
        self.windows = windows
        self._local_counts: dict[str, tuple[str, int]] = {}

    @staticmethod
    def _period(window: str, now: datetime) -> str:
        return now.strftime(_PERIOD_FORMATS[window])

    def _reserve_local(self, now: datetime) -> bool:
        periods = {window: self._period(window, now) for window, _, _ in self.windows}
        for window, limit, _ in self.windows:
            current_period, count = self._local_counts.get(window, (periods[window], 0))
            if current_period == periods[window] and count >= limit:
                return False
        for window, _, _ in self.windows:
            current_period, count = self._local_counts.get(window, (periods[window], 0))
            self._local_counts[window] = (
                periods[window],
                count + 1 if current_period == periods[window] else 1,
            )
        return True

    async def reserve(self) -> bool:
        now = datetime.now(timezone.utc)
        if not self._reserve_local(now):
            return False
        if self.redis is None:
            return True

        for window, limit, ttl in self.windows:
            try:
                reserved = await self.redis.reserve_provider_quota(
                    self.provider,
                    f"{window}:{self._period(window, now)}",
                    limit,
                    ttl,
                )
            except Exception:
                logger.warning(
                    "Shared quota reservation failed for provider %s; using process-local quota",
                    self.provider,
                    exc_info=True,
                )
                return True
            if not reserved:
                return False
        return True
