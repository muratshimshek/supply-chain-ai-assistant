import math


def calculate_product_metrics(
    quantity: int,
    total_sales: int,
    sales_days: int = 30,
    target_days: int = 30,
) -> dict:
    if sales_days <= 0 or target_days <= 0:
        raise ValueError("Days must be greater than zero.")

    if quantity < 0 or total_sales < 0:
        raise ValueError("Quantities cannot be negative.")

    daily_sales = total_sales / sales_days

    stock_coverage_days = (
        quantity / daily_sales
        if daily_sales > 0
        else None
    )

    target_stock = math.ceil(
        total_sales * target_days / sales_days
    )

    additional_quantity = max(
        0,
        target_stock - quantity,
    )

    return {
        "daily_sales": round(daily_sales, 2),
        "stock_coverage_days": (
            round(stock_coverage_days, 2)
            if stock_coverage_days is not None
            else None
        ),
        "target_stock": target_stock,
        "additional_quantity": additional_quantity,
    }

def analyze_warehouse(
    inventory: list[dict],
    sales: list[dict],
    sales_days: int = 30,
    target_days: int = 30,
    policies: dict | None = None,
) -> list[dict]:
    sales_by_sku = {
        item["sku"]: item["total_sales"]
        for item in sales
    }

    inventory_skus = {
        item["sku"]
        for item in inventory
    }

    missing_skus = set(sales_by_sku) - inventory_skus

    if missing_skus:
        raise ValueError(
            f"Missing inventory records: {sorted(missing_skus)}"
        )

    results = []

    for item in inventory:
        sku = item["sku"]
        total_sales = sales_by_sku.get(sku, 0)

        policy = None
        product_target_days = target_days

        if policies is not None:
            if sku not in policies:
                raise ValueError(f"Missing policy for SKU: {sku}")

            policy = policies[sku]
            product_target_days = policy["target_days"]

        metrics = calculate_product_metrics(
            quantity=item["quantity"],
            total_sales=total_sales,
            sales_days=sales_days,
            target_days=product_target_days,
        )

        results.append({
            "sku": sku,
            "name": item["name"],
            "quantity": item["quantity"],
            "total_sales": total_sales,
            **metrics,
            "target_days": product_target_days,
            "policy_id": policy["policy_id"] if policy else None,
            "policy_source": policy["source"] if policy else None,
        })

    return results