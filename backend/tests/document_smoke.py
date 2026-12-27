"""Runnable API walkthrough. Only the checked-in samples are processed."""
import json
from http.cookiejar import CookieJar
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, Request, build_opener

BASE = "http://127.0.0.1:8000/api/v1/"
jar = CookieJar()
client = build_opener(HTTPCookieProcessor(jar))


def get(path):
    with client.open(BASE + path, timeout=10) as response:
        return json.load(response)


def post(path, **fields):
    csrf = next(cookie.value for cookie in jar if cookie.name == "csrftoken")
    request = Request(BASE + path, data=urlencode(fields).encode(), headers={"X-CSRFToken": csrf})
    with client.open(request, timeout=10) as response:
        return json.load(response)


if __name__ == "__main__":
    try:
        get("workspaces/current/")
    except HTTPError as error:
        if error.code != 401:
            raise
    post("demo/sessions/")
    catalog = get("documents/catalog/")
    for key, query in [
        ("nda", "extension signed consent"),
        ("saas", "quarterly subscription invoice 45 days"),
        ("service", "service interruptions lost revenue unlimited"),
    ]:
        assert key in catalog["samples"]
        doc = post(f"documents/samples/{key}/")
        base = f"documents/{doc['id']}/"
        assert get(base + "status/")["status"] == "ready"
        details = get(base)
        clauses = get(base + "clauses/")["clauses"]
        result = post(base + "search/", q=query, k=1)
        row = result["results"][0]
        assert result["mode"] == "mock"
        assert clauses[row["position"] - 1]["text"] == row["text"]
        source = get(base + f"clauses/{row['position']}/source/")
        assert source["quote"] == details["raw"][source["start"]:source["end"]]
        print(key, result["mode"], query, round(row["score"], 4), source)
