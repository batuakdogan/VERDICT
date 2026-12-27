from django.conf import settings
from django.db import connection, transaction
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST

from .sessions import create_guest, resolve_guest

COOKIE = "verdict_guest"


@require_GET
def health(request):
    with connection.cursor() as cursor:
        cursor.execute("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
        version = cursor.fetchone()
    if not version:
        return JsonResponse({"status": "unavailable"}, status=503)
    return JsonResponse({"status": "ok", "pgvector": version[0]})


def details(session):
    return {"workspace_id": str(session.workspace.id), "expires_at": session.expires_at}


@never_cache
@require_POST
@transaction.atomic
def start(request):
    current = resolve_guest(request.COOKIES.get(COOKIE, ""))
    if current:
        return JsonResponse(details(current))
    token, session = create_guest()
    response = JsonResponse(details(session), status=201)
    response.set_cookie(
        COOKIE, token, max_age=settings.GUEST_TTL_SECONDS,
        httponly=True, samesite="Strict", secure=request.is_secure(),
    )
    return response


@never_cache
@ensure_csrf_cookie
@require_GET
@transaction.atomic
def current(request):
    session = resolve_guest(request.COOKIES.get(COOKIE, ""))
    if not session:
        return JsonResponse({"error": "no_active_session"}, status=401)
    return JsonResponse(details(session))


@never_cache
@require_POST
def reset(request):
    response = JsonResponse({"status": "signed_out"})
    response.delete_cookie(COOKIE, samesite="Strict")
    return response
