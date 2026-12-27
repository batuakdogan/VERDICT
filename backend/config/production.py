from ipaddress import ip_address

from django.http import HttpResponseBadRequest
from django.core.wsgi import get_wsgi_application


class Edge:
    """Only the frontend service account can invoke this Cloud Run service."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        try:
            request.META["REMOTE_ADDR"] = str(ip_address(request.headers.get("X-Verdict-IP", "")))
        except ValueError:
            return HttpResponseBadRequest()
        request.META["HTTP_X_FORWARDED_PROTO"] = "https"
        return self.get_response(request)


application = get_wsgi_application()
