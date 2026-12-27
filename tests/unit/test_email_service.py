from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from email import policy
from email.parser import BytesParser

from email_service import LocalEmailService


def main():
    report_id = f"test-report-{uuid4()}"
    service = LocalEmailService()

    try:
        service.send_report("../invalid", "missing.pdf", "manager@example.com")
    except ValueError:
        pass
    else:
        raise AssertionError("Unsafe outbox key accepted")

    with TemporaryDirectory() as directory:
        report_path = Path(directory) / "test_report.pdf"
        report_path.write_bytes(b"%PDF-1.4 test content")

        first_result = service.send_report(
            report_id=report_id,
            report_path=str(report_path),
            recipient="manager@example.com",
        )

        email_path = Path(first_result)

        try:
            assert email_path.exists()
            original_content = email_path.read_bytes()
            original_mtime = email_path.stat().st_mtime_ns

            print("PASS: Email created")

            second_result = service.send_report(
                report_id=report_id,
                report_path=str(report_path),
                recipient="manager@example.com",
            )

            assert first_result == second_result
            assert email_path.read_bytes() == original_content
            assert email_path.stat().st_mtime_ns == original_mtime

            print("PASS: Duplicate email prevented")

            message = BytesParser(
                policy=policy.default
            ).parsebytes(original_content)

            attachments = list(message.iter_attachments())

            assert len(attachments) == 1
            assert attachments[0].get_content_type() == "application/pdf"
            assert attachments[0].get_payload(decode=True) == report_path.read_bytes()

            print("PASS: PDF attachment verified")
            print("\nALL EMAIL SERVICE TESTS PASSED")

        finally:
            email_path.unlink(missing_ok=True)


if __name__ == "__main__":
    main()