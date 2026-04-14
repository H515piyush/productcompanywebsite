import json
from functools import wraps

from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from .auth_utils import generate_token, verify_token
from .models import Booking, BookingStatus, Service, ServiceCategory, UserProfile, UserRole, VendorProfile


def _json_body(request):
    if not request.body:
        return {}
    return json.loads(request.body.decode())


def require_auth(allowed_roles=None):
    allowed_roles = allowed_roles or []

    def decorator(view_fn):
        @wraps(view_fn)
        def wrapper(request, *args, **kwargs):
            auth_header = request.headers.get("Authorization", "")
            if not auth_header.startswith("Bearer "):
                return JsonResponse({"error": "Missing bearer token"}, status=401)

            token = auth_header.replace("Bearer ", "", 1)
            try:
                payload = verify_token(token)
                user = User.objects.get(id=payload["sub"])
            except (ValueError, User.DoesNotExist):
                return JsonResponse({"error": "Invalid token"}, status=401)

            request.auth_user = user
            request.auth_role = payload.get("role")
            if allowed_roles and request.auth_role not in allowed_roles:
                return JsonResponse({"error": "Forbidden"}, status=403)
            return view_fn(request, *args, **kwargs)

        return wrapper

    return decorator


@csrf_exempt
@require_http_methods(["POST"])
def register(request):
    body = _json_body(request)
    username = body.get("username")
    email = body.get("email")
    password = body.get("password")
    role = body.get("role", UserRole.CUSTOMER)

    if not username or not email or not password:
        return JsonResponse({"error": "username, email and password are required"}, status=400)
    if role not in UserRole.values:
        return JsonResponse({"error": "invalid role"}, status=400)
    if User.objects.filter(username=username).exists():
        return JsonResponse({"error": "username already exists"}, status=409)

    user = User.objects.create_user(username=username, email=email, password=password)
    UserProfile.objects.create(user=user, role=role)

    if role == UserRole.VENDOR:
        VendorProfile.objects.create(user=user, business_name=body.get("business_name", username))

    token = generate_token(user_id=user.id, role=role)
    return JsonResponse({"token": token, "user_id": user.id, "role": role}, status=201)


@csrf_exempt
@require_http_methods(["POST"])
def login(request):
    body = _json_body(request)
    user = authenticate(username=body.get("username"), password=body.get("password"))
    if not user:
        return JsonResponse({"error": "invalid credentials"}, status=401)

    profile = user.marketplace_profile
    token = generate_token(user_id=user.id, role=profile.role)
    return JsonResponse({"token": token, "user_id": user.id, "role": profile.role})


@require_http_methods(["GET"])
@require_auth()
def me(request):
    profile = request.auth_user.marketplace_profile
    return JsonResponse(
        {
            "user_id": request.auth_user.id,
            "username": request.auth_user.username,
            "email": request.auth_user.email,
            "role": profile.role,
            "email_verified": profile.is_email_verified,
        }
    )


@require_http_methods(["GET"])
def discover_services(request):
    qs = Service.objects.select_related("vendor", "category", "vendor__user").filter(is_active=True)

    category = request.GET.get("category")
    min_price = request.GET.get("price_min")
    max_price = request.GET.get("price_max")
    vendor_online = request.GET.get("vendor_online")

    if category:
        qs = qs.filter(category__name__icontains=category)
    if min_price:
        qs = qs.filter(base_price__gte=min_price)
    if max_price:
        qs = qs.filter(base_price__lte=max_price)
    if vendor_online == "true":
        qs = qs.filter(vendor__is_online=True)

    data = [
        {
            "service_id": service.id,
            "title": service.title,
            "category": service.category.name,
            "price": float(service.base_price),
            "vendor_id": service.vendor.id,
            "vendor_name": service.vendor.business_name,
            "vendor_rating": service.vendor.avg_rating,
            "vendor_online": service.vendor.is_online,
        }
        for service in qs[:100]
    ]
    return JsonResponse({"results": data})


@csrf_exempt
@require_http_methods(["POST"])
@require_auth([UserRole.CUSTOMER])
def create_booking(request):
    body = _json_body(request)
    service_id = body.get("service_id")
    if not service_id:
        return JsonResponse({"error": "service_id is required"}, status=400)

    try:
        service = Service.objects.select_related("vendor").get(id=service_id, is_active=True)
    except Service.DoesNotExist:
        return JsonResponse({"error": "service not found"}, status=404)

    scheduled_for = body.get("scheduled_for")
    scheduled_dt = timezone.datetime.fromisoformat(scheduled_for) if scheduled_for else None

    booking = Booking.objects.create(
        customer=request.auth_user,
        vendor=service.vendor,
        service=service,
        scheduled_for=scheduled_dt,
        customer_notes=body.get("notes", ""),
        customer_lat=body.get("lat"),
        customer_lng=body.get("lng"),
    )
    return JsonResponse({"booking_id": booking.id, "status": booking.status}, status=201)


@require_http_methods(["GET"])
@require_auth()
def booking_detail(request, booking_id):
    try:
        booking = Booking.objects.select_related("service", "vendor", "vendor__user", "customer").get(id=booking_id)
    except Booking.DoesNotExist:
        return JsonResponse({"error": "booking not found"}, status=404)

    if request.auth_role == UserRole.CUSTOMER and booking.customer_id != request.auth_user.id:
        return JsonResponse({"error": "Forbidden"}, status=403)
    if request.auth_role == UserRole.VENDOR and booking.vendor.user_id != request.auth_user.id:
        return JsonResponse({"error": "Forbidden"}, status=403)

    return JsonResponse(
        {
            "booking_id": booking.id,
            "status": booking.status,
            "service": booking.service.title,
            "vendor": booking.vendor.business_name,
            "customer": booking.customer.username,
            "scheduled_for": booking.scheduled_for.isoformat() if booking.scheduled_for else None,
            "created_at": booking.created_at.isoformat(),
        }
    )


@csrf_exempt
@require_http_methods(["POST"])
@require_auth([UserRole.VENDOR])
def set_booking_status(request, booking_id):
    body = _json_body(request)
    new_status = body.get("status")
    if new_status not in BookingStatus.values:
        return JsonResponse({"error": "invalid status"}, status=400)

    try:
        vendor_profile = request.auth_user.vendor_profile
        booking = Booking.objects.get(id=booking_id, vendor=vendor_profile)
    except (VendorProfile.DoesNotExist, Booking.DoesNotExist):
        return JsonResponse({"error": "booking not found"}, status=404)

    booking.status = new_status
    booking.save(update_fields=["status", "updated_at"])
    return JsonResponse({"booking_id": booking.id, "status": booking.status})


@csrf_exempt
@require_http_methods(["POST"])
@require_auth([UserRole.VENDOR])
def create_service(request):
    body = _json_body(request)
    category_name = body.get("category")
    title = body.get("title")
    price = body.get("base_price")

    if not category_name or not title or price is None:
        return JsonResponse({"error": "category, title, base_price are required"}, status=400)

    category, _ = ServiceCategory.objects.get_or_create(name=category_name)
    vendor_profile = request.auth_user.vendor_profile
    service = Service.objects.create(
        vendor=vendor_profile,
        category=category,
        title=title,
        description=body.get("description", ""),
        base_price=price,
    )
    return JsonResponse({"service_id": service.id, "title": service.title}, status=201)


@require_http_methods(["GET"])
@require_auth([UserRole.VENDOR])
def list_vendor_services(request):
    vendor_profile = request.auth_user.vendor_profile
    services = Service.objects.filter(vendor=vendor_profile).order_by("-created_at")
    data = [
        {
            "id": item.id,
            "title": item.title,
            "category": item.category.name,
            "base_price": float(item.base_price),
            "is_active": item.is_active,
        }
        for item in services
    ]
    return JsonResponse({"services": data})
