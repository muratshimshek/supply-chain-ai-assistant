from embedding_client import EmbeddingClient
from opensearch_client import create_opensearch_client
from scripts.create_policy_index import INDEX_NAME
from policy_validator import extract_target_days


class PolicyRetriever:

    def __init__(self):
        self.search_client = create_opensearch_client()

    def search(self, query: str, top_k: int = 3) -> list[dict]:
        query_vector = EmbeddingClient().embed(query)

        response = self.search_client.search(
            index=INDEX_NAME,
            body={
                "size": top_k,
                "_source": ["policy_id", "source", "text"],
                "query": {
                    "knn": {
                        "embedding": {
                            "vector": query_vector,
                            "k": top_k,
                        }
                    }
                },
            },
        )

        return [
            {
                **hit["_source"],
                "score": hit["_score"],
            }
            for hit in response["hits"]["hits"]
        ]

    def get_product_policy(self, sku: str) -> dict:
        response = self.search_client.search(
            index=INDEX_NAME,
            body={
                "size": 2,
                "_source": ["policy_id", "source", "text", "sku"],
                "query": {
                    "term": {
                        "sku": sku
                    }
                },
            },
        )

        hits = response["hits"]["hits"]

        if not hits:
            raise ValueError(f"Policy not found for SKU: {sku}")

        if len(hits) > 1:
            raise ValueError(f"Multiple policies found for SKU: {sku}")

        policy = hits[0]["_source"]

        target_days = extract_target_days(
            policy["text"],
            sku,
        )

        return {
            "sku": sku,
            "policy_id": policy["policy_id"],
            "source": policy["source"],
            "target_days": target_days,
        }