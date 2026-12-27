import httpx


class SupplyChainAPIClient:
    def __init__(self, base_url: str, access_token: str):
        self.base_url = base_url.rstrip("/")
        self.headers = {
            "Authorization": f"Bearer {access_token}"
        }

    async def get_inventory(self, warehouse_code: str):
        async with httpx.AsyncClient(
            base_url=self.base_url,
            headers=self.headers,
            timeout=10.0,
        ) as client:
            response = await client.get(
                f"/warehouses/{warehouse_code}/inventory"
            )

            response.raise_for_status()

            return response.json()

    async def get_sales(
        self,
        warehouse_code: str,
        days: int = 30,
        ):
        async with httpx.AsyncClient(
            base_url=self.base_url,
            headers=self.headers,
            timeout=10.0,
        ) as client:
            response = await client.get(
                f"/warehouses/{warehouse_code}/sales",
                params={"days": days},
            )

            response.raise_for_status()

            return response.json()

    async def get_my_profile(self) -> dict:
            async with httpx.AsyncClient(
            base_url=self.base_url,
            headers=self.headers,
            timeout=10.0,
            ) as client:
             response = await client.get("/auth/me")

            response.raise_for_status()

            return response.json()

    async def create_report(
        self,
        warehouse_code: str,
        sales_days: int = 30,
    ) -> dict:

        async with httpx.AsyncClient(
            base_url=self.base_url,
            headers=self.headers,
            timeout=10.0,
        ) as client:

            response = await client.post(
                "/reports",
                json={
                    "warehouse_code": warehouse_code,
                    "sales_days": sales_days,
                },
            )

            response.raise_for_status()
            return response.json()

    async def get_report_status(
        self,
        report_id: str,
    ) -> dict:

        async with httpx.AsyncClient(
            base_url=self.base_url,
            headers=self.headers,
            timeout=10.0,
        ) as client:

            response = await client.get(
                f"/reports/{report_id}"
            )

            response.raise_for_status()
            return response.json()