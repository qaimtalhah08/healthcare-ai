"""
Centralized application configuration.

All settings are read from environment variables (injected via .env in
docker-compose). Import `settings` anywhere instead of reading os.environ
directly — this keeps config in one type-safe place.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # ---------- App ----------
    APP_ENV: str = "development"
    LOG_LEVEL: str = "info"

    # ---------- Database ----------
    DATABASE_URL: str

    # ---------- Keycloak (auth) ----------
    KEYCLOAK_URL: str
    KEYCLOAK_REALM: str
    KEYCLOAK_CLIENT_ID: str
    KEYCLOAK_JWKS_URL: str
    # Admin API (used to create patient logins from the dashboard).
    KC_ADMIN_USER: str = "admin"
    KC_ADMIN_PASSWORD: str = "admin"

    # ---------- Azure OpenAI (gpt-4o-mini) ----------
    AZURE_OPENAI_ENDPOINT: str
    AZURE_OPENAI_API_KEY: str
    AZURE_OPENAI_DEPLOYMENT: str = "gpt-4o-mini"
    AZURE_OPENAI_API_VERSION: str = "2024-08-01-preview"

    # ---------- MCP server (tools layer) ----------
    MCP_SERVER_URL: str

    @property
    def is_production(self) -> bool:
        return self.APP_ENV.lower() == "production"


# Single shared instance — import this everywhere
settings = Settings()
