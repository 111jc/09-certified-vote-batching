"""Windows PDH process/engine counters. Unobservable intervals remain missing."""
import ctypes as ct
import re
import threading
import time
from collections import defaultdict

class ValueUnion(ct.Union):
    _fields_ = [("number", ct.c_double), ("integer", ct.c_int64)]

class CounterValue(ct.Structure):
    _fields_ = [("status", ct.c_uint32), ("value", ValueUnion)]

class Item(ct.Structure):
    _fields_ = [("name", ct.c_wchar_p), ("counter", CounterValue)]

class Monitor:
    def __init__(self, pids):
        self.pids = set(pids)
        self.samples, self.errors = [], []
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self._loop, daemon=True)

    def _loop(self):
        query, counter = ct.c_void_p(), ct.c_void_p()
        try:
            pdh = ct.WinDLL("pdh")
            if pdh.PdhOpenQueryW(None, 0, ct.byref(query)):
                raise OSError("PdhOpenQueryW")
            if pdh.PdhAddEnglishCounterW(query, r"\GPU Engine(*)\Utilization Percentage", 0, ct.byref(counter)):
                raise OSError("GPU Engine counter unavailable")
            pdh.PdhCollectQueryData(query)
            start = time.perf_counter()
            while not self.stop.wait(.20):
                if pdh.PdhCollectQueryData(query):
                    raise OSError("PdhCollectQueryData")
                end = time.perf_counter()
                size, count = ct.c_uint32(), ct.c_uint32()
                fmt = 0x200 | 0x8000  # DOUBLE | NOCAP100
                pdh.PdhGetFormattedCounterArrayW(counter, fmt, ct.byref(size), ct.byref(count), None)
                engines = defaultdict(float)
                if size.value:
                    buf = ct.create_string_buffer(size.value)
                    rc = pdh.PdhGetFormattedCounterArrayW(counter, fmt, ct.byref(size), ct.byref(count), buf)
                    if rc == 0:
                        items = ct.cast(buf, ct.POINTER(Item))
                        for i in range(count.value):
                            x = items[i]
                            match = re.match(r"pid_(\d+)_(luid_.+)", x.name or "", re.I)
                            if match and int(match[1]) in self.pids and x.counter.status in (0, 1):
                                engines[match[2]] += x.counter.value.number
                self.samples.append((start, end, dict(engines)))
                start = end
        except Exception as exc:
            self.errors.append(repr(exc))
        finally:
            if query.value:
                pdh.PdhCloseQuery(query)

    def window(self, t0, t1):
        return [dict(start_s=a-t0, end_s=b-t0, engines=eng) for a, b, eng in self.samples.copy()
                if a >= t0 and b <= t1]

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *_):
        self.stop.set()
        self.thread.join(timeout=5)
