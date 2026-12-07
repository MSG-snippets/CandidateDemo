import unittest
from unittest.mock import AsyncMock, patch

from app.services.interviewer import select_questions
from app.services.llm_client import LlmError


class SelectQuestionsFallbackTests(unittest.IsolatedAsyncioTestCase):
    async def test_uses_question_bank_when_dynamic_generation_fails(self):
        with patch(
            "app.services.interviewer.fetch_skill_sources",
            new=AsyncMock(return_value=[]),
        ), patch(
            "app.services.interviewer.chat_json",
            new=AsyncMock(side_effect=LlmError("Ollama unavailable")),
        ):
            questions = await select_questions(["Python"])

        technical = [q for q in questions if q["category"] == "technical"]
        behavioral = [q for q in questions if q["category"] == "behavioral"]

        self.assertEqual(3, len(technical))
        self.assertEqual(2, len(behavioral))
        self.assertTrue(all(q["q"] and q["ideal"] and q["keywords"] for q in questions))

    async def test_keeps_valid_dynamic_questions_and_fills_missing_category_slots(self):
        sources = [
            {
                "question_id": f"source-{index}",
                "skill": "Python",
                "title": f"Python source {index}",
                "body": "Question body",
                "answer": "Accepted answer",
                "url": f"https://example.test/questions/{index}",
                "answer_url": f"https://example.test/answers/{index}",
                "author": "Question Author",
                "answer_author": "Answer Author",
                "license": "CC BY-SA",
                "answer_license": "CC BY-SA",
            }
            for index in range(3)
        ]
        dynamic_questions = [
            {
                "q": f"Dynamic technical question {index}",
                "ideal": "A concise ideal answer.",
                "keywords": ["python", "answer", "example", "detail"],
                "skill": "Python",
                "category": "technical",
                "source_question_id": f"source-{index}",
            }
            for index in range(3)
        ]
        dynamic_questions.append(
            {
                "q": "Dynamic behavioral question",
                "ideal": "A concise behavioral answer.",
                "keywords": ["situation", "action", "result", "learning"],
                "skill": "Behavioral",
                "category": "behavioral",
                "source_question_id": "",
            }
        )

        with patch(
            "app.services.interviewer.fetch_skill_sources",
            new=AsyncMock(return_value=sources),
        ), patch(
            "app.services.interviewer.chat_json",
            new=AsyncMock(return_value={"questions": dynamic_questions}),
        ):
            questions = await select_questions(["Python"])

        technical = [q for q in questions if q["category"] == "technical"]
        behavioral = [q for q in questions if q["category"] == "behavioral"]

        self.assertEqual(3, len(technical))
        self.assertEqual(2, len(behavioral))
        self.assertTrue(all(q["q"].startswith("Dynamic technical") for q in technical))
        self.assertEqual("Dynamic behavioral question", behavioral[0]["q"])


if __name__ == "__main__":
    unittest.main()
