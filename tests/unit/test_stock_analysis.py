from stock_analysis import (
    calculate_product_metrics,
    analyze_warehouse,
)

def test_normal_sales():
    result = calculate_product_metrics(
        quantity=200,
        total_sales=240,
    )

    assert result["daily_sales"] == 8
    assert result["stock_coverage_days"] == 25
    assert result["target_stock"] == 240
    assert result["additional_quantity"] == 40

    print("PASSED: Normal sales")


def test_zero_sales():
    result = calculate_product_metrics(
        quantity=100,
        total_sales=0,
    )

    assert result["daily_sales"] == 0
    assert result["stock_coverage_days"] is None
    assert result["additional_quantity"] == 0

    print("PASSED: Zero sales")


def test_excess_stock():
    result = calculate_product_metrics(
        quantity=450,
        total_sales=90,
    )

    assert result["stock_coverage_days"] == 150
    assert result["additional_quantity"] == 0

    print("PASSED: Excess stock")


def test_warehouse_analysis():
    inventory = [
        {"sku": "PRD-001", "name": "Industrial Bearings", "quantity": 200},
        {"sku": "PRD-002", "name": "Hydraulic Filters", "quantity": 80},
        {"sku": "PRD-003", "name": "Drive Belts", "quantity": 450},
        {"sku": "PRD-004", "name": "Electrical Connectors", "quantity": 30},
        {"sku": "PRD-005", "name": "Pressure Sensors", "quantity": 120},
    ]

    sales = [
        {"sku": "PRD-004", "total_sales": 450},
        {"sku": "PRD-002", "total_sales": 360},
        {"sku": "PRD-001", "total_sales": 240},
        {"sku": "PRD-005", "total_sales": 120},
        {"sku": "PRD-003", "total_sales": 90},
    ]

    results = analyze_warehouse(inventory, sales)

    assert len(results) == 5

    assert [
        item["additional_quantity"]
        for item in results
    ] == [40, 280, 0, 420, 0]

    total = sum(
        item["additional_quantity"]
        for item in results
    )

    assert total == 740

    print("PASSED: Warehouse analysis")


def test_missing_inventory():
    inventory = [
        {"sku": "PRD-001", "name": "Industrial Bearings", "quantity": 200},
    ]

    sales = [
        {"sku": "PRD-001", "total_sales": 240},
        {"sku": "PRD-002", "total_sales": 360},
    ]

    try:
        analyze_warehouse(inventory, sales)
    except ValueError as error:
        assert "PRD-002" in str(error)
        print("PASSED: Missing inventory detected")
    else:
        raise AssertionError("Missing inventory was not detected.")

if __name__ == "__main__":
    test_normal_sales()
    test_zero_sales()
    test_excess_stock()
    test_warehouse_analysis()
    test_missing_inventory()