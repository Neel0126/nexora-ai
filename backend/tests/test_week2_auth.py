import base64
import json
import time
import unittest
from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.integrations.google_auth import GoogleAuthError, pkce_challenge
from app.main import create_app

BASE = "/api/v1"
CLIENT_ID = "client-123"


def settings(**kw):
    defaults = dict(environment="development", auth_mode_setting="dev")
    defaults.update(kw)
    return Settings(**defaults)


def id_token(**claims):
    payload = dict(iss="https://accounts.google.com", aud=CLIENT_ID, exp=time.time() + 600,
                   nonce="n", email_verified=True, email="test1@nexora.test", sub="g-1", name="Tester")
    payload.update(claims)
    seg = base64.urlsafe_b64encode(json.dumps(payload).encode()).rstrip(b"=").decode()
    return f"h.{seg}.s"


class FakeGoogle:
    def __init__(self, **claims):
        self.claims, self.verifier = claims, None

    def exchange_code(self, settings, code, code_verifier):
        if code == "bad":
            raise GoogleAuthError("token_exchange_failed")
        self.verifier = code_verifier
        return {"id_token": id_token(nonce=self.nonce, **self.claims)}


class DevSessionTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(create_app(settings()))

    def test_protected_data_requires_sign_in(self):
        for path in ["/auth/session", "/tasks", "/inbox/messages", "/briefing/today"]:
            self.assertEqual(self.client.get(BASE + path).status_code, 401, path)
        self.assertEqual(self.client.post(BASE + "/emails/review", json={"body": "x"}).status_code, 401)

    def test_sign_in_then_out_removes_access(self):
        r = self.client.post(BASE + "/auth/dev/login", json={"email": "Test1@nexora.test"})
        self.assertEqual(r.status_code, 200)
        self.assertIn("httponly", r.headers["set-cookie"].lower())
        session = self.client.get(BASE + "/auth/session").json()
        self.assertEqual(session["user"]["id"], "dev:test1@nexora.test")
        self.assertEqual(self.client.get(BASE + "/tasks").status_code, 200)
        cookie = self.client.cookies.get("nexora_session")
        self.assertEqual(self.client.post(BASE + "/auth/logout").status_code, 204)
        self.assertEqual(self.client.get(BASE + "/tasks").status_code, 401)
        # A copied cookie is dead after sign-out.
        self.client.cookies.set("nexora_session", cookie)
        self.assertEqual(self.client.get(BASE + "/auth/session").status_code, 401)

    def test_unlisted_user_rejected_and_users_are_isolated(self):
        self.assertEqual(self.client.post(BASE + "/auth/dev/login", json={"email": "x@evil.test"}).status_code, 403)
        task = {"title": "Mine"}
        self.client.post(BASE + "/auth/dev/login", json={"email": "test1@nexora.test"})
        self.assertEqual(self.client.post(BASE + "/tasks", json=task).status_code, 201)
        self.client.post(BASE + "/auth/logout")
        self.client.post(BASE + "/auth/dev/login", json={"email": "test2@nexora.test"})
        self.assertEqual(self.client.get(BASE + "/tasks").json(), [])

    def test_forged_cookie_and_expired_session(self):
        self.client.cookies.set("nexora_session", "forged")
        self.assertEqual(self.client.get(BASE + "/tasks").status_code, 401)
        app = create_app(settings(session_ttl_hours=0.05))
        c = TestClient(app)
        c.post(BASE + "/auth/dev/login", json={"email": "test1@nexora.test"})
        sid = c.cookies.get("nexora_session")
        app.state.sessions._sessions[sid] = app.state.sessions._sessions[sid].__class__(
            **{**app.state.sessions._sessions[sid].__dict__, "expires_at": app.state.sessions._sessions[sid].expires_at.replace(year=2000)})
        self.assertEqual(c.get(BASE + "/tasks").status_code, 401)

    def test_dev_login_unavailable_outside_dev(self):
        c = TestClient(create_app(settings(environment="production", auth_mode_setting="dev")))
        self.assertEqual(c.post(BASE + "/auth/dev/login", json={"email": "test1@nexora.test"}).status_code, 404)
        self.assertEqual(c.get(BASE + "/tasks").status_code, 401)
        self.assertEqual(settings(environment="production", auth_mode_setting="local").auth_mode, "google")

    def test_status_is_public_and_has_no_secrets(self):
        r = TestClient(create_app(settings(google_client_secret="topsecret"))).get(BASE + "/auth/status")
        self.assertEqual(r.status_code, 200)
        self.assertNotIn("topsecret", r.text)


class GoogleFlowTests(unittest.TestCase):
    def make(self, **claims):
        s = settings(auth_mode_setting="google", google_client_id=CLIENT_ID, google_client_secret="s",
                     allowed_test_users_setting="test1@nexora.test")
        app = create_app(s)
        app.state.google_oauth = FakeGoogle(**claims)
        return app, TestClient(app, follow_redirects=False)

    def begin(self, app, client):
        r = client.get(BASE + "/auth/google/login")
        self.assertEqual(r.status_code, 303)
        q = parse_qs(urlparse(r.headers["location"]).query)
        pending = app.state.sessions._pending[q["state"][0]]
        app.state.google_oauth.nonce = pending.nonce
        return q, pending

    def test_login_url_has_pkce_state_and_read_only_scopes(self):
        app, client = self.make()
        q, pending = self.begin(app, client)
        self.assertEqual(q["code_challenge"][0], pkce_challenge(pending.code_verifier))
        self.assertEqual(q["code_challenge_method"], ["S256"])
        self.assertEqual(q["scope"], ["openid email profile https://www.googleapis.com/auth/gmail.readonly "
                                      "https://www.googleapis.com/auth/calendar.readonly"])
        self.assertEqual(q["access_type"], ["offline"])
        self.assertFalse([x for x in q["scope"][0].split() if any(w in x for w in ("send", "modify", "compose", "events"))])

    def test_callback_creates_session_for_allowed_user(self):
        app, client = self.make()
        q, _ = self.begin(app, client)
        r = client.get(BASE + "/auth/google/callback", params={"code": "ok", "state": q["state"][0]})
        self.assertEqual(r.status_code, 303)
        self.assertNotIn("auth_error", r.headers["location"])
        me = client.get(BASE + "/auth/session").json()
        self.assertEqual(me["user"]["id"], "google:g-1")
        # State is single use.
        again = client.get(BASE + "/auth/google/callback", params={"code": "ok", "state": q["state"][0]})
        self.assertIn("invalid_state", again.headers["location"])

    def test_rejections(self):
        app, client = self.make()
        q, _ = self.begin(app, client)
        bad_state = client.get(BASE + "/auth/google/callback", params={"code": "ok", "state": "other"})
        self.assertIn("invalid_state", bad_state.headers["location"])
        cases = [({"email": "stranger@x.test"}, "not_allowed"), ({"email_verified": False}, "unverified_email"),
                 ({"aud": "other"}, "invalid_token"), ({"iss": "https://evil.test"}, "invalid_token"),
                 ({"exp": 1}, "invalid_token")]
        for claims, error in cases:
            app, client = self.make(**claims)
            q, _ = self.begin(app, client)
            r = client.get(BASE + "/auth/google/callback", params={"code": "ok", "state": q["state"][0]})
            self.assertIn(error, r.headers["location"], claims)
            self.assertEqual(client.get(BASE + "/tasks").status_code, 401)
        app, client = self.make()
        q, _ = self.begin(app, client)
        r = client.get(BASE + "/auth/google/callback", params={"code": "bad", "state": q["state"][0]})
        self.assertIn("token_exchange_failed", r.headers["location"])
        denied = client.get(BASE + "/auth/google/callback", params={"error": "access_denied"})
        self.assertIn("access_denied", denied.headers["location"])


class InboxTests(unittest.TestCase):
    def test_fake_inbox_requires_sign_in_and_reviews_cleanly(self):
        c = TestClient(create_app(settings()))
        c.post(BASE + "/auth/dev/login", json={"email": "test1@nexora.test"})
        items = c.get(BASE + "/inbox/messages").json()
        self.assertEqual(len(items), 5)
        self.assertTrue(all(i["source"] == "fixture" and "body" not in i for i in items))
        msg = c.get(BASE + "/inbox/messages/fx-001").json()
        review = c.post(BASE + "/emails/review", json={"body": msg["body"], "source_type": "email",
                                                       "source_message_id": msg["id"]}).json()
        self.assertEqual([s["deadline_text"] for s in review["suggestions"]], ["by Thursday", "today"])
        self.assertEqual(review["suggestions"][0]["source_message_id"], "fx-001")
        self.assertEqual(c.get(BASE + "/inbox/messages/nope").status_code, 404)
        injection = c.get(BASE + "/inbox/messages/fx-004").json()
        self.assertEqual(c.post(BASE + "/emails/review", json={"body": injection["body"]}).json()["suggestions"], [])


if __name__ == "__main__":
    unittest.main()
