import io
import qrcode
from django.conf import settings
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from complaints.models import Complaint
from .helpers import audit
from .models import Certificate


class NotEligible(Exception):
    pass


def issue(user, cert_type, request=None):
    if cert_type == Certificate.Type.CIVIC:
        n = Complaint.objects.filter(citizen=user).exclude(status__in=["submitted", "rejected", "merged"]).count()
        need = settings.CERTIFICATE_MIN_VERIFIED_COMPLAINTS
        if n < need:
            raise NotEligible(f"You need {need} officer-verified complaints (you have {n}).")
        details = {"verified_complaints": n}
    elif cert_type == Certificate.Type.ELDERLY:
        card = getattr(user, "ration_card", None)
        el = card.elderly_eligibility() if card else None
        if not el or not el["eligible"]:
            raise NotEligible(el["reason"] if el else "No ration card is linked to your account.")
        details = {"ration_card": card.card_number, "reason": el["reason"]}
    else:
        raise NotEligible("Unknown certificate type.")
    existing = Certificate.objects.filter(user=user, cert_type=cert_type, revoked=False).first()
    if existing and cert_type == Certificate.Type.ELDERLY:
        existing.details = details
        existing.save(update_fields=["details"])
        return existing
    cert = Certificate.objects.create(certificate_id=Certificate.new_id(), user=user, cert_type=cert_type, details=details)
    audit(user, "certificate.issue", cert, request=request)
    return cert


def pdf_bytes(cert):
    buf = io.BytesIO()
    w, h = landscape(A4)
    c = canvas.Canvas(buf, pagesize=(w, h))
    c.setFillColor(colors.HexColor("#F4F6FC")); c.rect(0, 0, w, h, fill=1, stroke=0)
    c.setStrokeColor(colors.HexColor("#2B50E6")); c.setLineWidth(4); c.rect(10 * mm, 10 * mm, w - 20 * mm, h - 20 * mm)
    c.setStrokeColor(colors.HexColor("#7C3AED")); c.setLineWidth(1); c.rect(14 * mm, 14 * mm, w - 28 * mm, h - 28 * mm)
    c.setFillColor(colors.HexColor("#2B50E6")); c.circle(w / 2, h - 36 * mm, 10 * mm, fill=1, stroke=0)
    c.setFillColor(colors.white); c.setFont("Helvetica-Bold", 16); c.drawCentredString(w / 2, h - 39 * mm, "P")
    c.setFillColor(colors.HexColor("#1B2559")); c.setFont("Helvetica-Bold", 30)
    c.drawCentredString(w / 2, h - 62 * mm, "Certificate")
    c.setFont("Helvetica", 13); c.drawCentredString(w / 2, h - 72 * mm, cert.get_cert_type_display())
    c.setFont("Helvetica", 12); c.drawCentredString(w / 2, h - 92 * mm, "This is to certify that")
    c.setFont("Helvetica-Bold", 26); c.setFillColor(colors.HexColor("#7C3AED"))
    c.drawCentredString(w / 2, h - 106 * mm, cert.user.display_name)
    c.setFillColor(colors.HexColor("#1B2559")); c.setFont("Helvetica", 12)
    if cert.cert_type == "civic_contributor":
        txt = f"has contributed {cert.details.get('verified_complaints', 0)} officer-verified civic reports on the PRAJANIX platform."
        c.drawCentredString(w / 2, h - 118 * mm, txt)
    else:
        c.drawCentredString(w / 2, h - 118 * mm, f"is eligible for free home delivery on ration card {cert.details.get('ration_card', '')}.")
        c.setFont("Helvetica", 9); c.drawCentredString(w / 2, h - 125 * mm, cert.details.get("reason", "")[:120])
    c.setFont("Helvetica", 10)
    c.drawString(25 * mm, 32 * mm, f"Certificate ID: {cert.certificate_id}")
    c.drawString(25 * mm, 26 * mm, f"Issued: {cert.issued_at:%d %B %Y}")
    c.setFont("Helvetica-Oblique", 8); c.setFillColor(colors.grey)
    c.drawString(25 * mm, 19 * mm, "Issued by the PRAJANIX platform. Not a government-issued document; verify authenticity using the QR code.")
    url = f"{settings.PUBLIC_BASE_URL.rstrip('/')}/verify/{cert.certificate_id}/"
    img = qrcode.make(url, box_size=6, border=1)
    b = io.BytesIO(); img.save(b, format="PNG"); b.seek(0)
    c.drawImage(ImageReader(b), w - 55 * mm, 18 * mm, 32 * mm, 32 * mm)
    c.showPage(); c.save()
    return buf.getvalue()
