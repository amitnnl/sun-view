"""PDF GST Invoice generator (ReportLab) and CSV / Excel / PDF BI report exporters."""

import csv
import io

from openpyxl import Workbook
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.models.auth import Property
from app.models.finance import Invoice
from app.schemas.finance import ExecutiveKpiReport


def generate_gst_invoice_pdf(invoice: Invoice, prop: Property) -> bytes:
    """Render a GST-compliant tax invoice PDF using ReportLab."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=14 * mm, rightMargin=14 * mm)
    styles = getSampleStyleSheet()
    elements = []

    elements.append(Paragraph(f"<b>{prop.legal_entity_name}</b> ({prop.name})", styles["Title"]))
    elements.append(
        Paragraph(
            f"{prop.address_line1}, {prop.city}, {prop.state} - {prop.postal_code} | "
            f"GSTIN: <b>{prop.gstin or 'UNREGISTERED'}</b> | State Code: {prop.state_code}",
            styles["Normal"],
        )
    )
    elements.append(Spacer(1, 8))

    meta_data = [
        [
            "Invoice Number:",
            invoice.invoice_number,
            "Invoice Date:",
            invoice.issued_at.strftime("%Y-%m-%d %H:%M UTC"),
        ],
        [
            "Customer Name:",
            invoice.customer_name,
            "Customer GSTIN:",
            invoice.customer_gstin or "N/A",
        ],
        [
            "Place of Supply:",
            invoice.place_of_supply_state_code,
            "Status:",
            f"{invoice.status} / {invoice.payment_status}",
        ],
    ]
    meta_table = Table(meta_data, colWidths=[32 * mm, 58 * mm, 32 * mm, 58 * mm])
    meta_table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("BACKGROUND", (0, 0), (0, -1), colors.whitesmoke),
                ("BACKGROUND", (2, 0), (2, -1), colors.whitesmoke),
            ]
        )
    )
    elements.append(meta_table)
    elements.append(Spacer(1, 10))

    rows = [
        [
            "Description",
            "SAC/HSN",
            "Qty",
            "Unit",
            "Taxable",
            "CGST",
            "SGST/IGST",
            "Total",
        ]
    ]
    for item in invoice.items:
        sgst_or_igst = item.igst_amount if invoice.is_interstate else item.sgst_amount
        rows.append(
            [
                item.description[:40],
                item.sac_hsn_code,
                str(item.quantity),
                str(item.unit_price),
                str(item.taxable_amount),
                str(item.cgst_amount),
                str(sgst_or_igst),
                str(item.line_total),
            ]
        )

    item_table = Table(
        rows, colWidths=[48 * mm, 18 * mm, 14 * mm, 20 * mm, 22 * mm, 18 * mm, 20 * mm, 22 * mm]
    )
    item_table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("ALIGN", (2, 1), (-1, -1), "RIGHT"),
            ]
        )
    )
    elements.append(item_table)
    elements.append(Spacer(1, 10))

    summary = [
        ["Taxable Amount:", str(invoice.taxable_amount)],
        ["Discount:", str(invoice.discount_amount)],
        ["Service Charge:", str(invoice.service_charge_amount)],
        ["CGST:", str(invoice.cgst_total)],
        ["SGST:", str(invoice.sgst_total)],
        ["IGST:", str(invoice.igst_total)],
        ["Cess:", str(invoice.cess_total)],
        ["Grand Total:", str(invoice.grand_total)],
        ["Paid Amount:", str(invoice.paid_amount)],
        ["Balance Due:", str(invoice.balance_due)],
    ]
    sum_table = Table(summary, colWidths=[45 * mm, 35 * mm], hAlign="RIGHT")
    sum_table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                ("BACKGROUND", (0, 7), (-1, 7), colors.lightgrey),
            ]
        )
    )
    elements.append(sum_table)
    elements.append(Spacer(1, 16))
    elements.append(Paragraph("Authorized Signatory: __________________________", styles["Normal"]))

    doc.build(elements)
    return buffer.getvalue()


def export_kpi_csv(report: ExecutiveKpiReport) -> bytes:
    """Export executive KPI report as UTF-8 CSV."""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Section", "Metric", "Value"])
    for k, v in report.hotel.model_dump().items():
        writer.writerow(["Hotel", k, str(v)])
    for k, v in report.restaurant.model_dump(exclude={"best_selling_items"}).items():
        writer.writerow(["Restaurant", k, str(v)])
    for k, v in report.financial.model_dump(exclude={"payment_mode_breakdown"}).items():
        writer.writerow(["Financial", k, str(v)])
    for mode, amt in report.financial.payment_mode_breakdown.items():
        writer.writerow(["PaymentMode", mode, str(amt)])
    return output.getvalue().encode("utf-8")


def export_kpi_excel(report: ExecutiveKpiReport) -> bytes:
    """Export executive KPI report as an Excel (.xlsx) workbook."""
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = "Executive KPIs"
    ws.append(["Section", "Metric", "Value"])
    for k, v in report.hotel.model_dump().items():
        ws.append(["Hotel", k, str(v)])
    for k, v in report.restaurant.model_dump(exclude={"best_selling_items"}).items():
        ws.append(["Restaurant", k, str(v)])
    for k, v in report.financial.model_dump(exclude={"payment_mode_breakdown"}).items():
        ws.append(["Financial", k, str(v)])
    for mode, amt in report.financial.payment_mode_breakdown.items():
        ws.append(["PaymentMode", mode, str(amt)])

    ws_items = wb.create_sheet("Best Selling Items")
    ws_items.append(["Menu Item ID", "Name", "Quantity Sold", "Revenue"])
    for bsi in report.restaurant.best_selling_items:
        ws_items.append([bsi.menu_item_id, bsi.item_name, str(bsi.quantity_sold), str(bsi.revenue)])

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def export_kpi_pdf(report: ExecutiveKpiReport) -> bytes:
    """Export executive KPI summary report as PDF."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4)
    styles = getSampleStyleSheet()
    rows = [["Section", "Metric", "Value"]]
    for k, v in report.hotel.model_dump().items():
        rows.append(["Hotel", k, str(v)])
    for k, v in report.restaurant.model_dump(exclude={"best_selling_items"}).items():
        rows.append(["Restaurant", k, str(v)])
    for k, v in report.financial.model_dump(exclude={"payment_mode_breakdown"}).items():
        rows.append(["Financial", k, str(v)])

    table = Table(rows, colWidths=[35 * mm, 85 * mm, 45 * mm])
    table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
            ]
        )
    )
    doc.build(
        [
            Paragraph(
                f"Executive KPI Report ({report.date_from} to {report.date_to})",
                styles["Title"],
            ),
            Spacer(1, 10),
            table,
        ]
    )
    return buf.getvalue()
