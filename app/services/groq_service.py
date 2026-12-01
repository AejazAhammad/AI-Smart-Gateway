import os

from dotenv import load_dotenv
from groq import Groq
from app.services.retry_handler import retry_request
from app.config import settings

load_dotenv()

client = Groq(
    api_key=os.getenv("GROQ_API_KEY"),
    timeout=settings.AI_TIMEOUT,
    max_retries=0
)

MODEL_NAME = "openai/gpt-oss-20b"


def generate_response(message):
    response = retry_request(
        client.chat.completions.create,
        model=MODEL_NAME,
        messages=[
            {"role": "user", "content": message}
        ]
    )

    reply = response.choices[0].message.content
    usage = response.usage

    return {
        "reply": reply,
        "prompt_tokens": usage.prompt_tokens,
        "completion_tokens": usage.completion_tokens,
        "total_tokens": usage.total_tokens
    }

def check_ai_provider():
    client.models.list()
    return True