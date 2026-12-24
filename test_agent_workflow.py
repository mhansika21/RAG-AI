import unittest
from unittest.mock import patch

import agent


class AgentWorkflowTests(unittest.TestCase):
    def test_diagram_uses_source_references(self):
        sources = [{"document_name": "notes.pdf", "page_number": 4, "content": "Start then finish"}]
        reply = '{"type":"flowchart","nodes":[{"id":"a","label":"Start","source":1},{"id":"b","label":"Finish","source":1}],"edges":[{"from":"a","to":"b"}]}'
        with patch.object(agent, "generate_with_provider", return_value=reply):
            diagram = agent.create_explanation_diagram("Draw a flowchart", "Start then finish", sources)
        self.assertEqual(diagram["nodes"][0]["source"]["page_number"], 4)
        self.assertEqual(diagram["edges"][0]["to"], "b")

    def test_retrieves_again_when_evidence_is_incomplete(self):
        first = {"document_name": "notes.pdf", "page_number": 1, "content": "First fact", "score": 0.8}
        second = {"document_name": "notes.pdf", "page_number": 2, "content": "Second fact", "score": 0.7}
        replies = [
            '{"tool":"search","queries":["topic"]}',
            '{"sufficient":false,"query":"second fact"}',
            "Answer [Source 1]",
            '{"supported":true}',
        ]
        with patch("database.fetch_documents", return_value=[{"filename": "notes.pdf"}]), \
             patch.object(agent, "generate_with_provider", side_effect=replies), \
             patch.object(agent, "search", side_effect=[[first], [first], [second]]) as search:
            result = agent.run_agent("What is the topic?", "All Documents", 1, [])
        self.assertEqual(search.call_count, 3)
        self.assertEqual(len(result["sources"]), 2)
        self.assertIn("Run one additional retrieval", result["steps"])
        self.assertIn("Verify answer against sources", result["steps"])

    def test_summary_tool(self):
        with patch("database.fetch_documents", return_value=[{"filename": "notes.pdf"}]), \
             patch.object(agent, "generate_with_provider", return_value='{"tool":"summarize","queries":[]}'), \
             patch.object(agent, "summarize_documents", return_value={"answer": "Summary", "sources": []}):
            result = agent.run_agent("Summarize notes", "notes.pdf", 1, [])
        self.assertEqual(result["answer"], "Summary")
        self.assertIn("Read all selected document pages", result["steps"])


if __name__ == "__main__":
    unittest.main()
