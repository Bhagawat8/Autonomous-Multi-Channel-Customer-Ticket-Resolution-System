from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

# Load .env from the same folder as this script (OpenAI() only sees real env vars).
load_dotenv(Path(__file__).resolve().parent / ".env")

client = OpenAI()

response = client.responses.create(
    model="gpt-5.4-nano",
    input="Write a short bedtime story about a unicorn.",
)

print(response.output_text)
