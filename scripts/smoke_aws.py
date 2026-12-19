"""Read-only AWS smoke check: authenticated health, catalog, and both previews."""
import argparse
import getpass
import json
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True, help="HTTPS API Gateway base URL")
    args = parser.parse_args()
    base = args.url.rstrip("/")
    parsed = urlsplit(base)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
        parser.error("Use the HTTPS API base URL, without credentials or query")
    token = getpass.getpass("Coordinator token: ")
    if not token:
        parser.error("Token required")

    def call(path, body=None):
        data = json.dumps(body).encode() if body is not None else None
        request = Request(base + path, data=data, headers={
            "Authorization": "Bearer " + token,
            "Content-Type": "application/json",
        })
        with urlopen(request, timeout=40) as response:
            return json.load(response)

    health = call("/health")
    if health.get("status") != "ok" or health.get("storage") != "DynamoStore":
        raise RuntimeError("Unexpected health response: expected AWS DynamoStore")
    catalog = call("/hostels")
    if {h["id"] for h in catalog["hostels"]} != {"boys", "girls"}:
        raise RuntimeError("Expected two demo hostels")
    for hostel in ("boys", "girls"):
        prefix = "/hostels/" + hostel
        demo = call(prefix + "/demo")
        current = demo["current"]
        plan = current["plan"] or demo["plan"]
        path = "/rosters/repair" if current["version"] else "/rosters/generate"
        preview = call(prefix + path, {"plan": plan, "base_version": current["version"]})
        result = preview["result"]
        if preview["base_version"] != current["version"]:
            raise RuntimeError("Unexpected preview version")
        after = call(prefix + "/rosters/current")
        if after["version"] != current["version"]:
            raise RuntimeError("Roster changed during smoke check; retry when idle")
        print(f"{hostel}: v{current['version']}, {result['served']}/{result['total']} served in preview")
    print("AWS read-only checks passed; no roster was published.")


if __name__ == "__main__":
    main()
