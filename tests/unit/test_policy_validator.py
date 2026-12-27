def main():
    from policy_validator import extract_target_days


    text = (
        "POL-002: Hydraulic Filters (PRD-002)\n"
        "Target stock coverage: 45 days."
    )

    assert extract_target_days(text, "PRD-002") == 45

    try:
        extract_target_days(text, "PRD-004")
    except ValueError as error:
        print("Expected rejection:", error)
    else:
        raise AssertionError("Incorrect SKU was accepted.")

    print("Policy validation test passed.")

if __name__ == "__main__":
    main()
