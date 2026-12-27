from document_loader import load_policy_chunks
from opensearch_client import create_opensearch_client
from scripts.create_policy_index import INDEX_NAME


client = create_opensearch_client()

chunks = load_policy_chunks("documents/inventory_policy.txt")

for chunk in chunks:
    response = client.update(
        index=INDEX_NAME,
        id=chunk["id"],
        body={
            "doc": {
                "sku": chunk["sku"],
            }
        },
    )

    print(f"{chunk['id']}: {response['result']}")

client.indices.refresh(index=INDEX_NAME)

print("Policy metadata update completed.")