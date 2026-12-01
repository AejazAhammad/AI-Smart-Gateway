import os
from dotenv import load_dotenv

load_dotenv()


class Settings:
    GROQ_API_KEY = os.getenv("GROQ_API_KEY")
    GATEWAY_API_KEY = os.getenv("GATEWAY_API_KEY")
    APP_NAME = os.getenv("APP_NAME", "AI Smart Gateway")
    APP_ENV = os.getenv("APP_ENV", "development")

    RATE_LIMIT = int(os.getenv("RATE_LIMIT", "10"))
    RATE_LIMIT_WINDOW = int(os.getenv("RATE_LIMIT_WINDOW", "60"))
    CACHE_TTL = int(os.getenv("CACHE_TTL", "300"))
    MAX_MESSAGE_LENGTH = int(os.getenv("MAX_MESSAGE_LENGTH", "4000"))
    AI_TIMEOUT = float(os.getenv("AI_TIMEOUT", "15"))
    RETRY_COUNT = int(os.getenv("RETRY_COUNT", "3"))

    def validate(self):
        
        required_settings = {
            "GROQ_API_KEY": self.GROQ_API_KEY,
            "GATEWAY_API_KEY": self.GATEWAY_API_KEY,
        }

        for name, value in required_settings.items():
            if not value or not value.strip():
                raise ValueError(f"{name} is missing")
            
        positive_settings = {
            "RATE_LIMIT": self.RATE_LIMIT,
            "RATE_LIMIT_WINDOW": self.RATE_LIMIT_WINDOW,
            "CACHE_TTL": self.CACHE_TTL,
            "MAX_MESSAGE_LENGTH": self.MAX_MESSAGE_LENGTH,
            "AI_TIMEOUT": self.AI_TIMEOUT,
        }

        for name, value in positive_settings.items():
            if value <= 0:
                raise ValueError(f"{name} must be greater than 0")

        if self.RETRY_COUNT < 0:
            raise ValueError("RETRY_COUNT cannot be negative")


settings = Settings()
settings.validate()