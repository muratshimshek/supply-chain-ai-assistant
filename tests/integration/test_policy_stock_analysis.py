def main():
    from datetime import date
    from repositories import get_inventory, get_sales
    from policy_retriever import PolicyRetriever
    from stock_analysis import analyze_warehouse


    warehouse_code = "TR-IST-001"

    inventory = get_inventory(warehouse_code)
    sales = get_sales(warehouse_code, 30, reference_date=date(2026, 12, 26))

    retriever = PolicyRetriever()

    policies = {
        item["sku"]: retriever.get_product_policy(item["sku"])
        for item in inventory
    }

    results = analyze_warehouse(
        inventory=inventory,
        sales=sales,
        sales_days=30,
        policies=policies,
    )

    expected = {
        "PRD-001": 40,
        "PRD-002": 460,
        "PRD-003": 0,
        "PRD-004": 870,
        "PRD-005": 0,
    }

    assert len(results) == 5

    for item in results:
        print(
            item["sku"],
            f"Target days: {item['target_days']}",
            f"Additional quantity: {item['additional_quantity']}",
            f"Policy: {item['policy_id']}",
        )

        assert item["additional_quantity"] == expected[item["sku"]]

    total = sum(item["additional_quantity"] for item in results)

    assert total == 1370

    print("Total additional quantity:", total)
    print("Policy-based stock analysis test passed.")

if __name__ == "__main__":
    main()
