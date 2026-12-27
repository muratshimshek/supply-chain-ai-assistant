import os
import asyncio
from getpass import getpass
from pathlib import Path
from email import policy
from email.parser import BytesParser

import httpx


BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000")


async def login(client, username):
    password = getpass(f"{username} password: ")

    response = await client.post(
        "/auth/login",
        json={
            "username": username,
            "password": password,
        },
    )

    response.raise_for_status()

    return {
        "Authorization": f"Bearer {response.json()['access_token']}"
    }


async def wait_for_status(client, report_id, headers, expected):
    for _ in range(60):
        response = await client.get(
            f"/reports/{report_id}",
            headers=headers,
        )

        response.raise_for_status()

        if response.json()["status"] == expected:
            print(f"PASS: Report status is {expected}")
            return

        await asyncio.sleep(1)

    raise TimeoutError(f"Expected status: {expected}")


async def main():
    async with httpx.AsyncClient(
        base_url=BASE_URL,
        timeout=30,
    ) as client:

        murat = await login(client, "murat")
        ahmet = await login(client, "ahmet")
        mehmet = await login(client, "mehmet")

        response = await client.post(
            "/reports",
            headers=murat,
            json={
                "warehouse_code": "TR-IST-001",
                "sales_days": 30,
            },
        )

        assert response.status_code == 202, response.text

        report_id = response.json()["report_id"]
        print(f"PASS: Report created: {report_id}")

        await wait_for_status(
            client, report_id, murat, "PENDING_APPROVAL"
        )

        response = await client.post(
            f"/reports/{report_id}/approval",
            headers=murat,
            json={"approved": True},
        )

        assert response.status_code == 403, response.text
        print("PASS: Warehouse manager approval denied")
        download = f"/reports/{report_id}/download"
        pending = await client.get(download, headers=murat)
        assert pending.status_code == 200 and pending.content.startswith(b"%PDF")
        assert (await client.get(download, headers=ahmet)).status_code == 403

        response = await client.get(
            f"/reports/{report_id}",
            headers=ahmet,
        )

        assert response.status_code == 403, response.text
        print("PASS: Cross-warehouse access denied")

        response = await client.post(
            f"/reports/{report_id}/approval",
            headers=mehmet,
            json={"approved": True},
        )

        assert response.status_code == 202, response.text
        print("PASS: Country manager approval accepted")

        await wait_for_status(
            client, report_id, mehmet, "APPROVED"
        )

        email_path = Path("outbox") / f"{report_id}.eml"

        for _ in range(30):
            if email_path.exists():
                break

            await asyncio.sleep(1)

        assert email_path.exists(), "Email was not created"

        print("PASS: Approved report email created")

        message = BytesParser(
            policy=policy.default
        ).parsebytes(email_path.read_bytes())

        attachments = list(message.iter_attachments())

        assert len(attachments) == 1
        assert attachments[0].get_content_type() == "application/pdf"

        pdf_path = Path("reports") / f"{report_id}.pdf"

        final = await client.get(download, headers=mehmet)
        assert final.content == pdf_path.read_bytes() != pending.content
        repeated = await client.post(f"/reports/{report_id}/approval",
                                     headers=mehmet, json={"approved": False})
        assert repeated.status_code == 409
        assert attachments[0].get_payload(
            decode=True
        ) == pdf_path.read_bytes()

        print("PASS: Email PDF attachment verified")
        print("\nALL REPORT API TESTS PASSED")


if __name__ == "__main__":
    asyncio.run(main())