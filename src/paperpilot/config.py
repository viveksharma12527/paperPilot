from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    gemini_api_key: SecretStr = SecretStr("")
    gemini_model: str = "gemini-3.8-flash"
    # shortcut: saved papers keep their old vectors, delete them if you change this model
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    database_url: str = "postgresql://localhost:5433/paperpilot"


settings = Settings()
