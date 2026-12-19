"""One JSON line per request, with nothing from the user's content in it.

Logged: time, request id, method, path (never the query string, which holds OAuth codes), status and
duration. Never logged: query strings, headers, cookies, bodies, email text, task titles, tokens or
user addresses.
"""

import json
import logging
import sys
import time

log = logging.getLogger("nexora.request")


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        data = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(record.created)) + "Z",
                "level": record.levelname, "logger": record.name, "msg": record.getMessage()}
        data.update(getattr(record, "fields", {}))
        return json.dumps(data, separators=(",", ":"))


class DevFormatter(logging.Formatter):
    """Readable lines for local work. Same fields as the JSON line, so nothing extra is exposed."""

    def format(self, record: logging.LogRecord) -> str:
        f = getattr(record, "fields", {})
        if "status" in f:
            return f"{f['method']} {f['path']} -> {f['status']} ({f['ms']} ms)" + (f" [{f['error']}]" if "error" in f else "")
        return f"{record.levelname} {record.getMessage()}"


def configure(production: bool) -> None:
    root = logging.getLogger("nexora")
    if getattr(root, "_configured", False):
        return
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter() if production else DevFormatter())
    root.addHandler(handler)
    root.setLevel(logging.INFO)
    root.propagate = False
    root._configured = True  # type: ignore[attr-defined]


def request_line(request_id: str, method: str, path: str, status: int, started: float, error: str | None = None) -> None:
    fields = {"request_id": request_id, "method": method, "path": path,
              "status": status, "ms": round((time.monotonic() - started) * 1000)}
    if error:
        fields["error"] = error  # the exception class only, never its text, which could hold email content
    log.info("request", extra={"fields": fields})
