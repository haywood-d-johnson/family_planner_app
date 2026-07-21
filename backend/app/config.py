from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_ignore_empty=True, extra="ignore")
    
    SUPABASE_URL: SecretStr = Field(alias="SUPABASE_URL")
    SUPABASE_PUBLISHABLE_KEY: SecretStr = Field(alias="SUPABASE_PUBLISHABLE_KEY")
    SUPABASE_SECRET_KEY: SecretStr = Field(alias="SUPABASE_SECRET_KEY")
    
    DATABASE_PASSWORD: SecretStr = Field(alias="DATABASE_PASSWORD")

    SQLALCHEMY_DATABASE_URL: SecretStr = Field(alias="SQLALCHEMY_DATABASE_URL")
settings = Settings()
