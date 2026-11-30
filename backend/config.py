import os
from pathlib import Path
from secrets import token_urlsafe
from typing import Self

import yaml
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, SecretStr, model_validator

BACKEND_DIR = Path(__file__).resolve().parent


class Settings(BaseModel):
    model_config = ConfigDict(hide_input_in_errors=True)

    debug: bool = True
    db_uri: str = f"sqlite:///{BACKEND_DIR / 'travelplanner.sqlite3'}"
    jwt_secret: SecretStr | None = None
    jwt_token_expire_days: int = Field(default=7, ge=1, le=90)
    cors_origins: list[str] = [
        "http://localhost:8080",
        "http://127.0.0.1:8080",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost",
        "http://127.0.0.1",
    ]

    planning_timeout: float = Field(default=240, gt=0, le=900)
    planning_poll_interval: float = Field(default=0.5, gt=0, le=30)
    provider_concurrency: int = Field(default=4, ge=1, le=32)

    amap_key: SecretStr | None = None
    amap_security_key: SecretStr | None = None
    amap_base_url: HttpUrl = HttpUrl("https://restapi.amap.com")
    amap_timeout: float = Field(default=8, gt=0, le=60)
    amap_max_requests_per_second: float = Field(default=4, gt=0, le=100)
    amap_retry_count: int = Field(default=2, ge=0, le=5)
    amap_retry_delay: float = Field(default=0.5, gt=0, le=10)
    map_poi_limit: int = Field(default=12, ge=1, le=25)
    route_search_samples: int = Field(default=4, ge=1, le=12)
    route_search_radius_m: int = Field(default=15_000, ge=1, le=50_000)
    smart_candidate_limit: int = Field(default=6, ge=1, le=20)

    serper_api_key: SecretStr | None = None
    serper_base_url: HttpUrl = HttpUrl("https://google.serper.dev")
    serper_timeout: float = Field(default=10, gt=0, le=60)
    search_result_limit: int = Field(default=8, ge=1, le=20)

    llm_api_key: SecretStr | None = None
    llm_model: str | None = None
    llm_base_url: HttpUrl = HttpUrl("https://api.openai.com/v1")
    llm_timeout: float = Field(default=90, gt=0, le=300)
    llm_validation_attempts: int = Field(default=3, ge=1, le=6)
    llm_tool_rounds: int = Field(default=4, ge=1, le=12)
    llm_tool_call_limit: int = Field(default=16, ge=1, le=60)

    @property
    def planning_configured(self) -> bool:
        return bool(self.amap_key and self.serper_api_key and self.llm_api_key and self.llm_model)

    smtp_host: str | None = None
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_sender: str | None = None
    smtp_username: str | None = None
    smtp_password: SecretStr | None = None
    smtp_ssl: bool = False

    @model_validator(mode="after")
    def validate_configuration(self) -> Self:
        if self.jwt_secret is None:
            if not self.debug:
                raise ValueError("debug 关闭时需要配置 jwt_secret")
            self.jwt_secret = SecretStr(token_urlsafe(48))
        if len(self.jwt_secret.get_secret_value().encode()) < 32:
            raise ValueError("jwt_secret 至少需要 32 字节")
        if bool(self.llm_api_key) != bool(self.llm_model):
            raise ValueError("llm_api_key 和 llm_model 需要同时配置")
        if bool(self.smtp_host) != bool(self.smtp_sender):
            raise ValueError("smtp_host 和 smtp_sender 需要同时配置")
        if bool(self.smtp_username) != bool(self.smtp_password):
            raise ValueError("smtp_username 和 smtp_password 需要同时配置")
        return self


def load_settings() -> Settings:
    path = Path(os.environ.get("TRAVELPLANNER_CONFIG", BACKEND_DIR / "config.yaml"))
    file_values = {}
    if path.is_file() or "TRAVELPLANNER_CONFIG" in os.environ:
        file_values = yaml.safe_load(path.read_text(encoding="utf-8"))
        if file_values is None:
            file_values = {}
        if not isinstance(file_values, dict):
            raise ValueError("配置文件必须是 YAML 映射")

    values = {
        field: os.environ.get(f"TRAVELPLANNER_{field.upper()}", file_values.get(field))
        for field in Settings.model_fields
    }
    values = {key: value for key, value in values.items() if value is not None and value != ""}
    if isinstance(values.get("cors_origins"), str):
        values["cors_origins"] = [origin.strip() for origin in values["cors_origins"].split(",") if origin.strip()]
    return Settings.model_validate(values)
