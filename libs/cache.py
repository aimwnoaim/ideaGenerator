"""Redis cache utilities; version fields prevent stale profile/rubric/model results."""

from redis import Redis


class VersionedCache:
    def __init__(self, client: Redis, ttl_seconds: int = 900) -> None:
        self.client = client
        self.ttl_seconds = ttl_seconds

    @staticmethod
    def key(
        kind: str, cache_key: str, profile_version: int, rubric_version: str, engine_version: str
    ) -> str:
        return (
            f"{kind}:{cache_key}:profile={profile_version}:rubric={rubric_version}"
            f":engine={engine_version}"
        )

    def get(self, key: str) -> str | None:
        value = self.client.get(key)
        self.client.incr("metrics:cache:hits" if value is not None else "metrics:cache:misses")
        return value

    def set(self, key: str, value: str) -> None:
        self.client.setex(key, self.ttl_seconds, value)
