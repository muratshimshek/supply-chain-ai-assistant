def main():
    from tempfile import TemporaryDirectory
    from pathlib import Path
    from datetime import date
    from repositories import get_inventory, get_sales
    from policy_retriever import PolicyRetriever
    from stock_analysis import analyze_warehouse
    from report_service import build_stock_report
    from report_generator import generate_stock_report_pdf


    warehouse_code = "TR-IST-001"
    sales_days = 30

    inventory = get_inventory(warehouse_code)
    sales = get_sales(warehouse_code, sales_days, reference_date=date(2026, 12, 26))

    retriever = PolicyRetriever()

    policies = {
        item["sku"]: retriever.get_product_policy(item["sku"])
        for item in inventory
    }

    results = analyze_warehouse(
        inventory=inventory,
        sales=sales,
        sales_days=sales_days,
        policies=policies,
    )

    report = build_stock_report(
        warehouse_code=warehouse_code,
        sales_days=sales_days,
        results=results,
    )

    with TemporaryDirectory() as folder:
        path = Path(folder) / "stock_analysis_test.pdf"
        generate_stock_report_pdf(report, str(path))
        assert path.read_bytes().startswith(b"%PDF")
        assert report["total_additional_quantity"] == 1370


if __name__ == "__main__":
    main()
