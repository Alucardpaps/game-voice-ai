"""Test kullanıcılarının güvenlik bulguları: panel yalnızca bu bilgisayardan ve kendi sayfasından kullanılabilir."""
import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

import server


@pytest.fixture
def client():
    return TestClient(server.app)


@pytest.mark.parametrize("headers", [
    {"origin": "https://evil.example"}, {"origin": "null"}, {"host": "evil.example"}, {"host": "evil.example:8000"},
    {"sec-fetch-site": "cross-site"}, {"origin": "http://127.0.0.1:9999"}, {"host": "127.0.0.1.evil.example"},
])
def test_foreign_pages_are_rejected(client, headers):
    assert client.get("/api/config", headers=headers).status_code == 403
    assert client.post("/api/config", json={"tts_rate": "+0%"}, headers=headers).status_code == 403
    if "sec-fetch-site" not in headers:
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect("/ws", headers={"host": "127.0.0.1:8000", **headers}):
                pass


@pytest.mark.parametrize("headers", [
    {}, {"origin": "http://127.0.0.1:8000"}, {"host": "localhost:8000", "origin": "http://localhost:8000"},
    {"host": "[::1]:8000"}, {"host": "127.0.0.1"}, {"sec-fetch-site": "same-origin"},
])
def test_own_panel_and_game_are_accepted(client, headers):
    assert client.get("/api/config", headers=headers).status_code == 200


def test_panel_websocket_and_gsi_work(client):
    with client.websocket_connect("/ws", headers={"host": "127.0.0.1:8000", "origin": "http://127.0.0.1:8000"}):
        pass
    assert client.post("/api/gsi", json={"provider": {"name": "cs2"}}).status_code == 200


def test_get_cannot_trigger_keys(client):
    assert client.get("/api/trigger-info").status_code == 405


@pytest.mark.parametrize("key", ["windows+r", 'v" ; quit ; "', "v;quit", "a b"])
def test_dangerous_keys_are_rejected(client, key):
    assert client.post("/api/config", json={"game_ptt_key": key}).status_code == 422
    assert client.post("/api/config", json={"game_chat_key": key}).status_code == 422


@pytest.mark.parametrize("key", ["v", "mouse4", "caps_lock", "v+mouse4", "f5"])
def test_real_keys_are_accepted(client, key):
    assert client.post("/api/config", json={"game_ptt_key": key}).status_code == 200


def test_cfg_never_contains_injected_commands():
    from cs2_util import _safe_key
    assert _safe_key('v"; quit; "') == "v" and _safe_key("mouse4") == "mouse4"


def test_half_emoji_is_not_a_server_error():
    assert server._clean_text({"a": ["x\ud83d"]})["a"][0].encode("utf-8")
    assert server._clean_text("tamam 😀") == "tamam 😀"
