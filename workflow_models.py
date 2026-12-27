from dataclasses import dataclass


@dataclass
class StockAnalysisRequest:
    user_id: int
    warehouse_code: str
    sales_days: int = 30
    target_days: int = 30