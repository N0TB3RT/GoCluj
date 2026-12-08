from typing import Annotated

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")

    database_url: str
    # Shared secret for the ingest endpoint. Empty = ingest disabled (always 401).
    ingest_token: str = ""
    # Nominatim usage policy requires an identifying User-Agent and max 1 request/second.
    nominatim_url: str = "https://nominatim.openstreetmap.org/search"
    nominatim_user_agent: str = "GoCluj/0.1 (university project; geocoding Cluj event venues)"
    # Comma-separated in the CORS_ORIGINS environment variable.
    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:3000"]

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, value):
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value


settings = Settings()
