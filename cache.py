"""Redis connection. Nothing is cached yet, for now the app only checks it can reach it."""
import os

import redis


def ping():
    try:
        with redis.from_url(os.environ["REDIS_URL"], socket_connect_timeout=2, socket_timeout=2) as client:
            return client.ping()
    except (KeyError, redis.RedisError):  # KeyError: REDIS_URL isn't set
        return False
