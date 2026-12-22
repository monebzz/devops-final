from unittest.mock import MagicMock, patch
from flask_jwt_extended import create_access_token
from psycopg2 import errors
from werkzeug.security import generate_password_hash
import app as backend_app


def _make_mock_conn(fetchone_value=None, fetchall_value=None):
    mock_conn = MagicMock()
    mock_cur = MagicMock()
    mock_cur.fetchone.return_value = fetchone_value
    mock_cur.fetchall.return_value = fetchall_value or []
    mock_conn.cursor.return_value = mock_cur
    return mock_conn


def _auth_header(user_id="1"):
    with backend_app.app.app_context():
        token = create_access_token(identity=str(user_id))
    return {"Authorization": f"Bearer {token}"}


SAMPLE_NOTE = (
    10,
    "Title",
    "Body",
    "Work",
    "devops,k8s",
    False,
    False,
    "2026-01-01",
    "2026-01-01",
)


def test_health_and_version():
    client = backend_app.app.test_client()
    assert client.get("/api/health").get_json() == {"status": "ok"}
    assert client.get("/api/version").get_json() == {
        "version": "1.0.0",
        "service": "backend",
    }


def test_visits():
    mock_conn = _make_mock_conn(fetchone_value=(5,))
    with patch.object(backend_app, "get_conn", return_value=mock_conn):
        res = backend_app.app.test_client().get("/api/visits")
    assert res.status_code == 200
    assert res.get_json()["visits"] == 5


def test_register_success_and_missing():
    client = backend_app.app.test_client()
    assert client.post("/api/register", json={"username": "a"}).status_code == 400
    mock_conn = _make_mock_conn(fetchone_value=(1, "alice"))
    with patch.object(backend_app, "get_conn", return_value=mock_conn):
        res = client.post("/api/register", json={"username": "alice", "password": "pw"})
    assert res.status_code == 201
    assert "token" in res.get_json()


def test_register_duplicate():
    mock_conn = _make_mock_conn()
    mock_cur = mock_conn.cursor.return_value
    mock_cur.execute.side_effect = [
        None,
        None,
        None,
        None,
        None,
        None,
        None,
        None,
        errors.UniqueViolation("dup"),
    ]
    with patch.object(backend_app, "get_conn", return_value=mock_conn):
        res = backend_app.app.test_client().post(
            "/api/register", json={"username": "alice", "password": "secret"}
        )
    assert res.status_code == 409


def test_login_success():
    backend_app._FAILED_LOGINS.clear()
    pw_hash = generate_password_hash("secret")
    mock_conn = _make_mock_conn(fetchone_value=(1, "alice", pw_hash))
    with patch.object(backend_app, "get_conn", return_value=mock_conn):
        res = backend_app.app.test_client().post(
            "/api/login", json={"username": "alice", "password": "secret"}
        )
    assert res.status_code == 200
    assert "token" in res.get_json()


def test_login_rate_limit():
    backend_app._FAILED_LOGINS.clear()
    mock_conn = _make_mock_conn(fetchone_value=None)
    client = backend_app.app.test_client()
    with patch.object(backend_app, "get_conn", return_value=mock_conn):
        for _ in range(10):
            r = client.post("/api/login", json={"username": "bob", "password": "bad"})
            assert r.status_code == 401
        r_limited = client.post(
            "/api/login", json={"username": "bob", "password": "bad"}
        )
        assert r_limited.status_code == 429
    backend_app._FAILED_LOGINS.clear()


def test_notes_unauthorized():
    assert backend_app.app.test_client().get("/api/notes").status_code == 401


def test_list_notes_pagination_and_sort():
    mock_conn = _make_mock_conn(fetchone_value=(15,), fetchall_value=[SAMPLE_NOTE])
    with patch.object(backend_app, "get_conn", return_value=mock_conn):
        res = backend_app.app.test_client().get(
            "/api/notes?q=devops&category=Work&sort=title&archived=false&page=2&limit=5",
            headers=_auth_header(1),
        )
    assert res.status_code == 200
    data = res.get_json()
    assert data["total"] == 15
    assert data["page"] == 2
    assert data["pages"] == 3
    assert data["items"][0]["tags"] == "devops,k8s"


def test_create_note_and_validation():
    client = backend_app.app.test_client()
    assert (
        client.post("/api/notes", json={"title": ""}, headers=_auth_header(1)).status_code
        == 400
    )
    mock_conn = _make_mock_conn(fetchone_value=SAMPLE_NOTE)
    with patch.object(backend_app, "get_conn", return_value=mock_conn):
        res = client.post(
            "/api/notes",
            json={"title": "Title", "content": "Body", "tags": "devops,k8s"},
            headers=_auth_header(1),
        )
    assert res.status_code == 201
    assert res.get_json()["id"] == 10


def test_pin_and_archive_note():
    pinned_note = list(SAMPLE_NOTE)
    pinned_note[5] = True
    mock_conn = _make_mock_conn(fetchone_value=tuple(pinned_note))
    with patch.object(backend_app, "get_conn", return_value=mock_conn):
        res = backend_app.app.test_client().post(
            "/api/notes/10/pin", headers=_auth_header(1)
        )
    assert res.status_code == 200
    assert res.get_json()["pinned"] is True

    archived_note = list(SAMPLE_NOTE)
    archived_note[6] = True
    mock_conn = _make_mock_conn(fetchone_value=tuple(archived_note))
    with patch.object(backend_app, "get_conn", return_value=mock_conn):
        res = backend_app.app.test_client().post(
            "/api/notes/10/archive", headers=_auth_header(1)
        )
    assert res.status_code == 200
    assert res.get_json()["archived"] is True


def test_delete_note_success_and_not_found():
    client = backend_app.app.test_client()
    mock_conn = _make_mock_conn(fetchone_value=(10, "Title"))
    with patch.object(backend_app, "get_conn", return_value=mock_conn):
        res = client.delete("/api/notes/10", headers=_auth_header(1))
    assert res.status_code == 200
    assert res.get_json()["deleted"] == 10

    mock_conn = _make_mock_conn(fetchone_value=None)
    with patch.object(backend_app, "get_conn", return_value=mock_conn):
        assert client.delete("/api/notes/99", headers=_auth_header(1)).status_code == 404


def test_change_password():
    pw_hash = generate_password_hash("oldpw")
    mock_conn = _make_mock_conn(fetchone_value=(pw_hash,))
    with patch.object(backend_app, "get_conn", return_value=mock_conn):
        res = backend_app.app.test_client().put(
            "/api/me/password",
            json={"old_password": "oldpw", "new_password": "newpw"},
            headers=_auth_header(1),
        )
    assert res.status_code == 200


def test_delete_account():
    mock_conn = _make_mock_conn(fetchone_value=(1,))
    with patch.object(backend_app, "get_conn", return_value=mock_conn):
        res = backend_app.app.test_client().delete("/api/me", headers=_auth_header(1))
    assert res.status_code == 200
    assert res.get_json()["deleted"] == 1


def test_export_notes():
    mock_conn = _make_mock_conn(fetchall_value=[SAMPLE_NOTE])
    with patch.object(backend_app, "get_conn", return_value=mock_conn):
        res = backend_app.app.test_client().get(
            "/api/export", headers=_auth_header(1)
        )
    assert res.status_code == 200
    assert "attachment" in res.headers.get("Content-Disposition", "")
    assert res.get_json()[0]["title"] == "Title"


def test_activity():
    mock_conn = _make_mock_conn(
        fetchall_value=[(1, "login", "Logged in as alice", "2026-01-01")]
    )
    with patch.object(backend_app, "get_conn", return_value=mock_conn):
        res = backend_app.app.test_client().get(
            "/api/activity", headers=_auth_header(1)
        )
    assert res.status_code == 200
    assert res.get_json()[0]["action"] == "login"


def test_stats():
    mock_conn = _make_mock_conn(fetchall_value=[("Work", 2), ("Personal", 1)])
    mock_cur = mock_conn.cursor.return_value
    mock_cur.fetchone.side_effect = [(3,), (3,), (12,), (1,), (0,)]
    with patch.object(backend_app, "get_conn", return_value=mock_conn):
        res = backend_app.app.test_client().get("/api/stats")
    assert res.status_code == 200
    data = res.get_json()
    assert data["total_users"] == 3
    assert data["total_notes"] == 3
    assert data["total_visits"] == 12
    assert data["pinned"] == 1
    assert data["archived"] == 0
    assert data["notes_per_category"] == {"Work": 2, "Personal": 1}
