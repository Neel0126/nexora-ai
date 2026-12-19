import json
import logging
import tempfile
import unittest
from pathlib import Path

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.rate_limit import RateLimiter, client_address
from app.main import create_app

GOOD = dict(
    environment="production", auth_mode_setting="google", google_client_id="id", google_client_secret="secret",
    allowed_test_users_setting="a@example.test", google_redirect_uri="https://pilot.example.com/api/v1/auth/google/callback",
    frontend_url="https://pilot.example.com", mongodb_uri="mongodb://127.0.0.1:27017", mongodb_db="nexora_test_never_used",
    token_encryption_key=Fernet.generate_key().decode(), allowed_hosts_setting="pilot.example.com",
)


def settings(**changes):
    values = {**GOOD, **changes}
    s = Settings(**{k: v for k, v in values.items() if k != "cors_origins"})
    if "cors_origins" in values or True:
        object.__setattr__(s, "cors_origins", values.get("cors_origins", ["https://pilot.example.com"]))
    return s


class ProductionConfigTests(unittest.TestCase):
    def test_a_complete_configuration_has_no_problems(self):
        self.assertEqual(settings().production_problems(), [])

    def test_each_unsafe_setting_is_named_and_no_value_is_shown(self):
        cases = {
            "AUTH_MODE": dict(auth_mode_setting="dev"),
            "GOOGLE_CLIENT_ID": dict(google_client_id=""),
            "ALLOWED_TEST_USERS": dict(allowed_test_users_setting=""),
            "GOOGLE_REDIRECT_URI": dict(google_redirect_uri="http://127.0.0.1:5173/api/v1/auth/google/callback"),
            "FRONTEND_URL": dict(frontend_url="http://pilot.example.com"),
            "CORS_ORIGINS": dict(cors_origins=["http://localhost:5173"]),
            "MONGODB_URI": dict(mongodb_uri=""),
            "TOKEN_ENCRYPTION_KEY": dict(token_encryption_key="not-a-key"),
            "ALLOWED_HOSTS": dict(allowed_hosts_setting="localhost,127.0.0.1"),
            "GEMINI_API_KEY": dict(review_provider_setting="gemini", gemini_api_key=""),
        }
        for name, change in cases.items():
            with self.subTest(setting=name):
                problems = settings(**change).production_problems()
                self.assertTrue(any(name in p for p in problems), problems)
                self.assertFalse(any("secret" in p.lower() and "=" in p for p in problems))

    def test_development_is_never_blocked(self):
        self.assertEqual(Settings(environment="development").production_problems(), [])

    def test_a_real_start_refuses_an_unsafe_production_configuration(self):
        with self.assertRaises(RuntimeError) as ctx:
            create_app(settings(token_encryption_key="", mongodb_uri=""), check_production=True)
        text = str(ctx.exception)
        self.assertIn("TOKEN_ENCRYPTION_KEY", text)
        self.assertIn("MONGODB_URI", text)
        self.assertNotIn("secret", text)

    def test_the_example_template_lists_every_required_setting(self):
        template = (Path(__file__).resolve().parents[1] / "env.production.template").read_text()
        for name in ("FRONTEND_URL", "CORS_ORIGINS", "ALLOWED_HOSTS", "GOOGLE_REDIRECT_URI", "GOOGLE_CLIENT_ID",
                     "GOOGLE_CLIENT_SECRET", "ALLOWED_TEST_USERS", "MONGODB_URI", "TOKEN_ENCRYPTION_KEY", "TRUSTED_PROXY_COUNT"):
            self.assertIn(name + "=", template)
        for line in template.splitlines():
            if line.startswith(("GOOGLE_CLIENT_SECRET=", "TOKEN_ENCRYPTION_KEY=", "MONGODB_URI=")):
                self.assertEqual(line.split("=", 1)[1], "", "the template must not hold real values")


class RateLimitTests(unittest.TestCase):
    def test_limits_apply_per_client_and_per_kind_and_recover(self):
        now = [0.0]
        limiter = RateLimiter(clock=lambda: now[0])
        for _ in range(20):
            self.assertEqual(limiter.check("1.1.1.1", "/api/v1/emails/review"), 0)
        self.assertGreater(limiter.check("1.1.1.1", "/api/v1/emails/review"), 0)
        self.assertEqual(limiter.check("2.2.2.2", "/api/v1/emails/review"), 0)  # another visitor is unaffected
        self.assertEqual(limiter.check("1.1.1.1", "/api/v1/tasks"), 0)  # another kind of request is unaffected
        now[0] = 61
        self.assertEqual(limiter.check("1.1.1.1", "/api/v1/emails/review"), 0)

    def test_sign_in_routes_have_their_own_limit_and_static_files_none(self):
        limiter = RateLimiter(clock=lambda: 0.0)
        results = [limiter.check("x", "/api/v1/auth/google/login") for _ in range(31)]
        self.assertEqual((results[29], results[30] > 0), (0, True))
        for _ in range(500):
            self.assertEqual(limiter.check("x", "/assets/app.js"), 0)

    def test_a_forwarded_address_is_believed_only_for_trusted_proxies(self):
        self.assertEqual(client_address("10.0.0.1", "6.6.6.6", 0), "10.0.0.1")  # no proxy: the header is ignored
        self.assertEqual(client_address("10.0.0.1", "6.6.6.6, 9.9.9.9", 1), "9.9.9.9")  # what our proxy saw
        self.assertEqual(client_address("10.0.0.1", "spoofed, 6.6.6.6, 9.9.9.9", 2), "6.6.6.6")
        self.assertEqual(client_address("10.0.0.1", "", 1), "10.0.0.1")
        self.assertEqual(client_address(None, None, 0), "unknown")

    def test_the_app_answers_429_with_retry_after_and_only_when_enabled(self):
        app = create_app(settings(rate_limit_setting="on"))
        client = TestClient(app, base_url="https://pilot.example.com")
        codes = [client.get("/api/v1/auth/status").status_code for _ in range(32)]
        self.assertEqual(codes[:30], [200] * 30)
        self.assertEqual(codes[30], 429)
        last = client.get("/api/v1/auth/status")
        self.assertEqual(last.json(), {"detail": "rate_limited"})
        self.assertGreater(int(last.headers["retry-after"]), 0)
        off = TestClient(create_app(Settings(environment="development", auth_mode_setting="local")))
        self.assertEqual({off.get("/api/v1/auth/status").status_code for _ in range(60)}, {200})


class HostedAppTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        dist = Path(self.tmp.name) / "dist"
        (dist / "assets").mkdir(parents=True)
        (dist / "index.html").write_text("<!doctype html><title>Nexora</title><script src=/assets/app-1a2b.js></script>")
        (dist / "assets" / "app-1a2b.js").write_text("console.log(1)")
        (dist / "nexora.svg").write_text("<svg/>")
        (Path(self.tmp.name) / "secret.txt").write_text("OUTSIDE")
        self.app = create_app(settings(frontend_dist=str(dist), mongodb_uri=""))
        self.client = TestClient(self.app, base_url="https://pilot.example.com")

    def tearDown(self):
        self.tmp.cleanup()

    def test_the_page_assets_and_unknown_pages_are_served(self):
        self.assertIn("Nexora", self.client.get("/").text)
        self.assertIn("Nexora", self.client.get("/some/deep/link").text)  # the app's own routing handles it
        self.assertEqual(self.client.get("/nexora.svg").text, "<svg/>")
        asset = self.client.get("/assets/app-1a2b.js")
        self.assertEqual(asset.headers["cache-control"], "public, max-age=31536000, immutable")
        self.assertEqual(self.client.get("/").headers["cache-control"], "no-store")

    def test_files_outside_the_build_are_never_served(self):
        for path in ("/../secret.txt", "/%2e%2e/secret.txt", "/..%2fsecret.txt", "/assets/../../secret.txt"):
            with self.subTest(path=path):
                self.assertNotIn("OUTSIDE", self.client.get(path).text)

    def test_api_and_health_are_not_swallowed_by_the_page(self):
        self.assertEqual(self.client.get("/api/v1/nope").status_code, 404)
        self.assertEqual(self.client.get("/api/v1/nope").json(), {"detail": "Not Found"})
        self.assertEqual(self.client.get("/health").json()["status"], "ok")
        self.assertEqual(self.client.get("/api/v1/tasks").status_code, 401)  # still protected

    def test_the_docs_and_schema_are_off_in_production(self):
        for path in ("/docs", "/redoc", "/openapi.json"):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 404, path)
            self.assertNotIn("openapi", response.text.lower(), path)

    def test_health_shows_no_database_name_in_production(self):
        body = self.client.get("/health").json()
        self.assertEqual(body["database"], {"driver": "in-memory"})
        self.assertNotIn("nexora_test_never_used", json.dumps(body))

    def test_security_headers(self):
        page, api = self.client.get("/"), self.client.get("/health")
        self.assertIn("default-src 'self'", page.headers["content-security-policy"])
        self.assertIn("frame-ancestors 'none'", page.headers["content-security-policy"])
        self.assertNotIn("content-security-policy", api.headers)
        for response in (page, api):
            self.assertEqual(response.headers["x-frame-options"], "DENY")
            self.assertEqual(response.headers["x-content-type-options"], "nosniff")
            self.assertEqual(response.headers["referrer-policy"], "no-referrer")
            self.assertIn("max-age=", response.headers["strict-transport-security"])

    def test_other_host_names_are_refused(self):
        self.assertEqual(TestClient(self.app, base_url="https://evil.example.net").get("/health").status_code, 400)

    def test_another_origin_cannot_change_data(self):
        r = self.client.post("/api/v1/tasks", json={"title": "x"}, headers={"origin": "https://evil.example.net"})
        self.assertEqual(r.status_code, 403)

    def test_no_development_sign_in_exists_in_production(self):
        self.assertEqual(self.client.post("/api/v1/auth/dev/login", json={"email": "test1@nexora.test"}).status_code, 404)
        self.assertEqual(self.client.get("/api/v1/auth/status").json()["dev_test_users"], [])


class SafeLogTests(unittest.TestCase):
    def test_request_lines_hold_no_query_string_content_or_user_data(self):
        lines = []

        class Capture(logging.Handler):
            def emit(self, record):
                from app.core.logs import JsonFormatter
                lines.append(JsonFormatter().format(record))
        handler = Capture()
        logging.getLogger("nexora.request").addHandler(handler)
        try:
            client = TestClient(create_app(settings(mongodb_uri="")), base_url="https://pilot.example.com")
            client.get("/api/v1/auth/google/callback?code=SECRET-OAUTH-CODE&state=SECRET-STATE")
            client.post("/api/v1/emails/review", json={"body": "PRIVATE EMAIL TEXT about the merger"})
        finally:
            logging.getLogger("nexora.request").removeHandler(handler)
        text = "\n".join(lines)
        self.assertTrue(lines)
        for secret in ("SECRET-OAUTH-CODE", "SECRET-STATE", "PRIVATE EMAIL TEXT", "merger"):
            self.assertNotIn(secret, text)
        entry = next(json.loads(line) for line in lines if json.loads(line)["msg"] == "request")
        self.assertEqual(set(entry), {"ts", "level", "logger", "msg", "request_id", "method", "path", "status", "ms"})
        self.assertEqual(entry["path"], "/api/v1/auth/google/callback")

    def test_every_response_carries_a_server_chosen_request_id(self):
        client = TestClient(create_app(settings(mongodb_uri="")), base_url="https://pilot.example.com")
        first = client.get("/health", headers={"x-request-id": "attacker-chosen"})
        self.assertNotEqual(first.headers["x-request-id"], "attacker-chosen")
        self.assertNotEqual(first.headers["x-request-id"], client.get("/health").headers["x-request-id"])


if __name__ == "__main__":
    unittest.main()
