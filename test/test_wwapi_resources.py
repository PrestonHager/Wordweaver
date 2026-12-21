# test/test_wwapi_resources.py

import json
import sys
import unittest
from os import path

sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

import wwapi
from wwapi.mcp_server import RESOURCE_NOT_FOUND, Server

class TestResources(unittest.TestCase):
    def setUp(self):
        self.ww = wwapi.new("Family")
        self.ww.add_language("Proto-Sea", "proto-language")
        self.ww.add_daughter("Proto-Sea", "Sea Speech")
        self.ww.add_script("Sea Runes")
        self.server = Server(self.ww)

    def request(self, method: str, params: dict | None = None) -> dict:
        response = self.server.handle({"jsonrpc": "2.0", "id": 7, "method": method, "params": params or {}})
        assert response is not None
        return response

    def read(self, uri: str):
        contents = self.request("resources/read", {"uri": uri})["result"]["contents"]
        self.assertEqual(contents[0]["uri"], uri)
        self.assertEqual(contents[0]["mimeType"], "application/json")
        return json.loads(contents[0]["text"])

    def test_initialize_says_there_are_resources(self):
        capabilities = self.request("initialize", {"protocolVersion": "2025-06-18"})["result"]["capabilities"]
        self.assertIn("resources", capabilities)

    def test_resources_are_listed(self):
        uris = [resource["uri"] for resource in self.request("resources/list")["result"]["resources"]]
        self.assertEqual(uris, ["ww://summary", "ww://language/Proto-Sea", "ww://language/Sea%20Speech",
                                "ww://link/Proto-Sea/Sea%20Speech", "ww://script/Sea%20Runes"])

    def test_resource_templates_are_listed(self):
        templates = [t["uriTemplate"] for t in self.request("resources/templates/list")["result"]["resourceTemplates"]]
        self.assertEqual(templates, ["ww://language/{name}", "ww://link/{parent}/{daughter}", "ww://script/{name}"])

    def test_each_resource_reads_as_the_matching_operation(self):
        self.assertEqual(self.read("ww://summary"), self.ww.summary())
        self.assertEqual(self.read("ww://language/Sea%20Speech"), self.ww.language("Sea Speech"))
        self.assertEqual(self.read("ww://link/Proto-Sea/Sea%20Speech"), self.ww.links("Sea Speech")[0])
        script = self.read("ww://script/Sea%20Runes")
        self.assertEqual(script["name"], "Sea Runes")
        self.assertEqual(script["grapheme_list"], [])

    def test_resources_show_unsaved_changes(self):
        self.ww.add_language("Land")
        self.assertIn("Land", self.read("ww://summary")["languages"])

    def test_a_uri_that_names_nothing_is_an_error_with_the_candidates(self):
        error = self.request("resources/read", {"uri": "ww://language/Klingon"})["error"]
        self.assertEqual(error["code"], RESOURCE_NOT_FOUND)
        self.assertIn("Proto-Sea", error["message"])
        self.assertIn("error", self.request("resources/read", {"uri": "http://example.com"}))

if __name__ == "__main__":
    unittest.main()
