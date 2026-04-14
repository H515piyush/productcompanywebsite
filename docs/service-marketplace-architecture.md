# Multi-Vendor Real-Time Service Marketplace Architecture Blueprint

## 1) Complete Architecture Diagram

```mermaid
flowchart TB
    subgraph Clients
      CUST[Customer App\nNext.js PWA]
      VEND[Vendor App\nNext.js PWA]
      ADMIN[Admin Portal\nNext.js]
    end

    CUST --> CDN
    VEND --> CDN
    ADMIN --> CDN

    CDN[CloudFront/Cloud CDN + WAF] --> NGINX[API Gateway / Nginx Ingress]
    NGINX --> BFF[BFF/API Gateway Service\nNestJS]

    BFF --> AUTH[Auth Service\nJWT + OAuth + RBAC]
    BFF --> USER[User/Profile Service]
    BFF --> DISC[Discovery/Search Service]
    BFF --> BOOK[Booking Service]
    BFF --> RT[Realtime Gateway\nWebSocket]
    BFF --> PAY[Payment/Wallet Service]
    BFF --> REV[Review Service]
    BFF --> NOTIF[Notification Service]
    BFF --> ADMINSVC[Admin Service]
    BFF --> AI[AI/ML Service]

    subgraph Data
      PG[(PostgreSQL\nTransactional Data)]
      MONGO[(MongoDB\nChat + Logs)]
      REDIS[(Redis\nCache + PubSub)]
      S3[(Object Storage\nKYC docs/media)]
    end

    AUTH --> PG
    USER --> PG
    DISC --> PG
    BOOK --> PG
    PAY --> PG
    REV --> PG
    ADMINSVC --> PG
    RT --> REDIS
    DISC --> REDIS
    BOOK --> REDIS
    NOTIF --> REDIS
    RT --> MONGO
    NOTIF --> MONGO
    USER --> S3

    subgraph Async/Eventing
      KAFKA[Kafka / SNS+SQS]
      BULL[BullMQ Workers]
    end

    BOOK --> KAFKA
    PAY --> KAFKA
    AUTH --> KAFKA
    KAFKA --> NOTIF
    KAFKA --> AI
    KAFKA --> BULL

    BULL --> EMAIL[Email/SMS/Push Providers]
    PAY --> STRIPE[Stripe / Razorpay]
    RT --> MAPS[Google Maps/Mapbox]
```

## 2) Microservices Breakdown

### Core services
1. **API Gateway/BFF**: request aggregation, auth context propagation, rate limits.
2. **Auth Service**: email/password, OAuth (Google/Apple), refresh token rotation, device/session management.
3. **User Service**: customer/vendor profiles, addresses, preferences, KYC metadata.
4. **Discovery Service**: geospatial search, category browse, rankings, filters.
5. **Booking Service**: booking lifecycle + assignment + SLA timers.
6. **Realtime Gateway**: Socket.io/WebSocket channels (tracking, chat presence, status updates).
7. **Payment/Wallet Service**: capture, split, payouts, refunds, wallet ledger.
8. **Review Service**: ratings, review moderation, sentiment tags.
9. **Notification Service**: push, SMS, email templates, retry engine.
10. **Admin Service**: approvals, fraud queue, content moderation, reports.
11. **AI Service**: recommendation, fraud scoring, dynamic pricing suggestions.

### Event topics (example)
- `booking.requested`
- `booking.accepted`
- `booking.on_the_way`
- `booking.started`
- `booking.completed`
- `payment.captured`
- `wallet.withdrawal_requested`
- `review.created`
- `vendor.location.updated`
- `fraud.alert.raised`

## 3) Database Schema Design (PostgreSQL + MongoDB)

### PostgreSQL (Prisma-centric)

#### Core entities
- `users` (id, role, email, phone, password_hash, is_verified, oauth_provider, status)
- `sessions` (id, user_id, refresh_token_hash, device_info, expires_at, revoked_at)
- `customers` (user_id, full_name, avatar_url)
- `vendors` (user_id, business_name, kyc_status, onboarding_stage, is_online, rating_avg)
- `vendor_kyc_documents` (vendor_id, doc_type, file_url, review_status)
- `service_categories` (id, name, slug, parent_id)
- `services` (id, vendor_id, category_id, title, description, base_price, currency, duration_mins, is_active)
- `service_availability_slots` (service_id, day_of_week, start_time, end_time)
- `service_pricing_rules` (service_id, surge_multiplier, min_price, max_price, valid_from, valid_to)
- `bookings` (id, customer_id, vendor_id, service_id, status, scheduled_at, started_at, completed_at, address_id, quoted_price)
- `booking_status_events` (booking_id, status, created_by, created_at)
- `booking_tracking_points` (booking_id, lat, lng, recorded_at)
- `payments` (id, booking_id, provider, provider_payment_id, amount, fee, status)
- `wallet_accounts` (id, owner_user_id, owner_type, balance)
- `wallet_transactions` (wallet_id, type, amount, reference_type, reference_id)
- `withdrawal_requests` (vendor_id, amount, status, reviewed_by)
- `reviews` (booking_id, customer_id, vendor_id, rating, comment, sentiment_score)
- `notifications` (user_id, channel, template_key, status, payload_json)
- `admin_actions` (admin_user_id, action_type, target_type, target_id, metadata_json)
- `fraud_signals` (entity_type, entity_id, score, reason, status)

### MongoDB collections
- `chat_threads`
- `chat_messages`
- `socket_connection_logs`
- `audit_logs_raw`
- `notification_delivery_logs`

## 4) ER Diagram (high-level)

```mermaid
erDiagram
    USERS ||--o{ SESSIONS : has
    USERS ||--|| CUSTOMERS : can_be
    USERS ||--|| VENDORS : can_be
    VENDORS ||--o{ SERVICES : offers
    SERVICE_CATEGORIES ||--o{ SERVICES : groups
    SERVICES ||--o{ SERVICE_AVAILABILITY_SLOTS : schedules
    SERVICES ||--o{ SERVICE_PRICING_RULES : prices
    CUSTOMERS ||--o{ BOOKINGS : places
    VENDORS ||--o{ BOOKINGS : fulfills
    SERVICES ||--o{ BOOKINGS : booked_as
    BOOKINGS ||--o{ BOOKING_STATUS_EVENTS : timeline
    BOOKINGS ||--o{ BOOKING_TRACKING_POINTS : tracks
    BOOKINGS ||--o| PAYMENTS : paid_by
    USERS ||--o{ NOTIFICATIONS : receives
    VENDORS ||--o{ WITHDRAWAL_REQUESTS : requests
    BOOKINGS ||--o| REVIEWS : receives
```

## 5) Backend API Routes (v1)

### Auth
- `POST /api/v1/auth/register`
- `POST /api/v1/auth/login`
- `POST /api/v1/auth/oauth/google`
- `POST /api/v1/auth/oauth/apple`
- `POST /api/v1/auth/refresh`
- `POST /api/v1/auth/logout`
- `POST /api/v1/auth/verify-email`
- `POST /api/v1/auth/forgot-password`
- `POST /api/v1/auth/reset-password`

### Customer
- `GET /api/v1/discovery/vendors?lat=&lng=&category=&radius=&price_min=&price_max=&rating=`
- `GET /api/v1/vendors/:vendorId`
- `GET /api/v1/services/:serviceId`
- `POST /api/v1/bookings`
- `POST /api/v1/bookings/:id/schedule`
- `GET /api/v1/bookings/:id`
- `GET /api/v1/customers/me/bookings`
- `POST /api/v1/reviews`
- `GET /api/v1/customers/me/notifications`

### Vendor
- `POST /api/v1/vendors/onboarding/start`
- `POST /api/v1/vendors/onboarding/kyc-documents`
- `PATCH /api/v1/vendors/me/online-status`
- `GET /api/v1/vendors/me/dashboard`
- `POST /api/v1/services`
- `PATCH /api/v1/services/:id`
- `DELETE /api/v1/services/:id`
- `POST /api/v1/bookings/:id/accept`
- `POST /api/v1/bookings/:id/reject`
- `POST /api/v1/bookings/:id/status`
- `POST /api/v1/vendors/me/withdrawals`

### Admin
- `GET /api/v1/admin/vendors/pending`
- `POST /api/v1/admin/vendors/:vendorId/approve`
- `POST /api/v1/admin/vendors/:vendorId/reject`
- `GET /api/v1/admin/bookings/live`
- `GET /api/v1/admin/revenue/reports`
- `GET /api/v1/admin/fraud/alerts`
- `PATCH /api/v1/admin/content/reviews/:id/moderate`

### WebSocket namespaces
- `/ws/bookings` (status updates + live ETA)
- `/ws/tracking` (vendor GPS stream)
- `/ws/chat` (thread messaging)
- `/ws/notifications` (real-time inbox)

## 6) Frontend Page Structure (Next.js App Router)

```text
app/
  (public)/
    page.tsx                      # Landing + CTA
    discover/page.tsx             # Zomato-style listing + filters + map
    vendor/[id]/page.tsx          # Vendor profile + services + reviews
    auth/login/page.tsx
    auth/register/page.tsx
  (customer)/
    customer/dashboard/page.tsx
    customer/bookings/page.tsx
    customer/bookings/[id]/page.tsx # Uber-style tracking timeline + chat
    customer/wallet/page.tsx
    customer/settings/page.tsx
  (vendor)/
    vendor/onboarding/page.tsx
    vendor/dashboard/page.tsx
    vendor/services/page.tsx
    vendor/bookings/page.tsx
    vendor/bookings/[id]/page.tsx
    vendor/earnings/page.tsx
    vendor/wallet/page.tsx
  (admin)/
    admin/dashboard/page.tsx
    admin/vendors/page.tsx
    admin/bookings/page.tsx
    admin/fraud/page.tsx
    admin/reports/page.tsx
  components/
    map/
    chat/
    booking-status/
    ui/
  store/
    auth.ts
    booking.ts
    notifications.ts
```

### UI/UX patterns
- Mobile-first cards for discovery + sticky filter bar.
- Bottom-sheet booking flow (pickup/location/date-time/payment).
- Animated booking state stepper (`Requested -> Accepted -> On the Way -> Started -> Completed`).
- Dark/light mode with design tokens.
- Vendor dashboard with KPI widgets and time-series charts.

## 7) Security Best Practices

1. **JWT access token short TTL** (10–15 min) + rotating refresh tokens.
2. **Store refresh tokens hashed** in DB; revoke on suspicious sessions.
3. **RBAC + ABAC checks** at route and resource level.
4. **Password hashing** using bcrypt/argon2 with strong cost factor.
5. **MFA optional/required** for vendors/admin.
6. **Email + phone verification** before high-risk actions.
7. **API gateway rate limits** per IP/user/device + bot signatures.
8. **WAF + DDoS protection** + geo/risk rules.
9. **Input validation** with Zod/class-validator, centralized sanitization.
10. **SQL injection/XSS/CSRF protections** using secure headers and strict CSP.
11. **WebSocket auth handshake** with expiring signed tokens.
12. **Secrets management** via AWS Secrets Manager/GCP Secret Manager.
13. **Audit logging** for admin/funds/kyc actions, tamper-evident storage.
14. **PII encryption at rest and in transit** (AES-256 + TLS1.2+).
15. **Compliance readiness** for PCI-DSS (payments) and local KYC regulations.

## 8) DevOps Deployment Strategy (Production)

### Containerization + orchestration
- Package each service with Docker multi-stage build.
- Use Kubernetes (EKS/GKE) with:
  - HPA (CPU + custom queue lag metrics)
  - PodDisruptionBudgets
  - Separate node pools for API/worker/realtime
- Ingress via Nginx Ingress Controller + cert-manager TLS.

### Data tier
- PostgreSQL managed (RDS/Cloud SQL) with read replicas.
- MongoDB Atlas for chat/logs.
- Redis Cluster (ElastiCache/MemoryStore) for cache/pubsub.
- Backups: PITR + daily snapshots + cross-region copy.

### CI/CD
1. GitHub Actions/GitLab CI pipeline:
   - lint + unit tests + integration tests
   - container scan (Trivy)
   - SAST + dependency audit
   - build + push image
2. ArgoCD/Flux for GitOps deploy.
3. Progressive rollout (canary/blue-green).
4. Automated rollback on SLO breach.

### Observability
- OpenTelemetry tracing.
- Prometheus + Grafana dashboards.
- Loki/ELK structured logs.
- Sentry for FE/BE exception monitoring.
- SLOs: booking success rate, p95 latency, notification success, payment failure rate.

## 9) Scalable Production Setup (Capacity-ready)

### Multi-region plan
- Region A active, Region B warm standby.
- Global DNS failover.
- Event bus replication for critical topics.

### Caching strategy
- Vendor list/search queries cached with geo hash keys.
- Hot vendor profiles in Redis.
- CDN caching for static assets + image transformations.

### Queue strategy (BullMQ)
- Dedicated queues:
  - `notifications`
  - `kyc-verification`
  - `pricing-recompute`
  - `fraud-scoring`
  - `review-sentiment`
- Dead-letter queue + exponential backoff retry.

## 10) MVP Roadmap → Scale Roadmap

### Phase 1 (MVP: 10–12 weeks)
- Auth (JWT + OAuth + verification)
- Customer discovery + vendor profile
- Booking lifecycle + status updates
- Vendor onboarding + service CRUD
- Basic payments + commission
- Ratings/reviews
- Admin vendor approvals

### Phase 2 (Growth: +8–10 weeks)
- Live tracking map + chat system
- Wallet + withdrawals + refunds
- Push notifications + templating
- Advanced filters (distance, availability windows)
- Vendor analytics dashboard

### Phase 3 (Scale: +12 weeks)
- AI recommendations + dynamic pricing hints
- Fraud scoring + alert workflows
- Subscription plans + billing engine
- Multi-city config + policy engine
- BI warehouse + executive dashboards

### Phase 4 (Enterprise)
- Full multi-region active-active
- SLA tiers for enterprise vendors
- SOC2/ISO controls and evidence automation
- External partner APIs + webhook marketplace

## 11) Suggested Tech Stack Mapping

- **Frontend**: Next.js + TypeScript + Tailwind + Zustand + PWA.
- **Backend**: NestJS (modular monolith -> microservices extraction path).
- **Realtime**: Socket.io gateway + Redis adapter.
- **Data**: PostgreSQL + Prisma, MongoDB for chat/log streams.
- **Async**: BullMQ + Redis initially, Kafka when traffic/teams grow.
- **Payments**: Stripe (global) + Razorpay (India).
- **Infra**: Docker + Kubernetes + Nginx + CDN + GitOps CI/CD.

## 12) Delivery Notes

- Start with a **modular monolith** in NestJS using clean bounded contexts and domain events.
- Split high-load domains first (Realtime, Notifications, Payments) into microservices.
- Keep contracts stable through OpenAPI + versioned APIs + consumer contract tests.
