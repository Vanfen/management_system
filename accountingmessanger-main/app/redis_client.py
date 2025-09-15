import redis.asyncio as redis
from app.config import settings

class RedisClient:
    def __init__(self, url: str):
        self.url = url
        self.pool = None
        self.connection = None

    async def connect(self):
        """Create Redis connection pool."""
        self.pool = redis.ConnectionPool.from_url(self.url, decode_responses=True)
        self.connection = redis.Redis(connection_pool=self.pool)

    async def disconnect(self):
        """Close Redis connection."""
        if self.pool:
            await self.pool.disconnect()

    async def get_connection(self):
        """Get a Redis connection from the pool."""
        if not self.connection:
            await self.connect()
        return self.connection

redis_client = RedisClient(settings.REDIS_URL)

async def get_redis():
    """Dependency to get a Redis connection."""
    return await redis_client.get_connection()
