import os
import socket
from flask import Flask, jsonify, request
from flask_cors import CORS
import psycopg2

app = Flask(__name__)
CORS(app)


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


@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"}), 200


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


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
