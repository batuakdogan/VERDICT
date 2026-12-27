"""Local development only. Keep the database target inside Compose."""
import os

SECRET_KEY = os.environ["LOCAL_DJANGO_KEY"]
DEBUG = False
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "testserver"]
INSTALLED_APPS = ["workspaces", "documents", "reviews", "evaluations"]
ROOT_URLCONF = "config.urls"
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
]
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": "verdict",
        "HOST": "db",
        "USER": os.environ["PGUSER"],
        "PASSWORD": os.environ["PGPASSWORD"],
        "CONN_MAX_AGE": 0,
    }
}
USE_TZ = True
TIME_ZONE = "UTC"
GUEST_TTL_SECONDS = 7200
EMBEDDING_MODE = os.getenv("EMBEDDING_MODE", "mock")
EMBEDDING_DIMENSIONS = int(os.getenv("EMBEDDING_DIMENSIONS", "768"))
GEMINI_EMBEDDING_MODEL = os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-2")
DEFAULT_AUTO_FIELD = "django.db.models.AutoField"

REVIEW_LIVE = os.getenv("REVIEW_LIVE") == "true"
GEMINI_GENERATION_MODEL = os.getenv("GEMINI_GENERATION_MODEL", "gemini-3.1-flash-lite")
REVIEW_DAILY_CENTS = int(os.getenv("REVIEW_DAILY_CENTS", "60"))
REVIEW_MONTHLY_CENTS = int(os.getenv("REVIEW_MONTHLY_CENTS", "0"))
# Integer microdollars per million tokens. Zero means pricing is unconfirmed.
REVIEW_INPUT_RATE = int(os.getenv("REVIEW_INPUT_RATE", "0"))
REVIEW_OUTPUT_RATE = int(os.getenv("REVIEW_OUTPUT_RATE", "0"))
CSRF_TRUSTED_ORIGINS = ["http://127.0.0.1:3000", "http://localhost:3000"]
