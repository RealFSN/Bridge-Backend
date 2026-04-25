from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    db_host: str = "localhost"
    db_user: str = 'root'
    db_password: str
    db_name: str = 'sl_project'
    openai_api_key: str
    gemini_api_key: str

    model_config = SettingsConfigDict(env_file=".env")

settings = Settings()