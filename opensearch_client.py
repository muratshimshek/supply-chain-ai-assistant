import os

from dotenv import load_dotenv
from opensearchpy import OpenSearch

load_dotenv()


def create_opensearch_client() -> OpenSearch:
    return OpenSearch(
        hosts=[
            {
                "host": os.getenv("OPENSEARCH_HOST", "127.0.0.1"),
                "port": int(os.getenv("OPENSEARCH_PORT", "9201")),
            }
        ],
        use_ssl=False,
        timeout=10,
    )