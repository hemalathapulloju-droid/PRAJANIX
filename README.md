# PRAJANIX — Unified Civic Tech Platform

Django 5 · DRF · PostgreSQL · Celery/Redis · TensorFlow/Keras · Leaflet/OpenStreetMap · Chart.js · Bootstrap 5 · PWA.

Seven roles (Citizen, Ration Card Holder, Admin, Officer, Commissioner, Delivery Agent, Ration Shop Owner), each with its own dashboard.
The only seeded rows are reference data created by migrations: complaint categories with default SLAs and badge definitions.
L 16 in the build sandbox; dependencies are pinned to ranges that support 3.11.
# 🚀 PRAJANIX – AI-Powered Unified Civic & Ration Management Platform

\<p align="center">   \<strong>Smart Governance • Intelligent Ration Management • AI-Driven Public Services\</strong> \</p>

\<p align="center">   \<img src="[https://img.shields.io/badge/Python-3.11+-blue?logo=python](https://img.shields.io/badge/Python-3.11+-blue?logo=python)" />   \<img src="[https://img.shields.io/badge/Django-5.0-green?logo=django](https://img.shields.io/badge/Django-5.0-green?logo=django)" />   \<img src="[https://img.shields.io/badge/DRF-REST%20API-red](https://img.shields.io/badge/DRF-REST%20API-red)" />   \<img src="[https://img.shields.io/badge/PostgreSQL-Database-blue?logo=postgresql](https://img.shields.io/badge/PostgreSQL-Database-blue?logo=postgresql)" />   \<img src="[https://img.shields.io/badge/TensorFlow-AI%2FML-orange?logo=tensorflow](https://img.shields.io/badge/TensorFlow-AI%2FML-orange?logo=tensorflow)" />   \<img src="[https://img.shields.io/badge/Redis-Background%20Jobs-red?logo=redis](https://img.shields.io/badge/Redis-Background%20Jobs-red?logo=redis)" />   \<img src="[https://img.shields.io/badge/License-MIT-yellow.svg](https://img.shields.io/badge/License-MIT-yellow.svg)" /> \</p>

---

## 📌 About the Project

**PRAJANIX** is an AI-powered unified civic and ration management platform designed to improve public service delivery through digital governance, automation, geospatial technology, and intelligent data processing.

The platform brings citizens, ration card holders, government officials, commissioners, delivery agents, and ration shop owners together in one centralized ecosystem.

It simplifies civic complaint resolution, ration distribution, inventory management, digital payments, delivery tracking, and administrative monitoring through seven dedicated role-based dashboards.

## ✨ Key Features

### 🏛️ Multi-Role Management

- Seven dedicated dashboards with role-based access control.
- Citizen and ration card holder registration.
- Administrator and government official management.
- Dedicated delivery agent and ration shop owner workflows.

### 📢 Smart Complaint Management

- Online civic complaint registration.
- GPS-based complaint location tracking.
- Image-based complaint submissions.
- Duplicate complaint detection and upvoting.
- Configurable Service Level Agreements (SLAs).
- Automated complaint escalation.
- Complaint history and audit logging.

### 🛒 Digital Ration Management

- Ration card and household management.
- Ration shop and product administration.
- Inventory and stock monitoring.
- Shopping cart and order management.
- Token generation and expiry.
- Home delivery and store pickup.
- OTP-based delivery verification.

### 💳 Secure Payment Integration

- UPI QR-based payment initiation.
- Unique transaction references.
- HMAC-SHA256 webhook verification.
- Verified payment status processing.
- Payment expiry and audit logging.

### 🤖 AI & Machine Learning

| Model / Algorithm         | Purpose                           |
| ------------------------- | --------------------------------- |
| CNN                       | Complaint severity classification |
| LSTM                      | 14-day ration demand forecasting  |
| Nearest Neighbour + 2-opt | Delivery route optimisation       |

**CNN – Complaint Severity Classification**

- Classifies complaints into Low, Medium, and High severity.
- Uses labelled image datasets.
- Evaluates accuracy, precision, recall, F1-score, and confusion matrix.

**LSTM – Demand Forecasting**

- Learns from actual paid-order history.
- Predicts future product demand.
- Estimates stock-out dates.
- Provides inventory replenishment recommendations.
- Evaluates performance using MAE and RMSE.

> Note: CNN and LSTM models require sufficient real training data. Untrained models are marked as "Not Trained" and do not generate fabricated predictions. Route optimisation is an algorithm, not a trained ML model.

### 🗺️ Geospatial Services

- Leaflet map integration.
- OpenStreetMap support.
- GPS-based location capture.
- Ward boundary visualisation using GeoJSON.
- Location-aware complaint and delivery information.

### ⚙️ Background Processing

- Celery task execution.
- Redis message broker and result backend.
- Automatic unpaid payment expiry checks.
- Periodic SLA escalation monitoring.
- Scheduled ration token expiry.

### 🔐 Security & Offline Support

- OTP-based authentication.
- Role-based permissions.
- Secure payment webhook verification.
- AES-GCM encrypted offline request storage.
- Offline complaint and token request queuing.
- Audit logging and login lockout support.

---

## 🧰 Tech Stack

| Technology              | Usage                                |
| ----------------------- | ------------------------------------ |
| Python 3.11+            | Core programming                     |
| Django 5                | Backend framework                    |
| Django REST Framework   | REST API development                 |
| PostgreSQL              | Relational database                  |
| Celery                  | Background task processing           |
| Redis                   | Task broker and cache                |
| TensorFlow / Keras      | AI and ML                            |
| Leaflet / OpenStreetMap | Maps and geolocation                 |
| Chart.js                | Data visualisation                   |
| Bootstrap 5             | Responsive UI                        |
| PWA                     | Offline-first application experience |

---

## 🏗️ System Architecture

```text
                   PRAJANIX
                       |
           +-----------+-----------+
           |           |           |
        Citizens    Officials   Shop Owners
           |           |           |
           +-----------+-----------+
                       |
                Django Backend
                       |
             Django REST Framework
                       |
          +------------+------------+
          |            |            |
      PostgreSQL     Celery        Redis
       Database      Worker       Broker
                       |
                 AI / ML Modules
                       |
             +---------+---------+
             |         |         |
            CNN       LSTM    Route Optimiser
          Severity   Demand    Delivery Route
        Classification Forecast  Optimisation
```

---

## 📂 Project Setup

### Prerequisites

- Python 3.11+
- PostgreSQL 13+
- Redis
- Git

### 1. Clone the Repository

```bash
git clone <YOUR_REPOSITORY_URL>
cd prajanix
```

### 2. Create Virtual Environment

```bash
python3.11 -m venv .venv
```

Activate it:

**Linux / macOS**

```bash
source .venv/bin/activate
```

**Windows**

```bash
.venv\Scripts\activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment

```bash
cp .env.example .env
```

Update the database credentials and other environment variables in `.env`.

### 5. Create PostgreSQL Database

```sql
CREATE DATABASE prajanix;
```

### 6. Apply Migrations

```bash
python manage.py migrate
```

### 7. Create Administrator

```bash
python manage.py create_platform_admin \
  --unique-id ADMIN001 \
  --email admin@example.com \
  --name "Site Admin"
```

### 8. Run the Application

```bash
python manage.py runserver
```

Open [**http://localhost:8000**](http://localhost:8000) in your browser.

---

## ⚡ Running Celery

Start the Celery worker:

```bash
celery -A prajanix worker -l info
```

Start Celery Beat:

```bash
celery -A prajanix beat -l info
```

Ensure Redis is running and configured in your environment.

---

## 🧠 Training AI Models

### Train CNN

Prepare the dataset:

```text
severity/
├── low/
├── medium/
└── high/
```

Run:

```bash
python manage.py train_cnn /data/severity --epochs 20
```

### Train LSTM

```bash
python manage.py train_forecast
```

The forecasting pipeline requires at least 45 days of eligible paid-order history per product and shop.

---

## 🧪 Testing

Run the automated test suite:

```bash
python manage.py test core
```

Run Django system checks:

```bash
python manage.py check
```

The test suite covers authentication, permissions, complaints, GPS data, duplicate detection, SLA escalation, inventory, payments, delivery verification, AI model status, audit logs, and offline synchronisation.

---

## 🗄️ Database & Initial Data

PRAJANIX does not insert fabricated demonstration records.

Only predefined reference data is seeded through migrations:

- Complaint categories with default SLA configurations.
- Badge definitions.

All actual platform data is created through registration, administrator workflows, ration shop setup, inventory management, and user transactions.

---

## 🚀 Production Deployment

Production configuration includes:

- `DJANGO_DEBUG=False`
- Strong Django secret key.
- Production PostgreSQL database.
- Managed Redis service.
- Gunicorn application server.
- WhiteNoise static file handling.
- HTTPS and secure cookies.
- Celery worker and Beat supervision.
- Production email, SMS, and payment gateway configuration.

---

## ⚠️ Known Limitations

- AI model performance depends on the quality and quantity of real training data.
- Live UPI processing requires payment provider integration.
- Late payments after QR expiry require manual refund handling.
- Offline mode currently supports complaint text/location and token requests, not photographs.
- Ward boundaries are visualised but are not automatically assigned to complaints.
- Generated certificates do not represent official government 

## 🌟 Project Highlights

- Seven role-based dashboards.
- End-to-end civic complaint management.
- Digital ration distribution workflows.
- AI-powered complaint classification and demand forecasting pipelines.
- Geospatial services and route optimisation.
- Secure payment verification.
- Background task automation.
- Offline-first functionality.
- Automated test coverage.

---

## 👩‍💻 Author

**Hemalatha Pulloju**

Computer Science & Engineering – Artificial Intelligence and Machine Learning

🔗 **GitHub:** [hemalathapulloju-droid](https://github.com/hemalathapulloju-droid)

---

\<p align="center">
&#x20; \<strong> PRAJANIX – Technology for Smarter Governance and Better Public Services. \</strong>
\</p>
