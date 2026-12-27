from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)


def generate_stock_report_pdf(
    report: dict,
    output_path: str,
) -> str:

    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    document = SimpleDocTemplate(
        str(path),
        pagesize=landscape(A4),
        rightMargin=30,
        leftMargin=30,
        topMargin=30,
        bottomMargin=30,
    )

    styles = getSampleStyleSheet()
    elements = []

    elements.append(
        Paragraph(
            "Supply Chain Stock Analysis Report",
            styles["Title"],
        )
    )

    elements.append(Spacer(1, 20))

    approval_status = report.get(
        "approval_status", "PENDING_APPROVAL"
    )

    status_label = approval_status.replace("_", " ").title()

    summary = [
        f"Warehouse: {report['warehouse_code']}",
        f"Generated at: {report['generated_at']}",
        f"Analysis period: {report['sales_days']} days",
        f"Total products: {report['total_products']}",
        "Products requiring replenishment: "
        f"{report['products_requiring_replenishment']}",
        "Total additional quantity: "
        f"{report['total_additional_quantity']:,}",
        f"Approval status: {status_label}",
    ]

    if report.get("approver_username"):
        summary.append(
            f"Decision by: {report['approver_username']}"
        )

    if report.get("decision_at"):
        summary.append(
            f"Decision at: {report['decision_at']}"
        )

    for line in summary:
        elements.append(
            Paragraph(escape(line), styles["Normal"])
        )
        elements.append(Spacer(1, 5))

    elements.append(Spacer(1, 20))

    elements.append(
        Paragraph("Stock Analysis Details", styles["Heading2"])
    )

    table_data = [
        [
            "SKU",
            "Product",
            "Current\nStock",
            "Total\nSales",
            "Target\nDays",
            "Target\nStock",
            "Additional\nQuantity",
            "Policy",
        ]
    ]

    for item in report["products"]:
        table_data.append([
            item["sku"],
            item["name"],
            item["quantity"],
            item["total_sales"],
            item["target_days"],
            item["target_stock"],
            item["additional_quantity"],
            item["policy_id"],
        ])

    table = Table(
        table_data,
        colWidths=[65, 160, 65, 65, 65, 65, 80, 70],
        repeatRows=1,
    )

    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#17365D")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("ALIGN", (2, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 10),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [
            colors.white,
            colors.HexColor("#F0F4F8"),
        ]),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
    ]))

    elements.append(table)
    elements.append(Spacer(1, 20))

    elements.append(
        Paragraph(
            "Policy source: inventory_policy.txt",
            styles["Normal"],
        )
    )

    approval_notes = {
        "PENDING_APPROVAL": (
            "Manager approval is required before external execution."
        ),
        "APPROVED": (
            "This report has been approved by an authorized manager."
        ),
        "REJECTED": (
            "This report has been rejected. "
            "External execution is not authorized."
        ),
        "EXPIRED": (
            "The approval period has expired. "
            "External execution is not authorized."
        ),
    }

    elements.append(
        Paragraph(
            approval_notes.get(
                approval_status,
                "Approval status is unknown.",
            ),
            styles["Normal"],
        )
    )

    document.build(elements)

    return str(path)