import time
from groq import APIConnectionError, RateLimitError, InternalServerError
from app.config import settings

MAX_RETRIES = settings.RETRY_COUNT

def retry_request(request_function, *args, **kwargs):
    for attempt in range(MAX_RETRIES + 1):
        try:
            return request_function(*args, **kwargs)

        except (APIConnectionError, RateLimitError, InternalServerError):
            if attempt == MAX_RETRIES:
                raise

            delay = 2 ** attempt
            time.sleep(delay)