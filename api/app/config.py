from pathlib import Path
from pydantic_settings import BaseSettings
class Settings(BaseSettings):
    wc_url: str = ""
    wc_consumer_key: str = ""
    wc_consumer_secret: str = ""
    wc_webhook_secret: str = ""
    medusa_url: str = ""
    medusa_secret_api_key: str = ""
    medusa_push_tracking: bool = False
    medusa_notify_customer: bool = False
    api_key: str
    database_url: str
    redis_url: str = "redis://redis:6379/0"
    data_dir: Path = Path("/data")
    max_tries: int = 5
    max_upload_mb: int = 10
    @property
    def wc_enabled(self): return bool(self.wc_url and self.wc_consumer_key and self.wc_consumer_secret)
    @property
    def medusa_enabled(self): return bool(self.medusa_url and self.medusa_secret_api_key)
    @property
    def inbox(self): return self.data_dir / "inbox"
    @property
    def archive(self): return self.data_dir / "archive"
    @property
    def rejected(self): return self.data_dir / "rejected"
    @property
    def export_path(self): return self.data_dir / "export" / "commandes.xlsx"
settings = Settings()
