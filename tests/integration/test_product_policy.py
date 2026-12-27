def main():
    from policy_retriever import PolicyRetriever


    retriever = PolicyRetriever()

    expected = {
        "PRD-001": 30,
        "PRD-002": 45,
        "PRD-003": 30,
        "PRD-004": 60,
        "PRD-005": 15,
    }

    for sku, expected_days in expected.items():
        policy = retriever.get_product_policy(sku)

        print(policy)

        assert policy["target_days"] == expected_days

    try:
        retriever.get_product_policy("PRD-999")
    except ValueError as error:
        print("Expected rejection:", error)
    else:
        raise AssertionError("Unknown product policy was accepted.")

    print("Product policy tests passed.")

if __name__ == "__main__":
    main()
