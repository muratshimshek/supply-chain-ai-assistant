def main():
    from document_loader import load_policy_chunks


    chunks = load_policy_chunks("documents/inventory_policy.txt")

    for chunk in chunks:
        print(chunk)
        print("-" * 50)

    assert len(chunks) == 7

    print("Document loading test passed.")

if __name__ == "__main__":
    main()
