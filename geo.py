import json
import math
import urllib.parse
import urllib.request
from decimal import Decimal

from django.conf import settings


def haversine_m(lat1, lon1, lat2, lon2):
    r = 6371000.0
    p1, p2 = math.radians(float(lat1)), math.radians(float(lat2))
    dp, dl = p2 - p1, math.radians(float(lon2) - float(lon1))
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _dms(values, ref):
    if not values or not ref:
        return None
    d, m, s = (float(v) for v in values)
    val = d + m / 60 + s / 3600
    return -val if str(ref).upper() in ("S", "W") else val


def extract_gps(fileobj):
    """Return (lat, lon) from image EXIF GPS metadata, or None when absent."""
    from PIL import Image
    try:
        fileobj.seek(0)
        img = Image.open(fileobj)
        gps = img.getexif().get_ifd(0x8825)
        fileobj.seek(0)
        if not gps:
            return None
        lat = _dms(gps.get(2), gps.get(1))
        lon = _dms(gps.get(4), gps.get(3))
        if lat is None or lon is None or not (-90 <= lat <= 90 and -180 <= lon <= 180):
            return None
        return Decimal(str(round(lat, 6))), Decimal(str(round(lon, 6)))
    except Exception:
        try:
            fileobj.seek(0)
        except Exception:
            pass
        return None


def reverse_geocode(lat, lon):
    """Readable address via OpenStreetMap Nominatim; empty string if unavailable."""
    if not settings.REVERSE_GEOCODE_ENABLED:
        return ""
    url = "https://nominatim.openstreetmap.org/reverse?" + urllib.parse.urlencode(
        {"format": "jsonv2", "lat": lat, "lon": lon, "zoom": 18})
    req = urllib.request.Request(url, headers={"User-Agent": settings.GEOCODER_USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=4) as resp:
            return json.loads(resp.read().decode("utf-8")).get("display_name", "")[:300]
    except Exception:
        return ""
