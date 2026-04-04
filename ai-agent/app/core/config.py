from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    db_url: str
    openai_api_key: str
    github_token: Optional[str] = None
    jira_url: Optional[str] = None
    jira_username: Optional[str] = None
    jira_api_token: Optional[str] = None

    class Config:
        env_file = ".env"


settings = Settings()
