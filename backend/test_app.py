from unittest.mock import MagicMock, patch
import app as backend_app


def _make_mock_conn(fetchone_value=None, fetchall_value=None):
    mock_conn = MagicMock()
    mock_cur = MagicMock()
    mock_cur.fetchone.return_value = fetchone_value
    mock_cur.fetchall.return_value = fetchall_value or []
    mock_conn.cursor.return_value = mock_cur
    return mock_conn


def test_health():
    client = backend_app.app.test_client()
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.get_json() == {"status": "ok"}


def test_visits():
    mock_conn = _make_mock_conn(fetchone_value=(5,))
    with patch.object(backend_app, "get_conn", return_value=mock_conn):
        client = backend_app.app.test_client()
        res = client.get("/api/visits")
    assert res.status_code == 200
    data = res.get_json()
    assert data["visits"] == 5
    assert "host" in data


def test_get_messages():
    mock_conn = _make_mock_conn(fetchall_value=[(1, "hello", "2026-01-01 00:00:00")])
    with patch.object(backend_app, "get_conn", return_value=mock_conn):
        client = backend_app.app.test_client()
        res = client.get("/api/messages")
    assert res.status_code == 200
    data = res.get_json()
    assert len(data) == 1
    assert data[0]["text"] == "hello"


def test_post_message_ok():
    mock_conn = _make_mock_conn(fetchone_value=(2, "hi there", "2026-01-01 00:00:01"))
    with patch.object(backend_app, "get_conn", return_value=mock_conn):
        client = backend_app.app.test_client()
        res = client.post("/api/messages", json={"text": "hi there"})
    assert res.status_code == 201
    assert res.get_json()["text"] == "hi there"


def test_post_message_empty():
    client = backend_app.app.test_client()
    res = client.post("/api/messages", json={"text": "   "})
    assert res.status_code == 400
