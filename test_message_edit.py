import unittest
from unittest.mock import patch

from fastapi import HTTPException
import api


class MessageEditTests(unittest.TestCase):
    def test_edit_reuses_id_and_prior_context(self):
        row = {"id": 7, "user_id": 1, "chat_session_id": 3}
        history = [{"id": 6, "query": "Earlier", "answer": "Earlier answer"},
                   {"id": 7, "query": "Old", "answer": "Old answer"}]
        result = {"answer": "New answer", "sources": [], "confidence": 0.8}
        with (
            patch.object(api, "fetch_query", return_value=row),
            patch.object(api, "fetch_chat_messages", return_value=history),
            patch.object(api, "answer_question", return_value=result) as answer,
            patch.object(api, "update_query_in_place") as update,
            patch.object(api, "replace_query_retrievals") as sources,
        ):
            response = api.regenerate_query(7, api.EditQueryRequest(question="Edited"))
        self.assertEqual(response["query_id"], 7)
        self.assertEqual(answer.call_args.kwargs["history"][0]["content"], "Earlier")
        update.assert_called_once_with(7, "Edited", "New answer", "Normal Search", 0.8)
        sources.assert_called_once_with(7, [])

    def test_failed_generation_does_not_overwrite(self):
        with (
            patch.object(api, "fetch_query", return_value={"user_id": 1}),
            patch.object(api, "answer_question", return_value={"answer": "Answer generation failed: unavailable"}),
            patch.object(api, "update_query_in_place") as update,
        ):
            with self.assertRaises(HTTPException):
                api.regenerate_query(7, api.EditQueryRequest(question="Edited"))
        update.assert_not_called()


if __name__ == "__main__":
    unittest.main()
