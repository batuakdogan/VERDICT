"""Run the offline SaaS policy change through the actual CSRF-protected API."""
import json
from urllib.request import Request

from document_smoke import BASE, HTTPError, client, get, jar, post


def submit(path, data):
    csrf = next(cookie.value for cookie in jar if cookie.name == "csrftoken")
    request = Request(BASE + path, data=json.dumps(data).encode(),
                      headers={"Content-Type": "application/json", "X-CSRFToken": csrf})
    with client.open(request, timeout=10) as response:
        return json.load(response)


if __name__ == "__main__":
    try:
        get("workspaces/current/")
    except HTTPError as error:
        assert error.code == 401
    post("demo/sessions/")
    if get("playbooks/")["live_enabled"]:
        raise RuntimeError("This smoke check requires offline mode.")
    doc = post("documents/samples/saas/")
    review = submit("reviews/", {"document": doc["id"], "playbook": "standard"})
    path = "reviews/" + review["id"] + "/"
    first = get(path + "findings/")["findings"][0]
    assert first["status"] == "VIOLATION"
    revised = submit(path + "recalculate/", {"changes": {"payment": {"days": 60}}})
    second = get("reviews/" + revised["id"] + "/findings/")["findings"][0]
    assert second["status"] == "COMPLIANT" and revised["provenance"]["attempts"] == 0
    print(review["provenance"]["mode"], first["method"], first["evidence"][0]["quote"],
          first["status"], second["status"])
