from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    bot_token: str = Field(min_length=20)
    admin_ids: str = ""
    database_url: str = Field(min_length=20)
    redis_url: str = "redis://redis:6379/0"
    jwt_secret: str = Field(min_length=32)
    media_root: str = "/var/lib/tpsound/media"
    cors_origins: str = ""
    webapp_url: str = ""
    log_level: str = "INFO"

    @property
    def admins(self) -> set[int]:
        return {int(x.strip()) for x in self.admin_ids.replace(";", ",").split(",") if x.strip().lstrip("-").isdigit()}

@lru_cache
def get_settings() -> Settings:
    return Settings()

