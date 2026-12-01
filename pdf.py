import io

from reportlab.lib import colors
from reportlab.lib.pagesizes import A5
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas


def receipt_pdf_bytes(order, payment):
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A5)
    w, h = A5
    c.setFillColor(colors.HexColor("#2B50E6"))
    c.rect(0, h - 28 * mm, w, 28 * mm, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 18)
    c.drawString(12 * mm, h - 14 * mm, "PRAJANIX")
    c.setFont("Helvetica", 9)
    c.drawString(12 * mm, h - 21 * mm, "Payment receipt")
    c.setFillColor(colors.black)
    y = h - 40 * mm
    rows = [("Receipt no.", payment.receipt_number), ("Order", order.order_number), ("Shop", order.shop.name),
            ("Paid at", payment.paid_at.strftime("%d %b %Y %H:%M") if payment.paid_at else "-"),
            ("Gateway ref.", payment.gateway_txn_id or "-"), ("Fulfilment", order.get_fulfilment_display())]
    for k, v in rows:
        c.setFont("Helvetica-Bold", 9); c.drawString(12 * mm, y, k)
        c.setFont("Helvetica", 9); c.drawString(45 * mm, y, str(v)); y -= 6 * mm
    y -= 3 * mm
    c.setFont("Helvetica-Bold", 9)
    c.drawString(12 * mm, y, "Item"); c.drawString(75 * mm, y, "Qty"); c.drawRightString(w - 12 * mm, y, "Amount")
    y -= 5 * mm
    c.setFont("Helvetica", 9)
    for it in order.items.select_related("product"):
        c.drawString(12 * mm, y, it.product.name[:32]); c.drawString(75 * mm, y, f"{it.quantity} {it.product.unit}")
        c.drawRightString(w - 12 * mm, y, f"Rs {it.line_total}"); y -= 5 * mm
    y -= 2 * mm
    c.drawString(12 * mm, y, "Delivery fee" + (" (waived)" if order.delivery_fee_waived else ""))
    c.drawRightString(w - 12 * mm, y, f"Rs {order.delivery_fee}"); y -= 7 * mm
    c.setFont("Helvetica-Bold", 11)
    c.drawString(12 * mm, y, "Total paid"); c.drawRightString(w - 12 * mm, y, f"Rs {order.total}")
    c.setFont("Helvetica-Oblique", 7)
    c.setFillColor(colors.grey)
    c.drawString(12 * mm, 10 * mm, "System-generated receipt. Verified via signed payment-gateway confirmation.")
    c.showPage()
    c.save()
    return buf.getvalue()
