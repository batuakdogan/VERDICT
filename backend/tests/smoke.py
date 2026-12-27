"""Exercise real HTTP with two independent cookie jars inside the API container."""
import json
from http.cookiejar import CookieJar
from urllib.error import HTTPError
from urllib.request import HTTPCookieProcessor, Request, build_opener

BASE = "http://127.0.0.1:8000"
CURRENT = BASE + "/api/v1/workspaces/current/"


def visit():
    cookies = CookieJar()
    browser = build_opener(HTTPCookieProcessor(cookies))
    try:
        browser.open(CURRENT, timeout=4)
    except HTTPError as error:
        assert error.code == 401
    else:
        raise AssertionError("Unauthenticated request was accepted")
    csrf = next(c.value for c in cookies if c.name == "csrftoken")
    request = Request(BASE + "/api/v1/demo/sessions/", method="POST",
                      headers={"X-CSRFToken": csrf})
    with browser.open(request, timeout=4) as response:
        assert response.status == 201
        return browser, json.load(response)


a, first = visit()
b, second = visit()
assert first["workspace_id"] != second["workspace_id"]
for browser, expected in ((a, first), (b, second)):
    with browser.open(CURRENT, timeout=4) as response:
        assert json.load(response) == expected
print("Two independent guest workspaces verified over HTTP")
