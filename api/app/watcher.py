import asyncio, logging
from pathlib import Path
from arq import create_pool
from arq.connections import RedisSettings
from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer
from .config import settings
class Handler(FileSystemEventHandler):
    def __init__(self,loop,pool): self.loop,self.pool=loop,pool
    def trigger(self,event):
        name=Path(getattr(event,"dest_path",None) or event.src_path).name
        if event.is_directory or not name.lower().endswith(".xlsx") or name.startswith("~$"): return
        asyncio.run_coroutine_threadsafe(self.pool.enqueue_job("import_inbox",_job_id="import_inbox",_defer_by=6),self.loop)
    on_created=on_modified=on_moved=trigger
async def main():
    logging.basicConfig(level=logging.INFO)
    pool=await create_pool(RedisSettings.from_dsn(settings.redis_url))
    observer=Observer(); observer.schedule(Handler(asyncio.get_running_loop(),pool),str(settings.inbox),recursive=False)
    observer.start()
    try:
        while True: await asyncio.sleep(3600)
    finally:
        observer.stop(); observer.join(); await pool.aclose()
if __name__=="__main__": asyncio.run(main())
