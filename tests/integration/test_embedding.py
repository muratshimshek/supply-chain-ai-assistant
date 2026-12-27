def main():
    import math

    from embedding_client import EmbeddingClient


    client = EmbeddingClient()

    text = "Hydraulic Filters target stock coverage is 45 days."

    embedding = client.embed(text)

    print("Vector dimensions:", len(embedding))
    print("First 5 values:", embedding[:5])

    norm = math.sqrt(sum(value ** 2 for value in embedding))

    print("Vector norm:", norm)

    assert len(embedding) == 512
    assert math.isclose(norm, 1.0, abs_tol=1e-5)

    print("Embedding test passed.")

if __name__ == "__main__":
    main()
