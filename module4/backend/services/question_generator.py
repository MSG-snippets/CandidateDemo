"""Generate skill-targeted coding problems, with the seeded bank as fallback."""
import copy
import json
import logging
import os
import uuid
from html.parser import HTMLParser

import httpx
import truststore

truststore.inject_into_ssl()

from openai import AsyncOpenAI
from dotenv import load_dotenv

logger = logging.getLogger(__name__)
load_dotenv()


def _extract_json_object(text: str) -> dict:
    candidate = (text or "").strip()
    if not candidate:
        return {}
    try:
        return json.loads(candidate)
    except json.JSONDecodeError:
        pass

    start = candidate.find("{")
    end = candidate.rfind("}")
    if start >= 0 and end > start:
        return json.loads(candidate[start : end + 1])
    raise


async def _ollama_chat_json(*, system: str, user: object, temperature: float) -> dict:
    base_url = (os.getenv("LLM_BASE_URL") or "http://localhost:11434").strip().rstrip("/")
    model = (os.getenv("LLM_MODEL") or "llama3.1:8b").strip()
    payload = {
        "model": model,
        "stream": False,
        "options": {"temperature": temperature},
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": json.dumps(user)},
        ],
    }
    async with httpx.AsyncClient(timeout=60.0) as client:
        resp = await client.post(f"{base_url}/api/chat", json=payload)
        resp.raise_for_status()
        data = resp.json()
    content = ((data.get("message") or {}).get("content") or "{}").strip()
    return _extract_json_object(content)


LANGUAGE_IDS = ("71", "63", "62", "54")
DIFFICULTIES = {"easy", "medium", "hard"}
STACK_EXCHANGE_API = "https://api.stackexchange.com/2.3"
SKILL_TAG_ALIASES = {
    "algorithms": "algorithm",
    "data structures": "data-structures",
    "machine learning": "machine-learning",
    "networks": "networking",
    "os": "operating-system",
}


class _HTMLText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        if data.strip():
            self.parts.append(data.strip())


def _plain_text(markup: str) -> str:
    parser = _HTMLText()
    parser.feed(markup)
    return " ".join(parser.parts)


async def fetch_skill_sources(skills: list[str], count: int) -> list[dict]:
    skill_pools = []
    async with httpx.AsyncClient(timeout=15) as client:
        for skill in skills[:count]:
            skill_tag = SKILL_TAG_ALIASES.get(skill.lower(), skill.lower().replace(" ", "-"))
            tags = [skill_tag]
            if skill_tag != "algorithm":
                tags.append("algorithm")
            candidates = []
            # Try the skill with the algorithm tag first, then the skill alone so niche skills still match.
            for tag_set in (tags, [skill_tag]):
                try:
                    response = await client.get(
                        f"{STACK_EXCHANGE_API}/search/advanced",
                        params={
                            "site": "stackoverflow",
                            "tagged": ";".join(tag_set),
                            "accepted": "True",
                            "sort": "votes",
                            "order": "desc",
                            "pagesize": 5,
                            "filter": "withbody",
                        },
                    )
                    response.raise_for_status()
                except httpx.HTTPError as error:
                    logger.warning("Stack Exchange search failed for %s: %s", skill, error)
                    break
                for question in response.json().get("items", []):
                    question_id = question.get("question_id")
                    if not question_id or not question.get("accepted_answer_id"):
                        continue
                    owner = question.get("owner", {})
                    candidates.append({
                        "question_id": str(question_id),
                        "accepted_answer_id": question["accepted_answer_id"],
                        "skill": skill,
                        "title": question.get("title", ""),
                        "body": _plain_text(question.get("body", ""))[:6000],
                        "url": question.get("link", ""),
                        "author": owner.get("display_name", "Stack Overflow contributor"),
                        "license": question.get("content_license", "CC BY-SA"),
                    })
                if candidates:
                    break
            # Original single-query version (no fallback to the skill-only tag):
            # response = await client.get(
            #     f"{STACK_EXCHANGE_API}/search/advanced",
            #     params={"site": "stackoverflow", "tagged": ";".join(tags), "accepted": "True",
            #             "sort": "votes", "order": "desc", "pagesize": 5, "filter": "withbody"},
            # )
            # response.raise_for_status()
            # candidates = []
            # for question in response.json().get("items", []):
            #     ...
            skill_pools.append(candidates)

        selected = []
        selected_ids = set()
        max_candidates = max((len(pool) for pool in skill_pools), default=0)
        for candidate_index in range(max_candidates):
            for pool in skill_pools:
                if candidate_index >= len(pool):
                    continue
                source = pool[candidate_index]
                if source["question_id"] in selected_ids:
                    continue
                selected.append(source)
                selected_ids.add(source["question_id"])
                if len(selected) >= count:
                    break
            if len(selected) >= count:
                break

        if not selected:
            return []

        answer_ids = ";".join(str(source["accepted_answer_id"]) for source in selected)
        response = await client.get(
            f"{STACK_EXCHANGE_API}/answers/{answer_ids}",
            params={
                "site": "stackoverflow",
                "sort": "votes",
                "order": "desc",
                "filter": "withbody",
            },
        )
        response.raise_for_status()
        answers = {answer["answer_id"]: answer for answer in response.json().get("items", [])}

    sources = []
    for source in selected:
        answer = answers.get(source["accepted_answer_id"])
        if not answer:
            continue
        answer_owner = answer.get("owner", {})
        source["answer"] = _plain_text(answer.get("body", ""))[:5000]
        source["answer_author"] = answer_owner.get("display_name", "Stack Overflow contributor")
        source["answer_license"] = answer.get("content_license", source["license"])
        source["answer_url"] = f"{source['url']}#{source['accepted_answer_id']}"
        sources.append(source)
    return sources


def _language_map_schema() -> dict:
    # Legacy fixed four-language schema; _problem_schema() overrides it per request.
    return {
        "type": "object",
        "additionalProperties": False,
        "properties": {language_id: {"type": "string"} for language_id in LANGUAGE_IDS},
        "required": list(LANGUAGE_IDS),
    }


def _language_code_list_schema(language_ids: list[str]) -> dict:
    return {
        "type": "array",
        "items": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "language_id": {"type": "string", "enum": language_ids},
                "code": {"type": "string"},
            },
            "required": ["language_id", "code"],
        },
    }


PROBLEM_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "title": {"type": "string"},
        "description": {"type": "string"},
        "difficulty": {"type": "string", "enum": ["easy", "medium", "hard"]},
        "source_question_id": {"type": "string"},
        "constraints": {"type": "string"},
        "examples": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {"input": {"type": "string"}, "output": {"type": "string"}},
                "required": ["input", "output"],
            },
        },
        "visible_test_cases": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "input": {"type": "string"},
                    "expected_output": {"type": "string"},
                },
                "required": ["input", "expected_output"],
            },
        },
        "hidden_test_cases": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "input": {"type": "string"},
                    "expected_output": {"type": "string"},
                },
                "required": ["input", "expected_output"],
            },
        },
        "starter_code": _language_map_schema(),
        "wrappers": _language_map_schema(),
    },
    "required": [
        "title",
        "description",
        "difficulty",
        "source_question_id",
        "constraints",
        "examples",
        "visible_test_cases",
        "hidden_test_cases",
        "starter_code",
        "wrappers",
    ],
}


def _problem_schema(language_ids: list[str]) -> dict:
    schema = copy.deepcopy(PROBLEM_SCHEMA)
    schema["properties"]["starter_code"] = _language_code_list_schema(language_ids)
    schema["properties"]["wrappers"] = _language_code_list_schema(language_ids)
    return schema


def _code_map(entries: object, language_ids: list[str]) -> dict:
    mapped = {}
    for entry in entries if isinstance(entries, list) else []:
        if (
            isinstance(entry, dict)
            and str(entry.get("language_id")) in language_ids
            and isinstance(entry.get("code"), str)
            and entry["code"].strip()
        ):
            mapped[str(entry["language_id"])] = entry["code"]
    if set(mapped) != set(language_ids):
        raise ValueError("Generated problem must provide code for every selected language")
    return mapped


def _validate_problem(item: object, source: dict, language_ids: list[str] | None = None) -> dict:
    language_ids = language_ids or list(LANGUAGE_IDS)
    if not isinstance(item, dict):
        raise ValueError("Generated problem must be an object")

    title = item.get("title")
    description = item.get("description")
    difficulty = item.get("difficulty")
    constraints = item.get("constraints")
    examples = item.get("examples")
    visible = item.get("visible_test_cases")
    hidden = item.get("hidden_test_cases")
    starter_code = item.get("starter_code")
    wrappers = item.get("wrappers")

    if not all(isinstance(value, str) and value.strip() for value in (title, description, constraints)):
        raise ValueError("Generated problem is missing title, description, or constraints")
    if difficulty not in DIFFICULTIES:
        raise ValueError("Generated problem has an unsupported difficulty")
    if not isinstance(examples, list) or not examples:
        raise ValueError("Generated problem must include examples")
    for example in examples:
        if not isinstance(example, dict) or not all(
            isinstance(example.get(field), str) and example[field].strip()
            for field in ("input", "output")
        ):
            raise ValueError("Generated example is incomplete")
    for cases in (visible, hidden):
        if not isinstance(cases, list) or len(cases) < 2:
            raise ValueError("Generated problem must include at least two visible and hidden tests")
        if not all(
            isinstance(case, dict)
            and isinstance(case.get("input"), str)
            and isinstance(case.get("expected_output"), str)
            for case in cases
        ):
            raise ValueError("Generated test case is incomplete")
    # Previously every problem had to carry code for exactly the four fixed languages:
    # for code_map in (starter_code, wrappers):
    #     if not isinstance(code_map, dict) or not all(
    #         isinstance(code_map.get(language_id), str) for language_id in LANGUAGE_IDS
    #     ):
    #         raise ValueError("Generated problem must support all configured languages")
    starter_code = _code_map(starter_code, language_ids)
    wrappers = _code_map(wrappers, language_ids)

    generated = bool(source.get("generated"))
    return {
        "id": f"ai-{uuid.uuid4()}",
        "title": title.strip(),
        "description": description.strip(),
        "difficulty": difficulty,
        "source_title": source["title"],
        "source_url": source["answer_url"],
        "source_author": "AI-generated" if generated else f"{source['author']}; accepted answer by {source['answer_author']}",
        "source_license": "" if generated else f"{source['license']} and {source['answer_license']}",
        "examples": examples,
        "constraints": constraints.strip(),
        "visible_test_cases": visible,
        "hidden_test_cases": hidden,
        "time_limit_seconds": 5,
        "memory_limit_mb": 128,
        "starter_code": starter_code,
        "wrappers": wrappers,
    }


async def _generate_coding_problems_legacy(skills: list[str], count: int = 3) -> list[dict] | None:
    """Legacy implementation (OpenAI-only).

    This repo now supports Ollama via LLM_PROVIDER, so this legacy path is disabled.
    Kept only to preserve file history / references.
    """
    return None


class QuestionGenerationError(RuntimeError):
    """Raised when coding problems cannot be generated dynamically."""


_EXCLUDED_LANGUAGE_WORDS = ("plain text", "executable", "multi-file", "assembly", "sqlite", "bash")
MAX_LANGUAGES_PER_BATCH = 8


def _selectable_languages(catalog: dict[int, str]) -> dict[str, str]:
    newest: dict[str, int] = {}
    for language_id, name in catalog.items():
        if any(word in name.lower() for word in _EXCLUDED_LANGUAGE_WORDS):
            continue
        family = name.split(" (")[0].strip().lower()
        if family not in newest or language_id > newest[family]:
            newest[family] = language_id
    return {str(language_id): catalog[language_id] for language_id in sorted(newest.values())}


def _skill_only_source(skill: str, index: int) -> dict:
    """Stand-in source for skills with no usable Stack Overflow question; the model writes the problem from the skill alone."""
    return {
        "question_id": f"skill-{index}",
        "skill": skill,
        "title": f"{skill} (AI-generated)",
        "body": "",
        "answer": "",
        "url": "",
        "answer_url": "",
        "author": "",
        "answer_author": "",
        "license": "",
        "answer_license": "",
        "generated": True,
    }


def _normalize_go_imports(problem: dict) -> None:
    """Go requires imports before declarations; hoist any import found after the starter's header."""
    import re

    for key in list(problem.get("wrappers", {})):
        starter = problem["starter_code"].get(key) or problem["starter_code"].get(int(key), "")
        if not re.match(r"\s*package\s+\w+", starter):
            continue
        wrapper = problem["wrappers"][key]
        pattern = re.compile(r'^[ \t]*import\s*(?:\([^)]*\)|"[^"]+")[ \t]*\n?', re.M)
        found = pattern.findall(starter) + pattern.findall(wrapper)
        specs = []
        for block in found:
            specs += re.findall(r'"[^"]+"', block)
        body = pattern.sub("", starter)
        wrapper = pattern.sub("", wrapper)
        code = body + wrapper
        specs = [s for s in dict.fromkeys(specs) if re.search(r"\b" + re.escape(s.strip('"').split("/")[-1]) + r"\.", code)]
        for pkg in ("fmt", "os", "bufio", "strings", "strconv", "sort", "math"):
            if f'"{pkg}"' not in specs and re.search(r"\b" + pkg + r"\.", code):
                specs.append(f'"{pkg}"')
        header = "\n\nimport (\n" + "\n".join(f"\t{s}" for s in specs) + "\n)" if specs else ""
        body = re.sub(r"^(package\s+\w+)", lambda m: m.group(1) + header, body, count=1, flags=re.M)
        problem["starter_code"][key if key in problem["starter_code"] else int(key)] = body.rstrip() + "\n\n"
        problem["wrappers"][key] = wrapper


async def generate_coding_problems(skills: list[str], count: int = 3) -> list[dict]:
    """
    Generate `count` coding problems from the candidate's skills using the Stack Exchange and OpenAI APIs.
    Languages are chosen per candidate from the execution API's catalog instead of a fixed list.
    Raises QuestionGenerationError instead of falling back to the seeded bank.
    """
    provider = (os.getenv("LLM_PROVIDER") or "ollama").strip().lower()
    api_key = os.getenv("OPENAI_API_KEY") if provider != "ollama" else ""
    if provider != "ollama" and not api_key:
        raise QuestionGenerationError("OPENAI_API_KEY is not configured")

    normalized_skills = [skill.strip() for skill in skills if isinstance(skill, str) and skill.strip()]
    if not normalized_skills:
        normalized_skills = ["Data Structures", "Algorithms"]

    from services.judge0 import get_language_catalog

    languages = _selectable_languages(await get_language_catalog())
    if not languages:
        raise QuestionGenerationError("No programming languages are available")

    try:
        sources = (await fetch_skill_sources(normalized_skills, count))[:count]
    except Exception as error:
        logger.warning("Stack Exchange lookup failed; generating from skills only: %s", error)
        sources = []
    while len(sources) < count:
        sources.append(_skill_only_source(normalized_skills[len(sources) % len(normalized_skills)], len(sources)))
    sources_by_id = {source["question_id"]: source for source in sources}

    batch_schema = {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "language_ids": {"type": "array", "items": {"type": "string", "enum": list(languages)}},
            "problems": {"type": "array", "items": _problem_schema(list(languages))},
        },
        "required": ["language_ids", "problems"],
    }
    system_prompt = (
        f"Create exactly {count} original coding problems, one per supplied source, tailored to the candidate's "
        "skills. Return JSON with language_ids and problems. "
        "First choose language_ids: programming languages from the supplied catalog that match the candidate's "
        "skills (for example Go, Rust, Kotlin, C#, TypeScript, Ruby, PHP). If the skills name fewer than two "
        "programming languages, add Python and JavaScript. Use between 1 and "
        f"{MAX_LANGUAGES_PER_BATCH} language IDs, only IDs from the catalog, and the same set for every problem. "
        "Every problem must include title, description, difficulty, constraints, source_question_id, examples, "
        "visible_test_cases, hidden_test_cases, starter_code, and wrappers. Set each source_question_id to its "
        "source's question_id; when a source is marked generated, write the problem from its skill alone. "
        "Include at least two examples and two visible and hidden tests. starter_code and wrappers are arrays of "
        "{language_id, code} and each problem must contain one entry for EVERY chosen language ID (never just one). "
        "Starters contain the solution "
        "function; wrappers are appended directly after the candidate's code to form ONE source file, so starter + "
        "wrapper must compile together: put package/import/using/header lines and any class opening in the starter, "
        "and put the entry point (main), stdin parsing, the call, output printing and any closing braces in the "
        "wrapper. For example Go starters begin with package main and the imports the wrapper needs. "
        "The starter must be an unsolved stub (TODO body returning a default value) that is syntactically complete "
        "on its own, with all braces closed; never include a working solution in the starter. The wrapper must "
        "not contain import/package/use lines (they belong in the starter) and must be valid when appended. "
        "Keep each problem original, unambiguous, and self-contained."
    )
    user_payload = json.dumps({
        "skills": normalized_skills,
        "language_catalog": languages,
        "sources": sources,
        "count": count,
        "instruction": f"Return exactly {count} problems, one per source, in source order.",
        "difficulty_mix": ["easy", "medium", "medium"],
        "test_case_format": (
            "Use simple line-based stdin that every chosen language's wrapper can parse. "
            "Ensure every expected output matches the problem's required output exactly."
        ),
    })

    last_error: Exception | None = None
    for _ in range(2):
        try:
            if provider == "ollama":
                payload = await _ollama_chat_json(system=system_prompt, user=json.loads(user_payload), temperature=0.3)
            else:
                async with AsyncOpenAI(api_key=api_key) as client:
                    response = await client.chat.completions.create(
                        model="gpt-4o-mini",
                        temperature=0.3,
                        response_format={
                            "type": "json_schema",
                            "json_schema": {"name": "coding_problem_batch", "strict": True, "schema": batch_schema},
                        },
                        messages=[
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_payload},
                        ],
                    )
                payload = json.loads(response.choices[0].message.content or "{}")
            language_ids = list(dict.fromkeys(str(i) for i in payload.get("language_ids", []) if str(i) in languages))
            if not 1 <= len(language_ids) <= MAX_LANGUAGES_PER_BATCH:
                raise ValueError("Generated response did not choose a valid language set")
            items = payload.get("problems")
            if not isinstance(items, list) or len(items) < count:
                raise ValueError("Generated response has too few problems")
            # Each problem offers the chosen languages it actually has starter and wrapper code for.
            def _present(item: object, entry_key: str) -> set[str]:
                entries = (item.get(entry_key) if isinstance(item, dict) else None) or []
                return {
                    str(entry.get("language_id"))
                    for entry in entries
                    if isinstance(entry, dict) and str(entry.get("code", "")).strip()
                }

            problems = []
            used_source_ids = set()
            for item in items:
                source = sources_by_id.get(str(item.get("source_question_id", "")))
                if not source:
                    raise ValueError("Generated coding problem does not reference a provided source")
                if source["question_id"] in used_source_ids:
                    continue
                problem_language_ids = [
                    language_id for language_id in language_ids
                    if language_id in _present(item, "starter_code") & _present(item, "wrappers")
                ]
                problem = _validate_problem(item, source, problem_language_ids)
                _normalize_go_imports(problem)
                if not source.get("generated"):                    problem["description"] += (
                        f"\n\nSource: {source['title']} by {source['author']} and "
                        f"accepted answer by {source['answer_author']} "
                        f"({source['answer_url']}); {source['license']} / {source['answer_license']}."
                    )
                problems.append(problem)
                used_source_ids.add(source["question_id"])
                if len(problems) == count:
                    break
            if len(problems) != count:
                raise ValueError("Generated response did not cover all sources")
            if len({problem["title"].casefold() for problem in problems}) != count:
                raise ValueError("Generated problems must have distinct titles")
            return problems
        except Exception as error:
            last_error = error
            logger.warning("Dynamic coding problem generation attempt failed: %s", error)
    raise QuestionGenerationError(f"Could not generate coding problems: {last_error}")