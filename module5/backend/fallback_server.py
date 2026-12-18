from __future__ import annotations

import json
import random
import sqlite3
import string
import uuid
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

DB_PATH = Path(__file__).with_name('hcl_module5.db')

# Keep in step with routers/jobs.py SUPPORTED_SKILLS.
SUPPORTED_SKILLS = [
    'Python', 'SQL', 'Java', 'JavaScript', 'C++',
    'Data Structures', 'Algorithms', 'OOP', 'OS', 'Networks', 'Machine Learning',
]


def _generate_candidate_id() -> str:
    suffix = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
    return f"CAND-{suffix}"


def _dedupe(values: list[str]) -> list[str]:
    seen: set[str] = set()
    output: list[str] = []
    for value in values:
        lowered = (value or '').strip().lower()
        if not lowered or lowered in seen:
            continue
        seen.add(lowered)
        output.append((value or '').strip())
    return output


def _ensure_schema() -> None:
    with sqlite3.connect(DB_PATH) as con:
        con.execute(
            """
            create table if not exists m5_jobs (
              id text primary key,
              title text,
              company text,
              description text,
              required_skills text,
              difficulty text,
              num_questions integer,
              is_active integer,
              created_at text
            )
            """
        )
        con.execute(
            """
            create table if not exists m5_applications (
              id text primary key,
              candidate_id text unique not null,
              job_id text not null,
              name text,
              email text,
              cv_data text,
              merged_skills text,
              applied_at text,
              hr_decision text,
              hr_note text
            )
            """
        )

        con.execute(
            """
            create table if not exists m5_reports (
              candidate_id text primary key,
              report_json text not null,
              created_at text
            )
            """
        )

        con.row_factory = sqlite3.Row
        job_count = con.execute('select count(*) as c from m5_jobs').fetchone()['c']
        if int(job_count or 0) == 0:
            now = datetime.utcnow().isoformat() + 'Z'
            seed_jobs = [
                {
                    'id': 'SQL',
                    'title': 'SQL Developer',
                    'company': 'HCL Technologies',
                    'description': 'CRUD Operations',
                    'required_skills': json.dumps(['SQL']),
                    'difficulty': 'easy',
                    'num_questions': 5,
                },
                {
                    'id': 'JAVA',
                    'title': 'Java',
                    'company': 'HCL Technologies',
                    'description': 'Java basics',
                    'required_skills': json.dumps(['Java', 'SQL']),
                    'difficulty': 'medium',
                    'num_questions': 10,
                },
                {
                    'id': 'PY',
                    'title': 'Python Developer',
                    'company': 'HCL Technologies',
                    'description': 'Python with DB',
                    'required_skills': json.dumps(['SQL', 'Python']),
                    'difficulty': 'medium',
                    'num_questions': 5,
                },
            ]
            con.executemany(
                """
                insert into m5_jobs (
                  id, title, company, description, required_skills, difficulty, num_questions, is_active, created_at
                ) values (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        job['id'],
                        job['title'],
                        job['company'],
                        job['description'],
                        job['required_skills'],
                        job['difficulty'],
                        job['num_questions'],
                        1,
                        now,
                    )
                    for job in seed_jobs
                ],
            )
        con.commit()


def _job_from_row(row: sqlite3.Row) -> dict:
    try:
        required_skills = json.loads(row['required_skills'] or '[]')
    except json.JSONDecodeError:
        required_skills = []

    try:
        num_questions = int(row['num_questions'] or 0)
    except (TypeError, ValueError):
        num_questions = 0

    return {
        'id': row['id'],
        'title': row['title'],
        'company': row['company'],
        'description': row['description'],
        'required_skills': required_skills,
        'difficulty': row['difficulty'] or 'medium',
        'num_questions': num_questions,
        'is_active': bool(row['is_active']),
    }


def _application_from_row(row: sqlite3.Row) -> dict:
    def load_json(value: str | None, fallback):
        if not value:
            return fallback
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return fallback

    return {
        'candidate_id': row['candidate_id'],
        'job_id': row['job_id'],
        'name': row['name'] or '',
        'email': row['email'] or '',
        'cv_data': load_json(row['cv_data'], None),
        'merged_skills': load_json(row['merged_skills'], []),
        'applied_at': row['applied_at'] or '',
        'hr_decision': row['hr_decision'] or 'pending',
        'hr_note': row['hr_note'] or '',
    }


def _recommendation(final_score: float | None) -> tuple[str, str]:
    if final_score is None:
        return ('pending', 'Pending')
    if final_score >= 75:
        return ('strong_hire', 'Strong Hire')
    if final_score >= 60:
        return ('hire', 'Hire')
    if final_score >= 45:
        return ('borderline', 'Borderline')
    return ('no_hire', 'No Hire')


class Handler(BaseHTTPRequestHandler):
    server_version = 'module5-fallback/0.2'

    def _cors(self) -> None:
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.send_header('Access-Control-Allow-Methods', 'GET,POST,PATCH,DELETE,OPTIONS')

    def _send_json(self, status: int, payload) -> None:
        body = json.dumps(payload).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self._cors()
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict:
        length = int(self.headers.get('Content-Length') or 0)
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        try:
            return json.loads(raw.decode('utf-8') or '{}')
        except Exception:
            return {}

    def do_OPTIONS(self):  # noqa: N802
        self.send_response(204)
        self._cors()
        self.end_headers()

    def do_GET(self):  # noqa: N802
        path = urlparse(self.path).path.rstrip('/')
        if path == '':
            path = '/'

        if path == '/health':
            self._send_json(200, {'status': 'ok'})
            return

        if path == '/jobs':
            with sqlite3.connect(DB_PATH) as con:
                con.row_factory = sqlite3.Row
                rows = con.execute(
                    "select * from m5_jobs where coalesce(is_active, 0) = 1 order by created_at desc"
                ).fetchall()
            self._send_json(200, [_job_from_row(r) for r in rows])
            return

        if path.startswith('/jobs/'):
            parts = path.split('/')
            if len(parts) == 3:
                job_id = parts[2]
                with sqlite3.connect(DB_PATH) as con:
                    con.row_factory = sqlite3.Row
                    row = con.execute('select * from m5_jobs where id = ?', (job_id,)).fetchone()
                if not row:
                    self._send_json(404, {'detail': 'Job not found'})
                    return
                self._send_json(200, _job_from_row(row))
                return

        if path.startswith('/applications/'):
            parts = path.split('/')
            if len(parts) == 3:
                candidate_id = parts[2]
                with sqlite3.connect(DB_PATH) as con:
                    con.row_factory = sqlite3.Row
                    row = con.execute(
                        'select * from m5_applications where candidate_id = ?',
                        (candidate_id,),
                    ).fetchone()
                if not row:
                    self._send_json(404, {'detail': 'Application not found'})
                    return
                self._send_json(200, _application_from_row(row))
                return

            if len(parts) == 4 and parts[3] == 'status':
                candidate_id = parts[2]
                with sqlite3.connect(DB_PATH) as con:
                    con.row_factory = sqlite3.Row
                    app_row = con.execute(
                        'select * from m5_applications where candidate_id = ?',
                        (candidate_id,),
                    ).fetchone()
                    if not app_row:
                        self._send_json(404, {'detail': 'Application not found'})
                        return
                    job_row = con.execute('select * from m5_jobs where id = ?', (app_row['job_id'],)).fetchone()
                    report_row = con.execute(
                        'select candidate_id from m5_reports where candidate_id = ?',
                        (candidate_id,),
                    ).fetchone()

                app_data = _application_from_row(app_row)
                job_data = _job_from_row(job_row) if job_row else None

                resume = {
                    'skills': app_data.get('merged_skills', []),
                    'difficulty': (job_data or {}).get('difficulty', 'medium'),
                    'num_questions': (job_data or {}).get('num_questions', 10),
                    'written_done': False,
                    'interview_done': False,
                    'coding_done': False,
                }

                stages = [
                    {
                        'id': 'cv',
                        'label': 'CV Scan',
                        'done': bool(app_data.get('cv_data')),
                    },
                    {
                        'id': 'written',
                        'label': 'Written Test',
                        'done': bool(resume.get('written_done')),
                    },
                    {
                        'id': 'interview',
                        'label': 'Interview',
                        'done': bool(resume.get('interview_done')),
                    },
                    {
                        'id': 'coding',
                        'label': 'Coding Test',
                        'done': bool(resume.get('coding_done')),
                    },
                    {
                        'id': 'final',
                        'label': 'Final Report',
                        'done': bool(report_row is not None),
                    },
                ]

                self._send_json(
                    200,
                    {
                        'candidate_id': app_data['candidate_id'],
                        'job_id': app_data['job_id'],
                        'job_title': (job_data or {}).get('title', ''),
                        'company': (job_data or {}).get('company', ''),
                        'name': app_data['name'],
                        'email': app_data['email'],
                        'hr_decision': app_data['hr_decision'],
                        'resume': resume,
                        'stages': stages,
                    },
                )
                return

        if path.startswith('/module5/report/'):
            parts = path.split('/')
            if len(parts) == 4:
                candidate_id = parts[3]
                with sqlite3.connect(DB_PATH) as con:
                    con.row_factory = sqlite3.Row
                    row = con.execute(
                        'select report_json from m5_reports where candidate_id = ?',
                        (candidate_id,),
                    ).fetchone()
                if not row:
                    self._send_json(404, {'detail': 'Report not found'})
                    return
                try:
                    payload = json.loads(row['report_json'] or '{}')
                except json.JSONDecodeError:
                    payload = {}
                self._send_json(200, payload)
                return

        if path == '/module5/admin/reports':
            with sqlite3.connect(DB_PATH) as con:
                con.row_factory = sqlite3.Row
                rows = con.execute('select report_json from m5_reports order by created_at desc').fetchall()
            reports = []
            for r in rows:
                try:
                    reports.append(json.loads(r['report_json'] or '{}'))
                except json.JSONDecodeError:
                    continue
            self._send_json(200, reports)
            return

        if path == '/module5/admin/applications':
            with sqlite3.connect(DB_PATH) as con:
                con.row_factory = sqlite3.Row
                rows = con.execute('select * from m5_applications order by applied_at desc').fetchall()
            self._send_json(
                200,
                [
                    {
                        'candidate_id': r['candidate_id'],
                        'job_id': r['job_id'],
                        'name': r['name'] or '',
                        'email': r['email'] or '',
                        'hr_decision': r['hr_decision'] or 'pending',
                        'applied_at': r['applied_at'] or '',
                    }
                    for r in rows
                ],
            )
            return

        self._send_json(404, {'detail': 'Not found'})

    def do_POST(self):  # noqa: N802
        path = urlparse(self.path).path.rstrip('/')
        if path == '':
            path = '/'

        if path == '/jobs':
            # Create a job posting (HR "Post Job"). Mirrors routers/jobs.py create_job.
            body = self._read_json()
            title = (body.get('title') or '').strip()
            if not title:
                self._send_json(400, {'detail': 'title is required'})
                return
            skills = [s for s in (body.get('required_skills') or []) if s in SUPPORTED_SKILLS]
            try:
                num_questions = int(body.get('num_questions') or 10)
            except (TypeError, ValueError):
                num_questions = 10
            job = {
                'id': uuid.uuid4().hex[:8].upper(),
                'title': title,
                'company': (body.get('company') or 'HCL Technologies').strip(),
                'description': body.get('description') or '',
                'required_skills': skills,
                'difficulty': body.get('difficulty') or 'medium',
                'num_questions': num_questions,
                'is_active': True,
                'created_at': datetime.utcnow().isoformat(),
            }
            with sqlite3.connect(DB_PATH) as con:
                con.execute(
                    """
                    insert into m5_jobs (
                      id, title, company, description, required_skills, difficulty, num_questions, is_active, created_at
                    ) values (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        job['id'], job['title'], job['company'], job['description'],
                        json.dumps(job['required_skills']), job['difficulty'],
                        job['num_questions'], 1, job['created_at'],
                    ),
                )
                con.commit()
            self._send_json(200, job)
            return

        if path == '/module5/report':
            body = self._read_json()
            candidate_id = (body.get('candidate_id') or '').strip().upper()
            if not candidate_id:
                self._send_json(400, {'detail': 'candidate_id is required'})
                return

            with sqlite3.connect(DB_PATH) as con:
                con.row_factory = sqlite3.Row
                app_row = con.execute(
                    'select * from m5_applications where candidate_id = ?',
                    (candidate_id,),
                ).fetchone()
                if not app_row:
                    self._send_json(404, {'detail': 'Application not found'})
                    return

                job_row = con.execute('select * from m5_jobs where id = ?', (app_row['job_id'],)).fetchone()

            app_data = _application_from_row(app_row)
            job_data = _job_from_row(job_row) if job_row else {}

            cv_data = body.get('cv_data')
            behavior_score = body.get('behavior_score')
            try:
                behavior_score = float(behavior_score) if behavior_score is not None else None
            except (TypeError, ValueError):
                behavior_score = None

            cv_score = 60.0 if cv_data else None
            available_scores = [s for s in (cv_score, behavior_score) if isinstance(s, (int, float))]
            final_score = round(sum(available_scores) / len(available_scores), 2) if available_scores else None
            recommendation, recommendation_label = _recommendation(final_score)

            now = datetime.utcnow().isoformat() + 'Z'
            report = {
                'candidate_id': candidate_id,
                'name': (body.get('name') or app_data.get('name') or '').strip(),
                'email': (body.get('email') or app_data.get('email') or '').strip(),
                'job_title': job_data.get('title', ''),
                'company': job_data.get('company', ''),
                'hr_decision': app_data.get('hr_decision', 'pending'),
                'created_at': now,
                'recommendation': recommendation,
                'recommendation_label': recommendation_label,
                'behavior_score': behavior_score,
                'cv_score': cv_score,
                'written_score': None,
                'interview_score': None,
                'coding_score': None,
                'final_score': final_score,
                'scores': {
                    'cv': cv_score,
                    'written': None,
                    'interview': None,
                    'behavior': behavior_score,
                    'coding': None,
                    'final': final_score,
                },
                'cv_data': cv_data,
            }

            with sqlite3.connect(DB_PATH) as con:
                con.execute(
                    """
                    insert into m5_reports (candidate_id, report_json, created_at)
                    values (?, ?, ?)
                    on conflict(candidate_id) do update set
                      report_json = excluded.report_json,
                      created_at = excluded.created_at
                    """,
                    (candidate_id, json.dumps(report), now),
                )
                con.commit()

            self._send_json(200, report)
            return

        if path.startswith('/jobs/') and path.endswith('/apply'):
            parts = path.split('/')
            if len(parts) != 4:
                self._send_json(404, {'detail': 'Not found'})
                return

            job_id = parts[2]
            body = self._read_json()
            name = (body.get('name') or '').strip()
            email = (body.get('email') or '').strip()
            cv_data = body.get('cv_data')

            cv_skills: list[str] = []
            if isinstance(cv_data, dict):
                skills = cv_data.get('skills')
                if isinstance(skills, list):
                    cv_skills = [str(s).strip() for s in skills if str(s).strip()]

            with sqlite3.connect(DB_PATH) as con:
                con.row_factory = sqlite3.Row
                job_row = con.execute('select * from m5_jobs where id = ?', (job_id,)).fetchone()
                if not job_row:
                    self._send_json(404, {'detail': 'Job not found'})
                    return

                job_data = _job_from_row(job_row)
                merged_skills = _dedupe(list(job_data.get('required_skills') or []) + cv_skills)

                candidate_id = _generate_candidate_id()
                con.execute(
                    """
                    insert into m5_applications (
                      id, candidate_id, job_id, name, email, cv_data, merged_skills, applied_at, hr_decision, hr_note
                    ) values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        str(uuid.uuid4()),
                        candidate_id,
                        job_id,
                        name,
                        email,
                        json.dumps(cv_data) if cv_data is not None else None,
                        json.dumps(merged_skills),
                        datetime.utcnow().isoformat() + 'Z',
                        'pending',
                        '',
                    ),
                )
                con.commit()

            self._send_json(
                200,
                {
                    'candidate_id': candidate_id,
                    'job_id': job_id,
                    'job_title': job_data.get('title', ''),
                    'name': name,
                    'email': email,
                    'merged_skills': merged_skills,
                    'difficulty': job_data.get('difficulty', 'medium'),
                    'num_questions': job_data.get('num_questions', 10),
                },
            )
            return

        self._send_json(404, {'detail': 'Not found'})

    def do_PATCH(self):  # noqa: N802
        path = urlparse(self.path).path.rstrip('/')
        if path == '':
            path = '/'

        if path.startswith('/jobs/'):
            parts = path.split('/')
            if len(parts) == 3:
                job_id = parts[2]
                with sqlite3.connect(DB_PATH) as con:
                    con.row_factory = sqlite3.Row
                    row = con.execute('select * from m5_jobs where id = ?', (job_id,)).fetchone()
                    if not row:
                        self._send_json(404, {'detail': 'Job not found'})
                        return
                    new_value = 0 if bool(row['is_active']) else 1
                    con.execute('update m5_jobs set is_active = ? where id = ?', (new_value, job_id))
                    con.commit()
                    updated = con.execute('select * from m5_jobs where id = ?', (job_id,)).fetchone()
                self._send_json(200, _job_from_row(updated))
                return

        if path.startswith('/applications/') and path.endswith('/decision'):
            parts = path.split('/')
            if len(parts) != 4:
                self._send_json(404, {'detail': 'Not found'})
                return
            candidate_id = parts[2]
            body = self._read_json()
            decision = (body.get('decision') or 'pending').strip().lower()
            if decision not in {'pending', 'approved', 'rejected'}:
                self._send_json(400, {'detail': 'Invalid decision'})
                return
            note = (body.get('note') or '').strip()

            with sqlite3.connect(DB_PATH) as con:
                con.row_factory = sqlite3.Row
                row = con.execute(
                    'select * from m5_applications where candidate_id = ?',
                    (candidate_id,),
                ).fetchone()
                if not row:
                    self._send_json(404, {'detail': 'Application not found'})
                    return
                con.execute(
                    'update m5_applications set hr_decision = ?, hr_note = ? where candidate_id = ?',
                    (decision, note, candidate_id),
                )
                con.commit()
                updated = con.execute(
                    'select * from m5_applications where candidate_id = ?',
                    (candidate_id,),
                ).fetchone()

            self._send_json(200, _application_from_row(updated))
            return

        self._send_json(404, {'detail': 'Not found'})

    def do_DELETE(self):  # noqa: N802
        path = urlparse(self.path).path.rstrip('/')
        if path == '':
            path = '/'

        if path.startswith('/applications/'):
            parts = path.split('/')
            if len(parts) == 3:
                candidate_id = parts[2]
                with sqlite3.connect(DB_PATH) as con:
                    con.execute('delete from m5_applications where candidate_id = ?', (candidate_id,))
                    con.commit()
                self._send_json(200, {'status': 'deleted'})
                return

        self._send_json(404, {'detail': 'Not found'})

    def log_message(self, fmt, *args):
        return


def main() -> None:
    _ensure_schema()
    ThreadingHTTPServer(('0.0.0.0', 8005), Handler).serve_forever()


if __name__ == '__main__':
    main()
