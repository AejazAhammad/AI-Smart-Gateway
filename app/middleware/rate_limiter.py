import time

from app.config import settings

requests = {}


def is_rate_limited(client_ip):
    current_time = time.time()

    if client_ip not in requests:
        requests[client_ip] = []

    requests[client_ip] = [
        timestamp
        for timestamp in requests[client_ip]
        if current_time - timestamp < settings.RATE_LIMIT_WINDOW
    ]

    if len(requests[client_ip]) >= settings.RATE_LIMIT:
        return True

    requests[client_ip].append(current_time)

    return False