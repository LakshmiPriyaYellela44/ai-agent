import logging
from logging.handlers import RotatingFileHandler
import time
from functools import wraps

def setup_logging(name):
    logger = logging.getLogger(name)
    logger.setLevel(logging.DEBUG)
    ch = logging.StreamHandler()
    ch.setLevel(logging.DEBUG)
    fh = RotatingFileHandler(f'{name}.log', maxBytes=10240, backupCount=5)
    fh.setLevel(logging.ERROR)
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    ch.setFormatter(formatter)
    fh.setFormatter(formatter)
    logger.addHandler(ch)
    logger.addHandler(fh)
    return logger

def retry(attempts=3, delay=2):
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            nonlocal attempts
            while attempts > 0:
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    logging.getLogger().warning(f'Retrying {func.__name__}, attempts left: {attempts-1}')
                    time.sleep(delay)
                    attempts -= 1
            raise
        return wrapper
    return decorator

def timing(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        start_time = time.time()
        result = func(*args, **kwargs)
        end_time = time.time()
        logging.getLogger().info(f'{func.__name__} executed in {end_time - start_time} seconds')
        return result
    return wrapper