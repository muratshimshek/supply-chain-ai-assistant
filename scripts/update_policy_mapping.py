from opensearch_client import create_opensearch_client
from scripts.create_policy_index import INDEX_NAME


client = create_opensearch_client()

response = client.indices.put_mapping(
    index=INDEX_NAME,
    body={
        "properties": {
            "sku": {
                "type": "keyword"
            }
        }
    },
)

assert response["acknowledged"]

print("Policy mapping updated successfully.")