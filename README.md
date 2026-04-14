# Service Marketplace API (Django MVP)

This repository now contains a working backend MVP for a multi-vendor service marketplace with:

- JWT-style bearer authentication (HMAC signed tokens)
- Role-based access control (Customer/Vendor/Admin)
- Vendor service creation and listing
- Customer booking creation
- Vendor booking status updates
- Marketplace discovery endpoint with basic filters

## Project Structure

- `companywebsite/companywebsite/` → Django project settings/urls
- `companywebsite/marketplace/` → Marketplace app (`models.py`, `views.py`, `urls.py`, `auth_utils.py`)

## Quick Start

```bash
cd companywebsite
python manage.py migrate
python manage.py runserver
```

Base URL: `http://127.0.0.1:8000/api/v1`

## Implemented API Endpoints

### Auth
- `POST /auth/register`
- `POST /auth/login`
- `GET /auth/me`

### Services
- `GET /services/discover`
- `POST /vendor/services` (vendor only)
- `GET /vendor/services/list` (vendor only)

### Bookings
- `POST /bookings` (customer only)
- `GET /bookings/<booking_id>` (owner/customer/vendor/admin)
- `POST /bookings/<booking_id>/status` (vendor only)

## Example: Register Vendor

```bash
curl -X POST http://127.0.0.1:8000/api/v1/auth/register \
  -H 'Content-Type: application/json' \
  -d '{
    "username": "vendor1",
    "email": "vendor1@example.com",
    "password": "StrongPass123",
    "role": "VENDOR",
    "business_name": "QuickFix Services"
  }'
```

## Next Steps for Production

- Replace custom token utility with battle-tested JWT/OAuth stack
- Add refresh-token store and token revocation list
- Add PostgreSQL, Redis, and async workers
- Add WebSocket server for live tracking/chat
- Add payment gateway and wallet ledgering
