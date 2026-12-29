import time
def retry(operation, *, attempts=3, delay=0.25, retry_on=(Exception,)):
    last = None
    for index in range(max(1, attempts)):
        try: return operation()
        except retry_on as exc:
            last = exc
            if index + 1 < max(1, attempts): time.sleep(delay * (index + 1))
    raise last
