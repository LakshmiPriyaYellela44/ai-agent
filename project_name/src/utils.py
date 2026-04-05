import time
import functools
import logging

def retry(attempts=3, delay=2):
    def decorator_retry(func):
        @functools.wraps(func)
        def wrapper_retry(*args, **kwargs):
            nonlocal attempts
            while attempts > 0:
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    logging.warning(f"Retrying {func.__name__}, attempts left: {attempts-1}, error: {e}")
                    time.sleep(delay)
                    attempts -= 1
            return func(*args, **kwargs)
        return wrapper_retry
    return decorator_retry

def timing(func):
    @functools.wraps(func)
    def wrapper_timing(*args, **kwargs):
        start_time = time.time()
        result = func(*args, **kwargs)
        end_time = time.time()
        logging.debug(f"{func.__name__} executed in {end_time - start_time} seconds")
        return result
    return wrapper_timing

def setup_logging(name):
    logger = logging.getLogger(name)
    logger.setLevel(logging.DEBUG)
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    return logger