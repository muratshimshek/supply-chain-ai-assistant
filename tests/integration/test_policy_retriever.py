def main():
    from policy_retriever import PolicyRetriever


    retriever = PolicyRetriever()

    results = retriever.search(
        query="Target coverage for hydraulic filters",
        top_k=3,
    )

    for result in results:
        print("Policy:", result["policy_id"])
        print("Score:", result["score"])
        print("Source:", result["source"])
        print("Text:", result["text"])
        print("-" * 50)

    assert results[0]["policy_id"] == "POL-002"

    print("Retrieval test passed.")

if __name__ == "__main__":
    main()
