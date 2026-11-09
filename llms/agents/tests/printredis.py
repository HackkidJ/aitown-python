import redis
r = redis.Redis(host='localhost', port=6379)
print(r.info('server')['redis_version'])