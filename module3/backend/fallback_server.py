"""Lightweight fallback backend for Module 3 (AI Interview).

The full Module 3 implementation depends on heavier ML/OpenAI components.
For local demo/dev environments, this fallback keeps the frontend functional
by serving the minimal HTTP contract the UI expects.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import time
import uuid
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse


DB_FILE = "module3_fallback.db"


QUESTIONS = [
    {
        "text": "Explain the difference between an INNER JOIN and a LEFT JOIN in SQL.",
        "skill": "SQL",
        "category": "technical",
        "source_title": "SQL Joins (Basics)",
        "source_url": "https://example.com/sql-joins",
        "source_author": "HCL Demo",
        "source_license": "Demo",
    },
    {
        "text": "What is REST and what are common HTTP methods used in REST APIs?",
        "skill": "REST",
        "category": "technical",
        "source_title": "REST Overview",
        "source_url": "https://example.com/rest",
        "source_author": "HCL Demo",
        "source_license": "Demo",
    },
    {
        "text": "Tell me about a time you had to debug a production issue. What was your approach?",
        "skill": "Communication",
        "category": "behavioral",
        "source_title": "Behavioral Interview",
        "source_url": "https://example.com/behavioral",
        "source_author": "HCL Demo",
        "source_license": "Demo",
    },
]


def _db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS sessions (
          session_id TEXT PRIMARY KEY,
          created_at INTEGER NOT NULL,
          candidate_id TEXT,
          name TEXT,
          job_title TEXT,
          idx INTEGER NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS answers (
          session_id TEXT NOT NULL,
          q_num INTEGER NOT NULL,
          answer TEXT NOT NULL,
          created_at INTEGER NOT NULL,
          PRIMARY KEY (session_id, q_num)
        )
        """
    )
    return conn


def _json(handler: BaseHTTPRequestHandler, status: int, payload: object) -> None:
    body = json.dumps(payload).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json")
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("Access-Control-Allow-Origin", "*")
    handler.send_header("Access-Control-Allow-Methods", "GET,POST,OPTIONS")
    handler.send_header("Access-Control-Allow-Headers", "Content-Type")
    handler.end_headers()
    handler.wfile.write(body)


def _question_payload(idx: int) -> dict:
    total = len(QUESTIONS)
    q = QUESTIONS[idx]
    return {
        "text": q["text"],
        "skill": q["skill"],
        "category": q["category"],
        "number": idx + 1,
        "total": total,
        "source_title": q.get("source_title"),
        "source_url": q.get("source_url"),
        "source_author": q.get("source_author"),
        "source_license": q.get("source_license"),
    }


def _result_for(session_id: str) -> dict:
    conn = _db()
    rows = conn.execute(
        "SELECT q_num, answer FROM answers WHERE session_id = ? ORDER BY q_num",
        (session_id,),
    ).fetchall()
    conn.close()

    answered = len(rows)
    total = len(QUESTIONS)
    score = min(100, int((answered / max(1, total)) * 100))
    return {
        "session_id": session_id,
        "completed": True,
        "score": score,
        "summary": "Fallback interview completed (demo scoring).",
        "answers": [{"q_num": r["q_num"], "answer": r["answer"]} for r in rows],
    }


class Handler(BaseHTTPRequestHandler):
    server_version = "module3-fallback/0.1"

    def do_OPTIONS(self):  # noqa: N802
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET,POST,OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):  # noqa: N802
        path = urlparse(self.path).path

        if path == "/health":
            return _json(self, 200, {"status": "ok", "module": "module3", "mode": "fallback"})

        if path.startswith("/interview/") and path.endswith("/result"):
            session_id = path.split("/")[2]
            return _json(self, 200, _result_for(session_id))

        if path == "/module3/admin/results":
            return _json(self, 200, [])

        return _json(self, 404, {"message": "Not Found"})

    def do_POST(self):  # noqa: N802
        path = urlparse(self.path).path
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""

        if path == "/interview/start":
            try:
                payload = json.loads(raw.decode("utf-8") or "{}")
            except Exception:
                payload = {}
            session_id = f"M3-{uuid.uuid4().hex[:10].upper()}"
            conn = _db()
            conn.execute(
                "INSERT OR REPLACE INTO sessions(session_id, created_at, candidate_id, name, job_title, idx) VALUES (?,?,?,?,?,?)",
                (
                    session_id,
                    int(time.time()),
                    payload.get("candidate_id"),
                    payload.get("name"),
                    payload.get("job_title"),
                    0,
                ),
            )
            conn.commit()
            conn.close()
            return _json(self, 200, {"session_id": session_id, "question": _question_payload(0)})

        if path.startswith("/interview/") and path.endswith("/answer"):
            session_id = path.split("/")[2]
            try:
                payload = json.loads(raw.decode("utf-8") or "{}")
            except Exception:
                payload = {}
            answer = (payload.get("answer") or "").strip()

            conn = _db()
            row = conn.execute("SELECT idx FROM sessions WHERE session_id = ?", (session_id,)).fetchone()
            if not row:
                conn.close()
                return _json(self, 404, {"message": "Unknown session"})
            idx = int(row["idx"])

            conn.execute(
                "INSERT OR REPLACE INTO answers(session_id, q_num, answer, created_at) VALUES (?,?,?,?)",
                (session_id, idx + 1, answer, int(time.time())),
            )

            next_idx = idx + 1
            completed = next_idx >= len(QUESTIONS)
            if completed:
                conn.execute("UPDATE sessions SET idx = ? WHERE session_id = ?", (next_idx, session_id))
                conn.commit()
                conn.close()
                return _json(self, 200, {"completed": True, "result": _result_for(session_id)})

            conn.execute("UPDATE sessions SET idx = ? WHERE session_id = ?", (next_idx, session_id))
            conn.commit()
            conn.close()
            return _json(self, 200, {"completed": False, "question": _question_payload(next_idx)})

        if path.startswith("/interview/") and path.endswith("/finish"):
            session_id = path.split("/")[2]
            return _json(self, 200, _result_for(session_id))

        if path == "/transcribe":
            # Frontend expects { text: "..." }
            return _json(self, 200, {"text": "(fallback) transcription not available"})

        return _json(self, 404, {"message": "Not Found"})


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8003)
    args = parser.parse_args()

    httpd = HTTPServer((args.host, args.port), Handler)
    print(f"Module3 fallback listening on http://{args.host}:{args.port}")
    httpd.serve_forever()


if __name__ == "__main__":
    main()

