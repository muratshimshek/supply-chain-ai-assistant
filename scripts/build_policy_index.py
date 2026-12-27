from document_loader import load_policy_chunks
from embedding_client import EmbeddingClient
from opensearch_client import create_opensearch_client
from scripts.create_policy_index import INDEX_NAME, main as ensure_index


def main(sku_only=False):
    ensure_index()
    chunks = load_policy_chunks("documents/inventory_policy.txt")

    embedding_client = None
    search_client = create_opensearch_client()

    for chunk in chunks:
        existing = search_client.get(index=INDEX_NAME, id=chunk["id"], ignore=404)
        if existing.get("found"):
            source = existing["_source"]
            if any(source.get(key) != chunk[key] for key in ("text", "source", "sku")):
                raise ValueError(f"Policy {chunk['id']} differs. Review before replacing existing data.")
            if sku_only or source.get("embedding"):
                continue
        if not sku_only:
            embedding_client = embedding_client or EmbeddingClient()
            embedding = embedding_client.embed(chunk["text"])
            if existing.get("found"):
                search_client.update(index=INDEX_NAME, id=chunk["id"],
                                     body={"doc": {"embedding": embedding}},
                                     if_seq_no=existing["_seq_no"], if_primary_term=existing["_primary_term"])
                continue

        document = {
            "policy_id": chunk["id"],
            "source": chunk["source"],
            "text": chunk["text"],
            **({} if sku_only else {"embedding": embedding}),
            "sku": chunk["sku"],
        }

        response = search_client.create(
            index=INDEX_NAME,
            id=chunk["id"],
            body=document,
        )

        print(f"{chunk['id']}: {response['result']}")

    search_client.indices.refresh(index=INDEX_NAME)

    count = search_client.count(index=INDEX_NAME)["count"]

    print(f"Total indexed documents: {count}")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--sku-only", action="store_true", help="Index without calling Bedrock")
    main(parser.parse_args().sku_only)