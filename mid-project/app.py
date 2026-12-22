import os, socket
from flask import Flask
import psycopg2

app = Flask(__name__)

def get_conn():
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "db"),
        dbname=os.getenv("DB_NAME", "appdb"),
        user=os.getenv("DB_USER", "appuser"),
        password=os.getenv("DB_PASS", "apppass"),
        connect_timeout=3,
    )

@app.route("/")
def home():
    try:
        conn = get_conn()
        cur = conn.cursor()
        cur.execute("CREATE TABLE IF NOT EXISTS visits (id SERIAL PRIMARY KEY, ts TIMESTAMP DEFAULT NOW())")
        cur.execute("INSERT INTO visits DEFAULT VALUES")
        cur.execute("SELECT COUNT(*) FROM visits")
        count = cur.fetchone()[0]
        conn.commit()
        conn.close()
    except Exception:
        count = "DB not connected"
    return f"""
    <html><body style="font-family:Arial;text-align:center;margin-top:60px">
    <h1 id="title">DevOps Mid Exam - Muhammad Muneeb Azhar (SP23-BSE-125)</h1>
    <p id="visits">Total visits: {count}</p>
    <p id="host">Served by container: {socket.gethostname()}</p>
    </body></html>"""

@app.route("/health")
def health():
    return "OK", 200

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
