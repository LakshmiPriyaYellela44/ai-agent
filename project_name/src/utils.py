import time
import functools

def retry(attempts=3, delay=2):
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            nonlocal attempts
            while attempts > 0:
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    print(f"Retrying {func.__name__}, attempts left: {attempts-1}")
                    time.sleep(delay)
                    attempts -= 1
            raise Exception(f"Failed after {attempts} attempts")
        return wrapper
    return decorator

def timing(func):
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        start_time = time.time()
        result = func(*args, **kwargs)
        end_time = time.time()
        print(f"{func.__name__} executed in {end_time - start_time} seconds")
        return result
    return wrapper