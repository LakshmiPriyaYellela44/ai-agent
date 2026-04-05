import time
import functools

def retry(attempts=3, delay=2):
    def decorator_retry(func):
        @functools.wraps(func)
        def wrapper_retry(*args, **kwargs):
            nonlocal attempts
            while attempts > 0:
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    print(f"Retrying in {delay} seconds due to error: {e}")
                    time.sleep(delay)
                    attempts -= 1
            raise Exception("Maximum retry attempts exceeded")
        return wrapper_retry
    return decorator_retry

def timing(func):
    @functools.wraps(func)
    def wrapper_timing(*args, **kwargs):
        start_time = time.time()
        result = func(*args, **kwargs)
        end_time = time.time()
        print(f"{func.__name__} executed in {end_time - start_time} seconds")
        return result
    return wrapper_timing