import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")
    GITHUB_WEBHOOK_SECRET = os.getenv("GITHUB_WEBHOOK_SECRET", "")
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

settings = Config()
