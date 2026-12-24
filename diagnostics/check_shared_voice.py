import time
from test_interface_loop import s
from concurrent.futures import ThreadPoolExecutor
s.pool=ThreadPoolExecutor(max_workers=1)
try:
    for _ in range(2):
        start=time.monotonic()
        index=s.semantic_choice('{"goal":"alerts","options":["Preferences","Notifications","Search"]}')
        assert index=="2",index
        print("Shared model selected Notifications in",round(time.monotonic()-start,2),"seconds")
finally:
    if s.worker:
        s.worker.terminate()
    s.pool.shutdown()
