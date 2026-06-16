import os
import asyncio
from concurrent.futures import ProcessPoolExecutor

_process_executor = None

async def runBlocking(func, *args):
    """Универсальный запуск блокирующей функции в пуле потоков/процессов"""
    cpu_count = os.cpu_count() or 1

    if cpu_count == 1:
        return await asyncio.to_thread(func, *args)

    global _process_executor
    if _process_executor is None:
        _process_executor = ProcessPoolExecutor(max_workers=cpu_count)

    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(_process_executor, func, *args)
