from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env")

    database_url: str = "sqlite+aiosqlite:///./inbox.db"
    max_body_size: int = 1024 * 1024
    max_requests: int = 100


settings = Settings()
