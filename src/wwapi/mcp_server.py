# wwapi/mcp_server.py

"""An MCP server for one Wordweaver project, over stdio: `wwapi-mcp path/to/project.wwproj`.

It speaks JSON-RPC 2.0, one message per line, as MCP's stdio transport says (protocol version 2025-06-18).
Every WWProject operation is a tool named `ww_<operation>`, with a JSON Schema built from the method (see introspect.py).
Mutating tools save after they run unless the call passes `save: false`. Errors are tool results with `isError: true`.
Nothing but protocol messages goes to stdout. Logs go to stderr. See ADR 0011.
"""

import argparse
import json
import os
import sys
import traceback
from collections.abc import Callable
from typing import IO, Any
from urllib.parse import quote, unquote

import wwapi
from wwapi.errors import WWError
from wwapi.introspect import Operation, input_schema, operations, schema_problem
from wwapi.project import WWProject

PROTOCOL_VERSION = "2025-06-18"
SERVER_NAME = "wordweaver"

INSTRUCTIONS = """This server edits one Wordweaver conlang project through Wordweaver's own model, so every change follows the app's rules.
Languages, Scripts and Orthographies are named by name or ID, and Entries by ID or by a Gloss that's unique in their Lexicon.
Daughter Languages only change when they're Recalculated: mutating tools list the Languages that are out of date, and ww_recalculate
brings them up to date. Each mutating tool saves the file unless you pass save: false, which needs a ww_save at the end.
Saving refuses when the file changed on disk, like when the app saved it: ww_reload picks that up."""

# JSON-RPC error codes.
PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
INTERNAL_ERROR = -32603
# MCP's code for a resource URI that names nothing.
RESOURCE_NOT_FOUND = -32002

RESOURCE_TEMPLATES = [
    {"uriTemplate": "ww://language/{name}", "name": "language", "title": "Language",
     "description": "One Language: its settings, Phonemes, family and how many Entries it has. Like ww_language.", "mimeType": "application/json"},
    {"uriTemplate": "ww://link/{parent}/{daughter}", "name": "link", "title": "Descent link",
     "description": "One Descent link, with its Changes in order and its Intermediate Stages.", "mimeType": "application/json"},
    {"uriTemplate": "ww://script/{name}", "name": "script", "title": "Script",
     "description": "One Script, with its Graphemes.", "mimeType": "application/json"},
]

class RpcError(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code = code

def tool_name(operation: Operation) -> str:
    return f"ww_{operation.name}"

def tool(operation: Operation) -> dict:
    """The MCP tool for an operation."""
    schema = input_schema(operation)
    if operation.kind == "mutate":
        schema["properties"]["save"] = {"type": "boolean", "default": True,
                                        "description": "Save the file after the change. Pass false to batch several changes, then call ww_save."}
    return {
        "name": tool_name(operation),
        "title": operation.name.replace("_", " ").capitalize(),
        "description": operation.description,
        "inputSchema": schema,
        "annotations": {"readOnlyHint": operation.kind == "read", "destructiveHint": operation.kind != "read", "openWorldHint": False},
    }

def _text(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, indent=1)

class Server:
    """Answers MCP messages for one project. `handle` takes one decoded message and gives back the response, or None for a notification."""

    def __init__(self, project: WWProject, log: Callable[[str], None] = lambda message: print(message, file=sys.stderr)):
        self.project = project
        self.log = log
        self.operations = {tool_name(op): op for op in operations(WWProject)}
        self.methods: dict[str, Callable[[dict], Any]] = {
            "initialize": self._initialize,
            "ping": lambda params: {},
            "tools/list": self._list_tools,
            "tools/call": self._call_tool,
            "resources/list": self._list_resources,
            "resources/templates/list": lambda params: {"resourceTemplates": RESOURCE_TEMPLATES},
            "resources/read": self._read_resource,
        }

    def handle(self, message: Any) -> dict | None:
        if not isinstance(message, dict) or message.get("jsonrpc") != "2.0" or "method" not in message:
            if isinstance(message, dict) and "method" not in message and ("result" in message or "error" in message):
                # A response to a request we never send. Nothing to do.
                return None
            return self._error(message.get("id") if isinstance(message, dict) else None, INVALID_REQUEST, "Not a JSON-RPC 2.0 request")
        id = message.get("id")
        method = message["method"]
        params = message.get("params") or {}
        if "id" not in message:
            # A notification, like notifications/initialized. They don't get answers.
            return None
        handler = self.methods.get(method)
        if handler is None:
            return self._error(id, METHOD_NOT_FOUND, f"Unknown method {method}")
        try:
            return {"jsonrpc": "2.0", "id": id, "result": handler(params)}
        except RpcError as error:
            return self._error(id, error.code, str(error))
        except Exception as error:
            self.log(traceback.format_exc())
            return self._error(id, INTERNAL_ERROR, f"Internal error: {error}")

    def _error(self, id: Any, code: int, message: str) -> dict:
        return {"jsonrpc": "2.0", "id": id, "error": {"code": code, "message": message}}

    def _initialize(self, params: dict) -> dict:
        return {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": self._capabilities(),
            "serverInfo": {"name": SERVER_NAME, "title": "Wordweaver", "version": _version()},
            "instructions": INSTRUCTIONS,
        }

    def _capabilities(self) -> dict:
        return {"tools": {"listChanged": False}, "resources": {"listChanged": False, "subscribe": False}}

    def _list_tools(self, params: dict) -> dict:
        return {"tools": [tool(op) for op in self.operations.values()]}

    def _call_tool(self, params: dict) -> dict:
        name = params.get("name")
        operation = self.operations.get(name) if isinstance(name, str) else None
        if operation is None:
            raise RpcError(INVALID_PARAMS, f"Unknown tool {name}")
        arguments = dict(params.get("arguments") or {})
        save = arguments.pop("save", True) if operation.kind == "mutate" else False
        if not isinstance(save, bool):
            return self._tool_error(f"Bad arguments for {name}: save has to be true or false, not {json.dumps(save)}")
        known = {param.name for param in operation.params}
        unknown = sorted(set(arguments) - known)
        missing = [param.name for param in operation.params if param.required and param.name not in arguments]
        if unknown or missing:
            problems = ([f"unknown arguments {', '.join(unknown)}"] if unknown else []) + ([f"missing {', '.join(missing)}"] if missing else [])
            return self._tool_error(f"Bad arguments for {name}: {'; '.join(problems)}. It takes: {', '.join(sorted(known)) or 'nothing'}")
        # Check the arguments against the schema tools/list gave, so a wrong type is an error before anything changes.
        properties = input_schema(operation)["properties"]
        for key, value in arguments.items():
            problem = schema_problem(properties[key], value)
            if problem is not None:
                return self._tool_error(f"Bad arguments for {name}: {key}: {problem}")
        try:
            result = getattr(self.project, operation.name)(**arguments)
        except WWError as error:
            return self._tool_error(str(error))
        except Exception as error:
            # Anything else that went wrong in the operation is still the tool's answer, so the agent sees it.
            self.log(traceback.format_exc())
            return self._tool_error(f"{type(error).__name__}: {error}")
        if save:
            try:
                saved = self.project.save()
            except WWError as error:
                return self._tool_error(f"The change was made but not saved: {error}")
            if isinstance(result, dict):
                result["saved"] = saved["saved"]
        content: dict = {"content": [{"type": "text", "text": _text(result)}], "isError": False}
        if isinstance(result, dict):
            content["structuredContent"] = result
        return content

    def _list_resources(self, params: dict) -> dict:
        project = self.project.project
        descents = project.descents
        resources = [_resource("ww://summary", "summary", "Project summary", "The project's Languages, links, Scripts and what's out of date.")]
        resources += [_resource(f"ww://language/{quote(language.name)}", f"language {language.name}", language.name, "A Language.")
                      for language in project.languages]
        for descent in descents:
            parent, daughter = descents.parent_of(descent).name, descents.daughter_of(descent).name
            resources.append(_resource(f"ww://link/{quote(parent)}/{quote(daughter)}", f"link {parent} > {daughter}", f"{parent} > {daughter}",
                                       "A Descent link and its Changes."))
        resources += [_resource(f"ww://script/{quote(script.name)}", f"script {script.name}", script.name, "A Script and its Graphemes.")
                      for script in project.scripts]
        return {"resources": resources}

    def _read_resource(self, params: dict) -> dict:
        uri = params.get("uri")
        if not isinstance(uri, str) or not uri.startswith("ww://"):
            raise RpcError(RESOURCE_NOT_FOUND, f"Not a Wordweaver resource: {uri}. They start with ww://")
        kind, _, rest = uri[len("ww://"):].partition("/")
        parts = [unquote(part) for part in rest.split("/")] if rest else []
        try:
            if kind == "summary" and not parts:
                data = self.project.summary()
            elif kind == "language" and len(parts) == 1:
                data = self.project.language(parts[0])
            elif kind == "link" and len(parts) == 2:
                data = self.project.get_link(parts[0], parts[1])
            elif kind == "script" and len(parts) == 1:
                data = self.project.script(parts[0])
            else:
                raise RpcError(RESOURCE_NOT_FOUND, f"No resource at {uri}. The resources are ww://summary, ww://language/{{name}}, "
                                                   "ww://link/{parent}/{daughter} and ww://script/{name}")
        except WWError as error:
            raise RpcError(RESOURCE_NOT_FOUND, str(error)) from None
        return {"contents": [{"uri": uri, "mimeType": "application/json", "text": _text(data)}]}

    def _tool_error(self, message: str) -> dict:
        return {"content": [{"type": "text", "text": message}], "isError": True}

def _resource(uri: str, name: str, title: str, description: str) -> dict:
    return {"uri": uri, "name": name, "title": title, "description": description, "mimeType": "application/json"}

def _version() -> str:
    try:
        with open(os.path.join(os.path.dirname(os.path.dirname(__file__)), "VERSION"), encoding="utf-8") as file:
            return file.read().strip()
    except OSError:
        return "0"

def serve(server: Server, input: IO[str], output: IO[str]):
    """Answer messages from `input`, one JSON-RPC message per line, writing answers to `output`, until `input` closes."""
    for line in input:
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError as error:
            response: Any = {"jsonrpc": "2.0", "id": None, "error": {"code": PARSE_ERROR, "message": f"Not JSON: {error}"}}
        else:
            if isinstance(message, list):
                # A batch. 2025-06-18 dropped batches, but answering them costs nothing.
                response = [r for r in (server.handle(m) for m in message) if r is not None] or None
            else:
                response = server.handle(message)
        if response is not None:
            output.write(json.dumps(response, ensure_ascii=False) + "\n")
            output.flush()

def open_or_new(path: str) -> WWProject:
    """Open the project at `path`, or start a new one named after the file if there's nothing there yet."""
    if os.path.exists(path):
        return wwapi.open(path)
    name = os.path.splitext(os.path.basename(path))[0] or "Project"
    return wwapi.new(name, path)

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="wwapi-mcp", description="An MCP server, over stdio, for one Wordweaver project.")
    parser.add_argument("project", help="The .wwproj file. If it doesn't exist, a new project named after it is saved there on the first change.")
    args = parser.parse_args(argv)
    # Some of Wordweaver's model reads fonts through Qt, which mustn't need a display.
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    try:
        project = open_or_new(args.project)
    except WWError as error:
        print(f"wwapi-mcp: {error}", file=sys.stderr)
        return 1
    # MCP messages are UTF-8, whatever the console uses.
    sys.stdin.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    serve(Server(project), sys.stdin, sys.stdout)
    return 0

def entry_point():
    sys.exit(main())

if __name__ == "__main__":
    entry_point()
