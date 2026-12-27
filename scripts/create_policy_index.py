from opensearch_client import create_opensearch_client


INDEX_NAME = "inventory-policies"

INDEX_CONFIG = {
    "settings": {
        "index": {
            "knn": True,
            "number_of_shards": 1,
            "number_of_replicas": 0,
        }
    },
    "mappings": {
        "properties": {
            "policy_id": {
                "type": "keyword"
            },
            "source": {
                "type": "keyword"
            },
            "text": {
                "type": "text"
            },
            "embedding": {
                "type": "knn_vector",
                "dimension": 512,
                "method": {
                    "name": "hnsw",
                    "space_type": "cosinesimil",
                    "engine": "lucene",
                },
            },
            "sku": {
                "type": "keyword"
        },
        }
    },
}


def main():
    client = create_opensearch_client()

    if client.indices.exists(index=INDEX_NAME):
        print("Index already exists.")
        return

    client.indices.create(
        index=INDEX_NAME,
        body=INDEX_CONFIG,
    )

    print(f"Index created: {INDEX_NAME}")


if __name__ == "__main__":
    main()