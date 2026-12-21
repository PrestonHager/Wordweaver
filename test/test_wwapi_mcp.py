# test/test_wwapi_mcp.py

import json
import os
import subprocess
import sys
import tempfile
import unittest
from os import path

sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from test.test_wwapi_project import family  # pyright: ignore[reportMissingImports]  Run from the repo root, like unittest discover.

SRC = path.abspath(path.join(path.dirname(__file__), '../src'))

class McpSession:
    """A `wwapi-mcp` server run as its own process, spoken to over its stdin and stdout like an MCP client does."""

    def __init__(self, *args: str):
        env = dict(os.environ, PYTHONPATH=SRC, QT_QPA_PLATFORM="offscreen")
        self.process = subprocess.Popen([sys.executable, "-m", "wwapi.mcp_server", *args], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.PIPE, text=True, encoding="utf-8", env=env)
        self.next_id = 1

    def send(self, message: dict):
        assert self.process.stdin is not None
        self.process.stdin.write(json.dumps(message) + "\n")
        self.process.stdin.flush()

    def request(self, method: str, params: dict | None = None) -> dict:
        id = self.next_id
        self.next_id += 1
        self.send({"jsonrpc": "2.0", "id": id, "method": method, **({"params": params} if params is not None else {})})
        assert self.process.stdout is not None
        line = self.process.stdout.readline()
        if not line:
            raise AssertionError("The server stopped: " + (self.process.stderr.read() if self.process.stderr else ""))
        response = json.loads(line)
        assert response["id"] == id, response
        return response

    def call(self, tool: str, **arguments) -> dict:
        return self.request("tools/call", {"name": tool, "arguments": arguments})["result"]

    def close(self):
        assert self.process.stdin is not None
        self.process.stdin.close()
        self.process.wait(timeout=10)
        for stream in (self.process.stdout, self.process.stderr):
            if stream is not None:
                stream.close()

def result_data(result: dict):
    """The JSON a tool result carries in its text content."""
    return json.loads(result["content"][0]["text"])

class TestMcpServer(unittest.TestCase):
    # One server for the whole class, since starting one takes a second. The tests only read, or save what's already there.
    @classmethod
    def setUpClass(cls):
        cls.temp_dir = tempfile.TemporaryDirectory()
        cls.file = path.join(cls.temp_dir.name, "family.wwproj")
        family(cls.file)
        cls.session = McpSession(cls.file)
        cls.init = cls.session.request("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                                      "clientInfo": {"name": "test", "version": "1"}})
        cls.session.send({"jsonrpc": "2.0", "method": "notifications/initialized"})

    @classmethod
    def tearDownClass(cls):
        cls.session.close()
        cls.temp_dir.cleanup()

    def test_initialize_gives_the_protocol_version_and_tools(self):
        result = self.init["result"]
        self.assertEqual(result["protocolVersion"], "2025-06-18")
        self.assertIn("tools", result["capabilities"])
        self.assertEqual(result["serverInfo"]["name"], "wordweaver")

    def test_ping(self):
        self.assertEqual(self.session.request("ping")["result"], {})

    def test_tools_are_listed_with_schemas_from_the_python_signatures(self):
        tools = {tool["name"]: tool for tool in self.session.request("tools/list")["result"]["tools"]}
        self.assertIn("ww_summary", tools)
        self.assertIn("ww_save", tools)
        language = tools["ww_language"]
        self.assertIn("One Language", language["description"])
        schema = language["inputSchema"]
        self.assertEqual(schema["type"], "object")
        self.assertEqual(schema["required"], ["name"])
        self.assertEqual(schema["properties"]["name"]["type"], ["integer", "string"])
        self.assertIn("name or ID", schema["properties"]["name"]["description"])
        self.assertEqual(tools["ww_save"]["inputSchema"]["properties"]["force"], {"type": "boolean", "default": False,
                         "description": tools["ww_save"]["inputSchema"]["properties"]["force"]["description"]})
        # Opening another project isn't a tool: the server has one project.
        self.assertNotIn("ww_open", tools)

    def test_a_tool_call_gives_its_result_as_json_text(self):
        result = self.session.call("ww_summary")
        self.assertFalse(result.get("isError", False))
        self.assertEqual(result["content"][0]["type"], "text")
        self.assertEqual(result_data(result)["languages"], ["Proto-Test", "Test"])

    def test_an_error_is_a_tool_result_with_its_message(self):
        result = self.session.call("ww_language", name="Klingon")
        self.assertTrue(result["isError"])
        self.assertIn("Proto-Test", result["content"][0]["text"])

    def test_bad_arguments_are_a_tool_error(self):
        result = self.session.call("ww_language", nme="Test")
        self.assertTrue(result["isError"])

    def test_an_unknown_tool_is_a_protocol_error(self):
        response = self.session.request("tools/call", {"name": "ww_nothing", "arguments": {}})
        self.assertIn("error", response)

    def test_an_unknown_method_is_a_protocol_error(self):
        response = self.session.request("nothing/here")
        self.assertEqual(response["error"]["code"], -32601)

    def test_resources_are_read_over_the_pipe(self):
        uris = [r["uri"] for r in self.session.request("resources/list")["result"]["resources"]]
        self.assertIn("ww://language/Proto-Test", uris)
        contents = self.session.request("resources/read", {"uri": "ww://language/Proto-Test"})["result"]["contents"]
        self.assertEqual(json.loads(contents[0]["text"])["name"], "Proto-Test")

    def test_save_writes_the_file(self):
        result = self.session.call("ww_save")
        self.assertFalse(result.get("isError", False))
        self.assertEqual(result_data(result)["saved"], self.file)

class TestNewProjectFile(unittest.TestCase):
    def test_a_missing_file_starts_a_new_project_named_after_it(self):
        with tempfile.TemporaryDirectory() as folder:
            file = path.join(folder, "Atlantean.wwproj")
            session = McpSession(file)
            try:
                session.request("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}})
                self.assertEqual(result_data(session.call("ww_summary"))["name"], "Atlantean")
                session.call("ww_save")
                self.assertTrue(path.exists(file))
            finally:
                session.close()

if __name__ == "__main__":
    unittest.main()
