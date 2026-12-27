import re


def extract_target_days(text: str, expected_sku: str) -> int:

    sku_match = re.search(r"\((PRD-\d{3})\)", text)

    if not sku_match or sku_match.group(1) != expected_sku:
        raise ValueError("Policy SKU mismatch.")

    days_match = re.search(
        r"Target stock coverage:\s*(\d+)\s+days\.",
        text,
    )

    if not days_match:
        raise ValueError("Target stock coverage not found.")

    target_days = int(days_match.group(1))

    if not 1 <= target_days <= 365:
        raise ValueError("Invalid target stock coverage.")

    return target_days