from datetime import datetime, timezone


def build_stock_report(
    warehouse_code: str,
    sales_days: int,
    results: list[dict],
) -> dict:

    return {
        "warehouse_code": warehouse_code,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "sales_days": sales_days,
        "total_products": len(results),
        "products_requiring_replenishment": sum(
            1 for item in results
            if item["additional_quantity"] > 0
        ),
        "total_additional_quantity": sum(
            item["additional_quantity"]
            for item in results
        ),
        "products": results,
    }