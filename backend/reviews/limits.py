"""Reserve before provider I/O. Concurrent callers serialize on hashed counter keys."""
import uuid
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
        return reserve_budget(ATTEMPTS * cost(INPUT_LIMIT, OUTPUT_LIMIT))


@transaction.atomic
def reserve_budget(micro_usd):
    hour = timezone.now().replace(minute=0, second=0, microsecond=0)
    next_month = (hour.replace(day=1, hour=0) + timedelta(days=32)).replace(day=1)
    tomorrow = hour.replace(hour=0) + timedelta(days=1)
    charge(f"daily:{tomorrow}", micro_usd, settings.REVIEW_DAILY_CENTS * 10000, tomorrow)
    charge(f"generation:{next_month}", micro_usd, settings.REVIEW_MONTHLY_CENTS * 10000, next_month)

    return (uuid.uuid4().hex, tomorrow, next_month, micro_usd)


@transaction.atomic
def reconcile(ticket, stats, index=0):
    """Settle one successful generation once against its original UTC buckets."""
    ident, tomorrow, month, maximum = ticket
    unit = ATTEMPTS * cost(INPUT_LIMIT, OUTPUT_LIMIT)
    inputs, outputs = stats.get("input_tokens"), stats.get("output_tokens")
    if (stats.get("attempts") != 1 or stats.get("error")
            or type(inputs) is not int or type(outputs) is not int
            or not 0 < inputs <= INPUT_LIMIT or not 0 < outputs <= OUTPUT_LIMIT
            or index < 0 or (index + 1) * unit > maximum):
        return 0
    actual = cost(inputs, outputs)
    if not actual or stats.get("estimated_micro_usd") != actual:
        return 0
    refund = unit - actual
    with connection.cursor() as cursor:
        # Claim the settlement before updating either meter. Concurrent repeats wait here.
        key = hashlib.sha256(f"settle:{ident}:{index}".encode()).hexdigest()
        cursor.execute("""INSERT INTO reviews_meter (key, used, expires_at) VALUES (%s,0,%s)
                          ON CONFLICT DO NOTHING RETURNING key""", [key, month])
        if not cursor.fetchone():
            return 0
        for bucket, expiry in [(f"daily:{tomorrow}", tomorrow), (f"generation:{month}", month)]:
            if expiry <= timezone.now():
                continue
            digest = hmac.new(settings.SECRET_KEY.encode(), bucket.encode(), hashlib.sha256).hexdigest()
            cursor.execute("""UPDATE reviews_meter SET used = used - %s
                              WHERE key = %s AND used >= %s""", [refund, digest, refund])
            if cursor.rowcount != 1:
                raise RuntimeError("Missing reservation")
    return refund
