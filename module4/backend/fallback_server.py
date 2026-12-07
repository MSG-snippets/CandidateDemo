"""Lightweight fallback backend for Module 4 (Coding Test).

The full Module 4 backend integrates with a code execution engine and
optionally OpenAI-powered grading. For local demo/dev environments, this
fallback serves a minimal contract so the frontend coding UI works.
"""

from __future__ import annotations

import argparse
import json
import time
import uuid
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse


LANGUAGES = [
    {"id": 71, "name": "Python 3", "ext": "py"},
    {"id": 63, "name": "JavaScript", "ext": "js"},
    {"id": 62, "name": "Java", "ext": "java"},
    {"id": 54, "name": "C++", "ext": "cpp"},
]


PROBLEMS = [
    {
        "id": 1,
        "title": "Two Sum",
        "difficulty": "easy",
        "description": "Given an array of integers and a target, return indices of the two numbers such that they add up to the target.",
        "examples": [{"input": "nums=[2,7,11,15], target=9", "output": "[0,1]"}],
        "visible_test_cases": [
            {"input": "[2,7,11,15], 9", "expected_output": "[0, 1]"},
            {"input": "[3,2,4], 6", "expected_output": "[1, 2]"},
        ],
    },
    {
        "id": 2,
        "title": "Reverse String",
        "difficulty": "easy",
        "description": "Write a function that reverses a string.",
        "examples": [{"input": "'hello'", "output": "'olleh'"}],
        "visible_test_cases": [
            {"input": "hello", "expected_output": "olleh"},
            {"input": "abcd", "expected_output": "dcba"},
        ],
    },
    {
        "id": 3,
        "title": "Valid Parentheses",
        "difficulty": "medium",
        "description": "Given a string containing just '()[]{}', determine if the input string is valid.",
        "examples": [{"input": "()[]{}", "output": "true"}],
        "visible_test_cases": [
            {"input": "()", "expected_output": "true"},
            {"input": "(]", "expected_output": "false"},
        ],
    },
]


STARTER_CODE = {
    "71": "def solve():\n    # TODO\n    pass\n",
    "63": "function solve() {\n  // TODO\n}\n",
    "62": "class Main {\n  public static void main(String[] args) {\n    // TODO\n  }\n}\n",
    "54": "#include <bits/stdc++.h>\nusing namespace std;\nint main(){\n  // TODO\n  return 0;\n}\n",
}


def _json(handler: BaseHTTPRequestHandler, status: int, payload: object) -> None:
    body = json.dumps(payload).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json")
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("Access-Control-Allow-Origin", "*")
    handler.send_header("Access-Control-Allow-Methods", "GET,POST,PATCH,OPTIONS")
    handler.send_header("Access-Control-Allow-Headers", "Content-Type")
    handler.end_headers()
    handler.wfile.write(body)


def _result(status: str, passed: int, total: int) -> dict:
    score = 0 if total <= 0 else int((passed / total) * 100)
    return {
        "status": status,
        "passed_tests": passed,
        "total_tests": total,
        "score": score,
        "time_taken_ms": 120,
        "language": "(fallback)",
        "test_results": [
            {
                "test_case_id": i + 1,
                "passed": i < passed,
                "hidden": False,
                "input": "(hidden in fallback)",
                "expected_output": "(hidden)",
                "actual_output": "ok" if i < passed else "wrong",
                "stderr": "",
                "compile_output": "",
            }
            for i in range(total)
        ],
    }


class Handler(BaseHTTPRequestHandler):
    server_version = "module4-fallback/0.1"

    def do_OPTIONS(self):  # noqa: N802
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET,POST,PATCH,OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):  # noqa: N802
        path = urlparse(self.path).path

        if path == "/health":
            return _json(self, 200, {"status": "ok", "module": "module4", "mode": "fallback"})

        if path == "/problems":
            listing = [{"id": p["id"], "title": p["title"], "difficulty": p["difficulty"]} for p in PROBLEMS]
            return _json(self, 200, listing)

        if path.startswith("/problems/"):
            try:
                prob_id = int(path.split("/")[2])
            except Exception:
                return _json(self, 400, {"message": "Invalid problem id"})
            prob = next((p for p in PROBLEMS if p["id"] == prob_id), None)
            if not prob:
                return _json(self, 404, {"message": "Not Found"})
            full = {
                **prob,
                "languages": LANGUAGES,
                "starter_code": STARTER_CODE,
                "source_title": "HCL Demo",
                "source_url": "https://example.com",
                "source_author": "HCL Demo",
                "source_license": "Demo",
            }
            return _json(self, 200, full)

        if path == "/module4/admin/results":
            return _json(self, 200, [])

        return _json(self, 404, {"message": "Not Found"})

    def do_POST(self):  # noqa: N802
        path = urlparse(self.path).path
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""

        if path == "/session/start":
            session_id = f"M4-{uuid.uuid4().hex[:10].upper()}"
            # For demo: always pick first 3 problems.
            return _json(self, 200, {"session_id": session_id, "problem_ids": [1, 2, 3]})

        if path.startswith("/problems/") and path.endswith("/run-custom"):
            # Custom run expects stdout/stderr/compile_output.
            return _json(
                self,
                200,
                {
                    "status": "Ran",
                    "stdout": "(fallback) custom run executed successfully\n",
                    "stderr": "",
                    "compile_output": "",
                },
            )

        if path.startswith("/problems/") and path.endswith("/run"):
            # For demo: pretend 1/2 tests passed.
            return _json(self, 200, _result(status="Partial", passed=1, total=2))

        if path.startswith("/problems/") and path.endswith("/submit"):
            # For demo: accept submissions after at least one attempt.
            try:
                payload = json.loads(raw.decode("utf-8") or "{}")
            except Exception:
                payload = {}
            _ = payload.get("candidate_id")
            return _json(self, 200, _result(status="Accepted", passed=2, total=2))

        return _json(self, 404, {"message": "Not Found"})


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8004)
    args = parser.parse_args()

    httpd = HTTPServer((args.host, args.port), Handler)
    print(f"Module4 fallback listening on http://{args.host}:{args.port}")
    httpd.serve_forever()


if __name__ == "__main__":
    main()

