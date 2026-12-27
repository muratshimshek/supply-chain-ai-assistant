from email.message import EmailMessage
from pathlib import Path
import re
import os
from tempfile import NamedTemporaryFile


class LocalEmailService:

    def send_report(
        self,
        report_id: str,
        report_path: str,
        recipient: str,
    ) -> str:

        if not re.fullmatch(r"[A-Za-z0-9_-]+", report_id):
            raise ValueError("Invalid outbox key")
        outbox = Path("outbox")
        outbox.mkdir(parents=True, exist_ok=True)

        output_path = outbox / f"{report_id}.eml"

        if output_path.exists():
            return str(output_path)

        attachment = Path(report_path)

        message = EmailMessage()
        message["From"] = "reports@example.com"
        message["To"] = recipient
        message["Subject"] = "Approved Stock Replenishment Report"

        message.set_content(
            "The stock replenishment report has been approved.\n\n"
            f"Report ID: {report_id}\n\n"
            "Please find the report attached."
        )

        message.add_attachment(
            attachment.read_bytes(),
            maintype="application",
            subtype="pdf",
            filename=attachment.name,
        )

        with NamedTemporaryFile(
            dir=outbox,
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)

        try:
            temporary_path.write_bytes(message.as_bytes())

            try:
                os.link(temporary_path, output_path)
            except FileExistsError:
                pass

        finally:
            temporary_path.unlink(missing_ok=True)

        return str(output_path)