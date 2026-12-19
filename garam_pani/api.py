"""Framework-free Lambda HTTP handler and approval store."""
from __future__ import annotations
from copy import deepcopy
import base64
import hmac
import json
import os
import threading
from datetime import datetime, timezone

from .demo import HOSTELS, hostel_fixture
from .engine import InputError, solve, fcfs, capacity_advisor, alternatives, with_previous, validate


class Conflict(Exception):
    pass


def _empty_record():
    return {"version": 0, "plan": None, "result": None}


class MemoryStore:
    """Local development only; process-local state."""
    def __init__(self):
        self._records = {}
        self._lock = threading.Lock()

    def read(self, hostel_id):
        with self._lock:
            return deepcopy(self._records.get(hostel_id, _empty_record()))

    def write(self, hostel_id, expected, record):
        with self._lock:
            if self._records.get(hostel_id, _empty_record())["version"] != expected:
                raise Conflict("Roster changed; reload and preview again.")
            self._records[hostel_id] = deepcopy(record)


class DynamoStore:
    """One independent record per hostel, protected by conditional version writes."""
    def __init__(self, table_name):
        import boto3
        self.table = boto3.resource("dynamodb").Table(table_name)

    def read(self, hostel_id):
        item = self.table.get_item(Key={"pk": "hostel#" + hostel_id}, ConsistentRead=True).get("Item")
        if not item:
            return _empty_record()
        return json.loads(item["payload"])

    def write(self, hostel_id, expected, record):
        from botocore.exceptions import ClientError
        kwargs = {"Item": {"pk": "hostel#" + hostel_id, "version": record["version"], "payload": json.dumps(record)}}
        if expected == 0:
            kwargs["ConditionExpression"] = "attribute_not_exists(pk)"
        else:
            kwargs.update(ConditionExpression="#v = :expected",
                          ExpressionAttributeNames={"#v": "version"},
                          ExpressionAttributeValues={":expected": expected})
        try:
            self.table.put_item(**kwargs)
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
                raise Conflict("Roster changed; reload and preview again.") from exc
            raise


def _plan(body, current):
    if not isinstance(body, dict) or not isinstance(body.get("plan"), dict):
        raise InputError("plan object required")
    if type(body.get("base_version")) is not int or body["base_version"] != current["version"]:
        raise Conflict("Roster changed; reload and preview again.")
    plan = deepcopy(body["plan"])
    validate(plan)
    previous = current["result"]["assignments"] if current["result"] else {}
    plan = with_previous(plan, previous)
    # The client is a trusted demo coordinator. Existing locks cannot be
    # removed, and cannot disappear from the request list during repair.
    old_requests = {r["id"]: r for r in (current["plan"] or {}).get("requests", [])}
    incoming = {r["id"]: r for r in plan["requests"]}
    for rid, old in old_requests.items():
        if old.get("locked"):
            if rid not in incoming:
                raise InputError(f"cannot remove locked request {rid}")
            incoming[rid]["locked"] = True
    validate(plan)
    return plan


def dispatch(method, path, body, headers, store, *, token=None):
    """Return (status code, JSON object); API token is coordinator-only."""
    headers = {k.lower(): v for k, v in headers.items()}
    if token and not hmac.compare_digest(headers.get("authorization", ""), "Bearer " + token):
        return 401, {"error": "A valid coordinator token is required."}
    try:
        if method == "GET" and path == "/health":
            return 200, {"status": "ok", "storage": store.__class__.__name__}
        if method == "GET" and path == "/hostels":
            return 200, {"hostels": list(HOSTELS.values()), "synthetic": True}
        # Scope every roster operation server-side, including version checks.
        parts = path.split("/", 3)
        if len(parts) != 4 or parts[1] != "hostels" or parts[2] not in HOSTELS:
            return 404, {"error": "Select a valid hostel."}
        hostel_id, path = parts[2], "/" + parts[3]
        if method == "GET" and path == "/demo":
            return 200, {"hostel": HOSTELS[hostel_id], "plan": hostel_fixture(hostel_id),
                         "synthetic": True, "current": store.read(hostel_id)}
        if method == "GET" and path == "/rosters/current":
            return 200, store.read(hostel_id)
        if method == "POST" and path in {
            "/rosters/generate", "/rosters/repair", "/rosters/what-if",
            "/rosters/alternatives", "/rosters/approve"
        }:
            current = store.read(hostel_id)
            plan = _plan(body, current)
            if path == "/rosters/what-if":
                return 200, capacity_advisor(plan, increment=body.get("increment", 1))
            if path == "/rosters/alternatives":
                return 200, {"options": alternatives(plan, body.get("student_id"), max_steps=body.get("max_steps", 4))}
            result = solve(plan)
            if path in {"/rosters/generate", "/rosters/repair"}:
                baseline = fcfs(plan, repair=bool(current["version"]))
                return 200, {"base_version": current["version"], "plan": plan, "result": result, "baseline": baseline}
            # Recompute server-side; do not trust client-provided assignments.
            record = {"version": current["version"] + 1, "plan": plan, "result": result,
                      "baseline": fcfs(plan, repair=bool(current["version"])),
                      "approved_at": datetime.now(timezone.utc).isoformat()}
            store.write(hostel_id, current["version"], record)
            return 200, record
        return 404, {"error": "Route not found."}
    except InputError as exc:
        return 400, {"error": str(exc)}
    except Conflict as exc:
        return 409, {"error": str(exc)}


_STORE = None

def handler(event, context):
    global _STORE
    if _STORE is None:
        name = os.environ.get("TABLE_NAME")
        if not name or not os.environ.get("WARDEN_TOKEN"):
            return {"statusCode": 503, "body": json.dumps({"error": "Backend is not configured"})}
        _STORE = DynamoStore(name)
    try:
        raw = event.get("body") or "{}"
        if event.get("isBase64Encoded"):
            raw = base64.b64decode(raw).decode("utf-8")
        if len(raw) > 100_000:
            return {"statusCode": 413, "body": json.dumps({"error": "Request too large"})}
        body = json.loads(raw)
    except (ValueError, UnicodeError):
        return {"statusCode": 400, "body": json.dumps({"error": "Invalid JSON"})}
    method = event["requestContext"]["http"]["method"]
    path = event.get("rawPath", "/")
    headers = {k.lower(): v for k, v in (event.get("headers") or {}).items()}
    status, payload = dispatch(method, path, body, headers, _STORE, token=os.environ["WARDEN_TOKEN"])
    return {"statusCode": status, "headers": {"content-type": "application/json", "cache-control": "no-store"},
            "body": json.dumps(payload, ensure_ascii=False)}
