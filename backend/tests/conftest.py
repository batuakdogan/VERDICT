import pytest
from django.db import connection


@pytest.fixture
def runtime():
    # Use the same restricted role as the server, including between transactions.
    with connection.cursor() as cursor:
        cursor.execute("SET ROLE verdict_app")
    try:
        yield
    finally:
        with connection.cursor() as cursor:
            cursor.execute("RESET ROLE")
