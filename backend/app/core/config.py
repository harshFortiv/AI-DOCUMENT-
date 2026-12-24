from pathlib import Path
from pydantic import Field, SecretStr, ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]
ENV_FILE = BASE_DIR / ".env"
ENV_EXAMPLE_FILE = BASE_DIR / ".env.example"

SUPABASE_ENV_NAMES = {
    "supabase_url": "SUPABASE_URL",
    "supabase_service_role_key": "SUPABASE_SERVICE_ROLE_KEY",
}


class Settings(BaseSettings):

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
        populate_by_name=True,
    )

    app_env: str = "development"
    api_prefix: str = "/api"
    supabase_url: str = Field(validation_alias="SUPABASE_URL")
    supabase_service_role_key: SecretStr = Field(
        validation_alias="SUPABASE_SERVICE_ROLE_KEY"
    )
    supabase_jwt_secret: SecretStr | None = None
    storage_bucket: str = "property-documents"
    max_upload_mb: int = 20
    low_confidence_threshold: float = 0.75
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    tesseract_cmd: str = ""
    cors_origins: str = (
        "http://localhost:5173,"
        "http://127.0.0.1:5173"
    )

    @field_validator("supabase_url", "supabase_service_role_key")
    @classmethod
    def reject_empty_supabase_credentials(cls, value, info):
        raw_value = (
            value.get_secret_value() if isinstance(value, SecretStr) else value
        )
        if not raw_value.strip():
            raise ValueError(f"{info.field_name} must not be empty")
        return value


def load_settings(env_file: str | Path | None = ENV_FILE) -> Settings:
    try:
        return Settings(_env_file=env_file)
    except ValidationError as exc:
        error_locations = {
            str(error["loc"][0])
            for error in exc.errors()
            if error.get("loc")
        }
        missing_supabase_names = [
            env_name
            for field_name, env_name in SUPABASE_ENV_NAMES.items()
            if field_name in error_locations or env_name in error_locations
        ]

        if missing_supabase_names:
            names = ", ".join(missing_supabase_names)
            raise RuntimeError(
                f"Missing or empty required Supabase environment variable(s): {names}. "
                f"Set them in the process environment or in {ENV_FILE}. "
                f"Copy {ENV_EXAMPLE_FILE} to {ENV_FILE} and fill valid values."
            ) from None

        raise RuntimeError(
            f"Invalid backend configuration. Check the process environment and "
            f"{ENV_FILE} for invalid values."
        ) from None


settings = load_settings()