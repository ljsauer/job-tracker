from pathlib import Path

from pydantic import computed_field, model_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    root_dir: Path = Path(__file__).parent

    # Gmail
    gmail_scopes: list[str] = ["https://www.googleapis.com/auth/gmail.readonly"]
    gmail_search_query: str = (
        "(subject:(application OR applied OR applying OR opportunity OR position OR role OR interview "
        "newer_than:2d"
    )

    # Anthropic
    anthropic_model: str = (
        "claude-haiku-4-5-20251001"  # model used for email extraction
    )

    @computed_field
    @property
    def data_dir(self) -> Path:
        return self.root_dir / "data"

    @computed_field
    @property
    def credentials_dir(self) -> Path:
        return self.root_dir / "credentials"

    @computed_field
    @property
    def data_file(self) -> Path:
        return self.data_dir / "applications.json"

    @computed_field
    @property
    def token_file(self) -> Path:
        return self.credentials_dir / "token.json"

    @computed_field
    @property
    def credentials_file(self) -> Path:
        return self.credentials_dir / "google_credentials.json"

    @model_validator(mode="after")
    def _create_directories(self) -> "Settings":
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.credentials_dir.mkdir(parents=True, exist_ok=True)
        return self


settings = Settings()
