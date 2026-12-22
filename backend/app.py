import json
import math
import os
import socket
import time
from collections import defaultdict
from flask import Flask, Response, jsonify, request
from flask_cors import CORS
from flask_jwt_extended import (
    JWTManager,
    create_access_token,
    get_jwt_identity,
    jwt_required,
)
from werkzeug.security import check_password_hash, generate_password_hash
import psycopg2
from psycopg2 import errors

app = Flask(__name__)
app.config["JWT_SECRET_KEY"] = os.getenv("JWT_SECRET_KEY", "dev-jwt-secret-change-me")
CORS(app)
jwt = JWTManager(app)

# Simple in-memory failed login rate limiter: ip -> list of timestamps
_FAILED_LOGINS = defaultdict(list)
RATE_LIMIT_MAX = 10
RATE_LIMIT_WINDOW = 60


def _is_rate_limited(ip):
    now = time.time()
    recent = [t for t in _FAILED_LOGINS[ip] if now - t < RATE_LIMIT_WINDOW]
    _FAILED_LOGINS[ip] = recent
    return len(recent) >= RATE_LIMIT_MAX


def _record_failed_login(ip):
    _FAILED_LOGINS[ip].append(time.time())


@jwt.unauthorized_loader
def _missing_token(reason):
    return jsonify({"error": "Authentication required"}), 401


@jwt.invalid_token_loader
def _invalid_token(reason):
    return jsonify({"error": "Invalid token"}), 401


def get_conn():
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "db"),
        dbname=os.getenv("DB_NAME", "appdb"),
        user=os.getenv("DB_USER", "appuser"),
        password=os.getenv("DB_PASS", "apppass"),
        connect_timeout=3,
    )


def ensure_tables(cur):
    cur.execute(
        "CREATE TABLE IF NOT EXISTS visits ("
        "id SERIAL PRIMARY KEY, ts TIMESTAMP DEFAULT NOW())"
    )
    cur.execute(
        "CREATE TABLE IF NOT EXISTS messages ("
        "id SERIAL PRIMARY KEY, text TEXT NOT NULL, ts TIMESTAMP DEFAULT NOW())"
    )
    cur.execute(
        "CREATE TABLE IF NOT EXISTS users ("
        "id SERIAL PRIMARY KEY, "
        "username VARCHAR(100) UNIQUE NOT NULL, "
        "password_hash TEXT NOT NULL, "
        "created_at TIMESTAMP DEFAULT NOW())"
    )
    cur.execute(
        "CREATE TABLE IF NOT EXISTS notes ("
        "id SERIAL PRIMARY KEY, "
        "user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, "
        "title VARCHAR(200) NOT NULL, "
        "content TEXT NOT NULL, "
        "category VARCHAR(100) DEFAULT 'General', "
        "tags TEXT DEFAULT '', "
        "pinned BOOLEAN DEFAULT FALSE, "
        "archived BOOLEAN DEFAULT FALSE, "
        "created_at TIMESTAMP DEFAULT NOW(), "
        "updated_at TIMESTAMP DEFAULT NOW())"
    )
    cur.execute("ALTER TABLE notes ADD COLUMN IF NOT EXISTS tags TEXT DEFAULT ''")
    cur.execute("ALTER TABLE notes ADD COLUMN IF NOT EXISTS pinned BOOLEAN DEFAULT FALSE")
    cur.execute("ALTER TABLE notes ADD COLUMN IF NOT EXISTS archived BOOLEAN DEFAULT FALSE")
    cur.execute(
        "CREATE TABLE IF NOT EXISTS activity ("
        "id SERIAL PRIMARY KEY, "
        "user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, "
        "action VARCHAR(50) NOT NULL, "
        "detail TEXT DEFAULT '', "
        "created_at TIMESTAMP DEFAULT NOW())"
    )


def log_activity(cur, user_id, action, detail=""):
    cur.execute(
        "INSERT INTO activity (user_id, action, detail) VALUES (%s, %s, %s)",
        (user_id, action, detail),
    )


def _note_dict(r):
    return {
        "id": r[0],
        "title": r[1],
        "content": r[2],
        "category": r[3],
        "tags": r[4] or "",
        "pinned": bool(r[5]),
        "archived": bool(r[6]),
        "created_at": str(r[7]),
        "updated_at": str(r[8]),
    }


def init_db():
    try:
        conn = get_conn()
        try:
            cur = conn.cursor()
            ensure_tables(cur)
            conn.commit()
        finally:
            conn.close()
    except Exception:
        pass


init_db()


@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"}), 200


@app.route("/api/version", methods=["GET"])
def version():
    return jsonify({"version": "1.0.0", "service": "backend"}), 200


@app.route("/api/visits", methods=["GET"])
def visits():
    conn = get_conn()
    try:
        cur = conn.cursor()
        ensure_tables(cur)
        cur.execute("INSERT INTO visits DEFAULT VALUES")
        cur.execute("SELECT COUNT(*) FROM visits")
        count = cur.fetchone()[0]
        conn.commit()
        return jsonify({"visits": count, "host": socket.gethostname()}), 200
    finally:
        conn.close()


@app.route("/api/messages", methods=["GET"])
def get_messages():
    conn = get_conn()
    try:
        cur = conn.cursor()
        ensure_tables(cur)
        cur.execute("SELECT id, text, ts FROM messages ORDER BY id DESC")
        rows = cur.fetchall()
        conn.commit()
        return jsonify(
            [{"id": r[0], "text": r[1], "ts": str(r[2])} for r in rows]
        ), 200
    finally:
        conn.close()


@app.route("/api/messages", methods=["POST"])
def add_message():
    data = request.get_json(silent=True) or {}
    text = (data.get("text") or "").strip()
    if not text:
        return jsonify({"error": "Message text is required"}), 400
    conn = get_conn()
    try:
        cur = conn.cursor()
        ensure_tables(cur)
        cur.execute(
            "INSERT INTO messages (text) VALUES (%s) RETURNING id, text, ts",
            (text,),
        )
        row = cur.fetchone()
        conn.commit()
        return jsonify({"id": row[0], "text": row[1], "ts": str(row[2])}), 201
    finally:
        conn.close()


@app.route("/api/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    password = (data.get("password") or "").strip()
    if not username or not password:
        return jsonify({"error": "Username and password are required"}), 400
    pw_hash = generate_password_hash(password)
    conn = get_conn()
    try:
        cur = conn.cursor()
        ensure_tables(cur)
        cur.execute(
            "INSERT INTO users (username, password_hash) VALUES (%s, %s) "
            "RETURNING id, username",
            (username, pw_hash),
        )
        row = cur.fetchone()
        log_activity(cur, row[0], "register", f"Registered {row[1]}")
        conn.commit()
        token = create_access_token(identity=str(row[0]))
        return jsonify({"id": row[0], "username": row[1], "token": token}), 201
    except errors.UniqueViolation:
        conn.rollback()
        return jsonify({"error": "Username already exists"}), 409
    finally:
        conn.close()


@app.route("/api/login", methods=["POST"])
def login():
    ip = request.headers.get("X-Real-IP") or request.remote_addr or "unknown"
    if _is_rate_limited(ip):
        return jsonify({"error": "Too many failed login attempts. Try again later."}), 429
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    password = (data.get("password") or "").strip()
    if not username or not password:
        return jsonify({"error": "Username and password are required"}), 400
    conn = get_conn()
    try:
        cur = conn.cursor()
        ensure_tables(cur)
        cur.execute(
            "SELECT id, username, password_hash FROM users WHERE username = %s",
            (username,),
        )
        row = cur.fetchone()
        if not row or not check_password_hash(row[2], password):
            _record_failed_login(ip)
            return jsonify({"error": "Invalid username or password"}), 401
        log_activity(cur, row[0], "login", f"Logged in as {row[1]}")
        conn.commit()
        token = create_access_token(identity=str(row[0]))
        return jsonify({"id": row[0], "username": row[1], "token": token}), 200
    finally:
        conn.close()


@app.route("/api/me", methods=["GET"])
@jwt_required()
def me():
    user_id = int(get_jwt_identity())
    conn = get_conn()
    try:
        cur = conn.cursor()
        ensure_tables(cur)
        cur.execute(
            "SELECT id, username, created_at FROM users WHERE id = %s", (user_id,)
        )
        row = cur.fetchone()
        if not row:
            return jsonify({"error": "User not found"}), 404
        return jsonify(
            {"id": row[0], "username": row[1], "created_at": str(row[2])}
        ), 200
    finally:
        conn.close()


@app.route("/api/me/password", methods=["PUT"])
@jwt_required()
def change_password():
    user_id = int(get_jwt_identity())
    data = request.get_json(silent=True) or {}
    old_pw = (data.get("old_password") or "").strip()
    new_pw = (data.get("new_password") or "").strip()
    if not old_pw or not new_pw:
        return jsonify({"error": "Old and new passwords are required"}), 400
    conn = get_conn()
    try:
        cur = conn.cursor()
        ensure_tables(cur)
        cur.execute("SELECT password_hash FROM users WHERE id = %s", (user_id,))
        row = cur.fetchone()
        if not row or not check_password_hash(row[0], old_pw):
            return jsonify({"error": "Current password is incorrect"}), 401
        cur.execute(
            "UPDATE users SET password_hash = %s WHERE id = %s",
            (generate_password_hash(new_pw), user_id),
        )
        log_activity(cur, user_id, "password_change", "Password updated")
        conn.commit()
        return jsonify({"status": "password updated"}), 200
    finally:
        conn.close()


@app.route("/api/me", methods=["DELETE"])
@jwt_required()
def delete_me():
    user_id = int(get_jwt_identity())
    conn = get_conn()
    try:
        cur = conn.cursor()
        ensure_tables(cur)
        cur.execute("DELETE FROM users WHERE id = %s RETURNING id", (user_id,))
        row = cur.fetchone()
        if not row:
            conn.rollback()
            return jsonify({"error": "User not found"}), 404
        conn.commit()
        return jsonify({"deleted": row[0]}), 200
    finally:
        conn.close()


@app.route("/api/notes", methods=["GET"])
@jwt_required()
def list_notes():
    user_id = int(get_jwt_identity())
    q = (request.args.get("q") or "").strip()
    category = (request.args.get("category") or "").strip()
    sort = (request.args.get("sort") or "newest").strip().lower()
    archived_param = (request.args.get("archived") or "false").strip().lower()
    archived = archived_param in ("true", "1", "yes")
    try:
        page = max(1, int(request.args.get("page", 1)))
    except ValueError:
        page = 1
    try:
        limit = max(1, min(100, int(request.args.get("limit", 12))))
    except ValueError:
        limit = 12

    where = "WHERE user_id = %s AND archived = %s"
    params = [user_id, archived]
    if q:
        where += " AND (title ILIKE %s OR content ILIKE %s OR tags ILIKE %s)"
        like = f"%{q}%"
        params.extend([like, like, like])
    if category and category != "All":
        where += " AND category = %s"
        params.append(category)

    order_map = {
        "newest": "pinned DESC, updated_at DESC, id DESC",
        "oldest": "pinned DESC, created_at ASC, id ASC",
        "title": "pinned DESC, title ASC, id DESC",
    }
    order_by = order_map.get(sort, order_map["newest"])
    offset = (page - 1) * limit

    conn = get_conn()
    try:
        cur = conn.cursor()
        ensure_tables(cur)
        cur.execute(f"SELECT COUNT(*) FROM notes {where}", tuple(params))
        total = cur.fetchone()[0]
        cur.execute(
            f"SELECT id, title, content, category, tags, pinned, archived, "
            f"created_at, updated_at FROM notes {where} ORDER BY {order_by} "
            f"LIMIT %s OFFSET %s",
            tuple(params + [limit, offset]),
        )
        rows = cur.fetchall()
        pages = max(1, math.ceil(total / limit)) if total else 1
        return jsonify(
            {
                "items": [_note_dict(r) for r in rows],
                "total": total,
                "page": page,
                "pages": pages,
            }
        ), 200
    finally:
        conn.close()


@app.route("/api/notes", methods=["POST"])
@jwt_required()
def create_note():
    user_id = int(get_jwt_identity())
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    content = (data.get("content") or "").strip()
    category = (data.get("category") or "General").strip() or "General"
    tags = (data.get("tags") or "").strip()
    if not title or not content:
        return jsonify({"error": "Title and content are required"}), 400
    conn = get_conn()
    try:
        cur = conn.cursor()
        ensure_tables(cur)
        cur.execute(
            "INSERT INTO notes (user_id, title, content, category, tags) "
            "VALUES (%s, %s, %s, %s, %s) "
            "RETURNING id, title, content, category, tags, pinned, archived, created_at, updated_at",
            (user_id, title, content, category, tags),
        )
        r = cur.fetchone()
        log_activity(cur, user_id, "note_create", f"Created note: {title}")
        conn.commit()
        return jsonify(_note_dict(r)), 201
    finally:
        conn.close()


@app.route("/api/notes/<int:note_id>", methods=["GET"])
@jwt_required()
def get_note(note_id):
    user_id = int(get_jwt_identity())
    conn = get_conn()
    try:
        cur = conn.cursor()
        ensure_tables(cur)
        cur.execute(
            "SELECT id, title, content, category, tags, pinned, archived, created_at, updated_at "
            "FROM notes WHERE id = %s AND user_id = %s",
            (note_id, user_id),
        )
        r = cur.fetchone()
        if not r:
            return jsonify({"error": "Note not found"}), 404
        return jsonify(_note_dict(r)), 200
    finally:
        conn.close()


@app.route("/api/notes/<int:note_id>", methods=["PUT"])
@jwt_required()
def update_note(note_id):
    user_id = int(get_jwt_identity())
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    content = (data.get("content") or "").strip()
    category = (data.get("category") or "General").strip() or "General"
    tags = (data.get("tags") or "").strip()
    if not title or not content:
        return jsonify({"error": "Title and content are required"}), 400
    conn = get_conn()
    try:
        cur = conn.cursor()
        ensure_tables(cur)
        cur.execute(
            "UPDATE notes SET title = %s, content = %s, category = %s, tags = %s, "
            "updated_at = NOW() WHERE id = %s AND user_id = %s "
            "RETURNING id, title, content, category, tags, pinned, archived, created_at, updated_at",
            (title, content, category, tags, note_id, user_id),
        )
        r = cur.fetchone()
        if not r:
            conn.rollback()
            return jsonify({"error": "Note not found"}), 404
        log_activity(cur, user_id, "note_update", f"Updated note: {title}")
        conn.commit()
        return jsonify(_note_dict(r)), 200
    finally:
        conn.close()


@app.route("/api/notes/<int:note_id>/pin", methods=["POST"])
@jwt_required()
def toggle_pin(note_id):
    user_id = int(get_jwt_identity())
    conn = get_conn()
    try:
        cur = conn.cursor()
        ensure_tables(cur)
        cur.execute(
            "UPDATE notes SET pinned = NOT pinned, updated_at = NOW() "
            "WHERE id = %s AND user_id = %s "
            "RETURNING id, title, content, category, tags, pinned, archived, created_at, updated_at",
            (note_id, user_id),
        )
        r = cur.fetchone()
        if not r:
            conn.rollback()
            return jsonify({"error": "Note not found"}), 404
        conn.commit()
        return jsonify(_note_dict(r)), 200
    finally:
        conn.close()


@app.route("/api/notes/<int:note_id>/archive", methods=["POST"])
@jwt_required()
def toggle_archive(note_id):
    user_id = int(get_jwt_identity())
    conn = get_conn()
    try:
        cur = conn.cursor()
        ensure_tables(cur)
        cur.execute(
            "UPDATE notes SET archived = NOT archived, updated_at = NOW() "
            "WHERE id = %s AND user_id = %s "
            "RETURNING id, title, content, category, tags, pinned, archived, created_at, updated_at",
            (note_id, user_id),
        )
        r = cur.fetchone()
        if not r:
            conn.rollback()
            return jsonify({"error": "Note not found"}), 404
        conn.commit()
        return jsonify(_note_dict(r)), 200
    finally:
        conn.close()


@app.route("/api/notes/<int:note_id>", methods=["DELETE"])
@jwt_required()
def delete_note(note_id):
    user_id = int(get_jwt_identity())
    conn = get_conn()
    try:
        cur = conn.cursor()
        ensure_tables(cur)
        cur.execute(
            "DELETE FROM notes WHERE id = %s AND user_id = %s RETURNING id, title",
            (note_id, user_id),
        )
        r = cur.fetchone()
        if not r:
            conn.rollback()
            return jsonify({"error": "Note not found"}), 404
        log_activity(cur, user_id, "note_delete", f"Deleted note: {r[1]}")
        conn.commit()
        return jsonify({"deleted": r[0]}), 200
    finally:
        conn.close()


@app.route("/api/export", methods=["GET"])
@jwt_required()
def export_notes():
    user_id = int(get_jwt_identity())
    conn = get_conn()
    try:
        cur = conn.cursor()
        ensure_tables(cur)
        cur.execute(
            "SELECT id, title, content, category, tags, pinned, archived, created_at, updated_at "
            "FROM notes WHERE user_id = %s ORDER BY pinned DESC, updated_at DESC",
            (user_id,),
        )
        notes = [_note_dict(r) for r in cur.fetchall()]
        return Response(
            json.dumps(notes, indent=2),
            mimetype="application/json",
            headers={"Content-Disposition": "attachment; filename=notes.json"},
        )
    finally:
        conn.close()


@app.route("/api/activity", methods=["GET"])
@jwt_required()
def get_activity():
    user_id = int(get_jwt_identity())
    conn = get_conn()
    try:
        cur = conn.cursor()
        ensure_tables(cur)
        cur.execute(
            "SELECT id, action, detail, created_at FROM activity "
            "WHERE user_id = %s ORDER BY id DESC LIMIT 20",
            (user_id,),
        )
        rows = cur.fetchall()
        return jsonify(
            [
                {"id": r[0], "action": r[1], "detail": r[2], "created_at": str(r[3])}
                for r in rows
            ]
        ), 200
    finally:
        conn.close()


@app.route("/api/stats", methods=["GET"])
def stats():
    conn = get_conn()
    try:
        cur = conn.cursor()
        ensure_tables(cur)
        cur.execute("SELECT COUNT(*) FROM users")
        total_users = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM notes")
        total_notes = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM visits")
        total_visits = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM notes WHERE pinned = TRUE")
        pinned_count = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM notes WHERE archived = TRUE")
        archived_count = cur.fetchone()[0]
        cur.execute(
            "SELECT category, COUNT(*) FROM notes GROUP BY category ORDER BY category"
        )
        per_category = {row[0]: row[1] for row in cur.fetchall()}
        return jsonify(
            {
                "total_users": total_users,
                "total_notes": total_notes,
                "total_visits": total_visits,
                "pinned": pinned_count,
                "archived": archived_count,
                "notes_per_category": per_category,
            }
        ), 200
    finally:
        conn.close()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
