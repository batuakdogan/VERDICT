"""Reserve before provider I/O. Concurrent callers serialize on hashed counter keys."""
import hashlib
import hmac
from datetime import timedelta

from django.conf import settings
from django.db import connection, transaction
from django.utils import timezone

from .provider import ATTEMPTS, INPUT_LIMIT, OUTPUT_LIMIT, cost


class LimitExceeded(Exception):
    pass


def charge(key, units, ceiling, expires):
    digest = hmac.new(settings.SECRET_KEY.encode(), key.encode(), hashlib.sha256).hexdigest()
    if units > ceiling:
        raise LimitExceeded
    with connection.cursor() as cursor:
        cursor.execute("""
            INSERT INTO reviews_meter (key, used, expires_at) VALUES (%s, %s, %s)
            ON CONFLICT (key) DO UPDATE SET used = reviews_meter.used + EXCLUDED.used
            WHERE reviews_meter.used + EXCLUDED.used <= %s
            RETURNING used
        """, [digest, units, expires, ceiling])
        if not cursor.fetchone():
            raise LimitExceeded


def reserve(session, ip, playground, live):
    if not ip:
        raise LimitExceeded
    now = timezone.now()
    hour = now.replace(minute=0, second=0, microsecond=0)
    category = "custom" if playground else "sample"
    charge(f"{category}:{session.pk}", 1, 4 if playground else 20, session.expires_at)
    charge(f"{category}:{ip}:{hour}", 1, 10 if playground else 60, hour + timedelta(hours=1))
    if live:
        reserve_budget(ATTEMPTS * cost(INPUT_LIMIT, OUTPUT_LIMIT))


@transaction.atomic
def reserve_budget(micro_usd):
    hour = timezone.now().replace(minute=0, second=0, microsecond=0)
    next_month = (hour.replace(day=1, hour=0) + timedelta(days=32)).replace(day=1)
    tomorrow = hour.replace(hour=0) + timedelta(days=1)
    charge(f"daily:{tomorrow}", micro_usd, settings.REVIEW_DAILY_CENTS * 10000, tomorrow)
    charge(f"generation:{next_month}", micro_usd, settings.REVIEW_MONTHLY_CENTS * 10000, next_month)
