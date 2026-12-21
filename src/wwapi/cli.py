# wwapi/cli.py

"""The `wwapi` command: run one API operation on a project file and print its result as JSON.

    wwapi family.wwproj summary
    wwapi family.wwproj add-sound-change --parent Proto-Test --daughter Test --notation "k > g / V _ V"
    wwapi --new "My Family" family.wwproj add-language --name Proto-Sea

Each operation is a command, named like the method with dashes, and each parameter an option named after it.
Text values are taken as they are, and anything else is read as JSON, like `--glosses '["dog", "hound"]'`.
A change is saved straight away, unless `--no-save` is given. Errors go to stderr, with exit code 1.
"""

import argparse
import json
import os
import sys
import typing
from typing import Any

import wwapi
from wwapi.errors import WWError
from wwapi.introspect import Operation, Param, docstring_parts, operations
from wwapi.project import WWProject

def command_name(operation: Operation) -> str:
    return operation.name.replace("_", "-")

def _takes_text(hint: Any) -> bool:
    # Text and names-or-IDs are passed as typed. A name that's all digits is read as an ID, the same as everywhere else.
    if typing.get_origin(hint) is typing.Literal:
        return all(isinstance(value, str) for value in typing.get_args(hint))
    if typing.get_origin(hint) in (list, dict, tuple):
        return False
    kinds = (set(typing.get_args(hint)) or {hint}) - {type(None)}
    return str in kinds and kinds <= {str, int}

def _value(param: Param, text: str) -> Any:
    if _takes_text(param.hint):
        return text
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        raise SystemExit(f"wwapi: --{param.name.replace('_', '-')} needs JSON, like 3, true or [\"a\", \"b\"], not {text!r}") from None

def parser() -> argparse.ArgumentParser:
    description, _ = docstring_parts(__doc__)
    top = argparse.ArgumentParser(prog="wwapi", description=description, formatter_class=argparse.RawDescriptionHelpFormatter)
    top.add_argument("--new", metavar="NAME", help="Make a new project with this name at the path, instead of opening one.")
    top.add_argument("--no-save", action="store_true", help="Don't save after a change.")
    top.add_argument("project", help="The .wwproj file.")
    commands = top.add_subparsers(dest="operation", metavar="operation", required=True)
    for operation in operations(WWProject):
        summary = operation.description.split("\n\n")[0].replace("\n", " ")
        command = commands.add_parser(command_name(operation), help=summary, description=operation.description,
                                      formatter_class=argparse.RawDescriptionHelpFormatter)
        command.set_defaults(_operation=operation)
        for param in operation.params:
            flag = "--" + param.name.replace("_", "-")
            if param.hint is bool and param.default is False:
                command.add_argument(flag, dest=param.name, action="store_true", help=param.description)
            else:
                command.add_argument(flag, dest=param.name, required=param.required, metavar=param.name.upper(),
                                     help=param.description, default=argparse.SUPPRESS)
    return top

def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    operation: Operation = args._operation
    try:
        project = wwapi.new(args.new, args.project) if args.new else wwapi.open(args.project)
        values = {}
        for param in operation.params:
            if param.name in vars(args):
                raw = getattr(args, param.name)
                values[param.name] = raw if isinstance(raw, bool) else _value(param, raw)
        result = getattr(project, operation.name)(**values)
        if args.new or (operation.kind == "mutate" and not args.no_save):
            project.save()
    except WWError as error:
        print(f"wwapi: {error}", file=sys.stderr)
        return 1
    except (TypeError, ValueError, KeyError) as error:
        print(f"wwapi: {type(error).__name__}: {error}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0

def entry_point():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    sys.exit(main())

if __name__ == "__main__":
    entry_point()
