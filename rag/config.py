import os
from pathlib import Path

from dotenv import load_dotenv
from pinecone import Pinecone


# Project root: alarm-investigation-copilot/
PROJECT_ROOT = Path(__file__).resolve().parents[1]

# Load variables from the project-root .env file.
load_dotenv(PROJECT_ROOT / ".env")


def get_pinecone_index():
    """
    Connect to the Pinecone index configured in .env.
    """
    api_key = os.getenv("PINECONE_API_KEY")
    index_name = os.getenv("PINECONE_INDEX_NAME")

    if not api_key:
        raise ValueError("PINECONE_API_KEY is missing from .env")

    if not index_name:
        raise ValueError("PINECONE_INDEX_NAME is missing from .env")

    client = Pinecone(api_key=api_key)

    return client.index(name=index_name)


def get_namespace() -> str:
    """
    Return the namespace for our procedure documents.
    """
    return os.getenv("PINECONE_NAMESPACE", "procedures")