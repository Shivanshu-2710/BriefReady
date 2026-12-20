
import asyncio
import os

from dotenv import load_dotenv
from google import genai

load_dotenv()

async def main():
    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        print("GEMINI_API_KEY not found.")
        return

    client = genai.Client(api_key=api_key)

    print("Available Flash models:\n")

    async for model in await client.aio.models.list():
        if "flash" in model.name.lower():
            print("Model:", model.name)
            print("Supported actions:", model.supported_actions)
            print("-" * 40)

asyncio.run(main())
