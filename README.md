# PRAJANIX — Unified Civic Tech Platform

Django 5 · DRF · PostgreSQL · Celery/Redis · TensorFlow/Keras · Leaflet/OpenStreetMap · Chart.js · Bootstrap 5 · PWA.

Seven roles (Citizen, Ration Card Holder, Admin, Officer, Commissioner, Delivery Agent, Ration Shop Owner), each with its own dashboard.
**No demo/fake data is inserted.** The only seeded rows are reference data created by migrations: complaint categories with default SLAs and badge definitions.

## 1. Quick start (Python 3.11.9 + PostgreSQL)

```bash
python3.11 -m venv .venv && source .venv/bin/activate     
pip install -r requirements.txt
cp .env.example .env            
```
Create the database (PostgreSQL 13+):
```bash
sudo -u postgres psql -c "CREATE DATABASE prajanix;"      # DB_USER / DB_PASSWORD must match .env
```
Set the schema up and start:
```bash
python manage.py migrate
python manage.py create_platform_admin --unique-id ADMIN001 --email you@example.com --name "Site Admin"
python manage.py runserver
```
Open http://localhost:8000 and sign in with **ADMIN001**.
No PostgreSQL yet? Set `USE_SQLITE=True` in `.env` for a trial run (PostgreSQL is the supported database).

## 2. First-use workflow (how real data enters)
1. Admin → **Users → Create official**: shop owner, officers, commissioner, delivery agents (they log in with their unique ID).
2. Admin → **Ration shops → Add shop** (link the owner; add GPS) and **Products** (name, price, bag visual).
3. Citizens self-register (mobile + email, OTP verified). Officer/Admin → **Ration cards → Register card**, then add household members.
4. Shop owner stocks **Inventory**. Citizens can now shop, get tokens, pay by UPI, choose delivery/pickup.
5. Admin → **SLA & wards** to tune SLA hours per category and upload ward GeoJSON.

## 3. Background jobs (Celery + Redis)
```bash
celery -A prajanix worker -l info
celery -A prajanix beat -l info
```
Beat runs: expire unpaid payments (every minute), SLA escalation check (5 min), token expiry (daily).
The site stays correct without Celery (payments also expire lazily on access). For cron instead of Celery: `python manage.py run_periodic`.

## 4. External services
| Service | Configure | Notes |
|---|---|---|
| UPI payments | `UPI_MERCHANT_VPA`, `PAYMENT_WEBHOOK_SECRET`, `PAYMENT_GATEWAY` | The QR encodes a standard `upi://pay` link with your merchant VPA and a unique reference (`tr`). Configure your gateway/PSP to POST a webhook to `/ration/payments/webhook/` with header `X-Signature` = HMAC-SHA256(raw body, `PAYMENT_WEBHOOK_SECRET`) and JSON `{event_id, reference, status: success|failed, amount, gateway_txn_id}`. Payments become *successful* **only** through this verified webhook. If your PSP signs differently, adapt `ration/payments.py::sign/process_webhook` (one place). |
| Sandbox test | `python manage.py simulate_payment_webhook <PAYMENT_REF>` | Sends a correctly signed webhook (refuses unless `PAYMENT_GATEWAY=sandbox`). |
| OTP e-mail | `EMAIL_*` | Console backend by default (OTP printed in server log). |
| OTP SMS | `SMS_BACKEND=dotted.path.to.func` | Callable `(mobile, message)`; default logs to console. Plug in your SMS provider. |
| Address lookup | `REVERSE_GEOCODE_ENABLED`, `GEOCODER_USER_AGENT` | OpenStreetMap Nominatim (respect its usage policy; self-host for volume). |
| Redis | `REDIS_URL`, `REDIS_CACHE` | Celery broker/result. Set `REDIS_CACHE=True` to also share login-lockout counters across workers (otherwise per-process memory cache is used). |

## 5. AI / ML (nothing is fabricated)
Dashboard: **AI models** (admin/officer/commissioner). Untrained models show **Not Trained**.
* **Complaint severity CNN** — needs a labelled dataset you provide:
  `python manage.py train_cnn /data/severity --epochs 20` with folders `low/`, `medium/`, `high/` (≥10 images each). Metrics (accuracy, macro precision/recall/F1, confusion matrix) are measured on a held-out 20% split and stored with the model version. New complaints are classified only after a model is trained; otherwise severity stays "Not classified".
* **Demand forecast LSTM** — trains from real paid-order history: `python manage.py train_forecast` (needs ≥45 days per product/shop). Produces 14-day forecasts, predicted stock-out dates and restock advice; reports MAE/RMSE (regression metrics).
* **Route optimiser** — nearest-neighbour + 2-opt heuristic on real coordinates. It is an algorithm, not a trained model, and is labelled as such.

## 6. Tests
```bash
python manage.py test core        # 73 tests, ~1 min (includes a tiny CNN training run)
python manage.py check
```
Tests use Django's isolated test database; no test data touches your real database. They cover registration/OTP/login, role permissions, complaints, EXIF GPS, duplicates, upvotes, SLA escalation, tokens, cart/orders/stock, webhook verification, QR expiry, delivery custody OTPs, elderly delivery, ML status, certificates, audit logs and offline sync.

## 7. Production deployment
* `DJANGO_DEBUG=False`, strong `DJANGO_SECRET_KEY`, real `DJANGO_ALLOWED_HOSTS` and `DJANGO_CSRF_TRUSTED_ORIGINS`; terminate TLS at your proxy (cookies/HSTS/SSL redirect switch on automatically).
* `python manage.py collectstatic --noinput`; run `gunicorn prajanix.wsgi:application`; static files are served by WhiteNoise. Serve `/media/` (uploaded photos) from nginx or object storage (Django only serves it in DEBUG).
* Run Celery worker + beat under systemd/supervisor; use managed PostgreSQL and Redis; back up the DB and `media/`.
* Set a real `SMS_BACKEND`, SMTP, and your PSP webhook (HTTPS URL).

## 8. Known limitations (read before go-live)
* Payment gateway: the webhook contract is generic HMAC-SHA256. Real PSP onboarding (e.g. signature header names, refunds for late payments) must be wired by you; late payments after QR expiry are flagged for manual refund (audit-logged), not auto-refunded.
* Offline mode queues **complaint text/location and token requests** (AES-GCM encrypted in IndexedDB). Photos cannot be queued offline. Browser storage cannot be made fully tamper-proof on a compromised device.
* The CNN/LSTM need your real data to train; accuracy depends entirely on that data.
* Ward boundaries are display-only (not auto-assigned to complaints).
* Leaflet/Bootstrap/Chart.js/fonts load from public CDNs; for air-gapped use, vendor them into `static/`.
* Certificates carry no government logos or authorisation and say so.
* Developed and tested on Python 3.12 + PostgreSQL 16 in the build sandbox; dependencies are pinned to ranges that support 3.11.
