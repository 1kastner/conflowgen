"""Add enum member descriptions to classes documented with Sphinx autodoc."""

from __future__ import annotations

import ast
import enum
import inspect
import io
import textwrap
import tokenize
from typing import Any


def get_member_docs(enum_class: type[enum.Enum]) -> dict[str, str]:
    """Extract enum member descriptions from inline comments and adjacent string literals."""
    source = textwrap.dedent(inspect.getsource(enum_class))
    class_node = next(
        node for node in ast.parse(source).body
        if isinstance(node, ast.ClassDef) and node.name == enum_class.__name__
    )
    comments_by_line = {
        token.start[0]: token.string
        for token in tokenize.generate_tokens(io.StringIO(source).readline)
        if token.type == tokenize.COMMENT
    }

    member_docs: dict[str, str] = {}
    for index, statement in enumerate(class_node.body):
        if isinstance(statement, ast.Assign):
            member_names = [
                target.id for target in statement.targets
                if isinstance(target, ast.Name)
            ]
        elif isinstance(statement, ast.AnnAssign) and isinstance(statement.target, ast.Name):
            member_names = [statement.target.id]
        else:
            continue

        member_name = next(
            (name for name in member_names if name in enum_class.__members__),
            None,
        )
        if member_name is None:
            continue

        comment = comments_by_line.get(statement.end_lineno, "")
        if "# doc:" in comment:
            member_docs[member_name] = comment.partition("# doc:")[2].strip()
            continue

        if index + 1 < len(class_node.body):
            following_statement = class_node.body[index + 1]
            if (
                isinstance(following_statement, ast.Expr)
                and isinstance(following_statement.value, ast.Constant)
                and isinstance(following_statement.value.value, str)
            ):
                member_docs[member_name] = inspect.cleandoc(following_statement.value.value).strip()

    return member_docs


def add_enum_member_docs(
    _app: Any,
    what: str,
    _name: str,
    obj: Any,
    _options: Any,
    lines: list[str],
) -> None:
    """Append documented enum names and values to an enum class docstring."""
    if what != "class" or not isinstance(obj, type) or not issubclass(obj, enum.Enum):
        return

    member_docs = get_member_docs(obj)
    if not member_docs:
        return

    lines.extend(["", ".. rubric:: Members", ""])
    for member_name, member in obj.__members__.items():
        lines.append(f"``{member_name}`` = ``{member.value!r}``")
        description = member_docs.get(member_name)
        if description:
            lines.append("")
            lines.extend(
                f"   {line}" if line else ""
                for line in description.splitlines()
            )
        lines.append("")


def skip_enum_values(
    _app: Any,
    what: str,
    _name: str,
    obj: Any,
    _skip: bool,
    _options: Any,
) -> bool | None:
    """Avoid documenting enum members twice through the class member list."""
    if what == "class" and isinstance(obj, enum.Enum):
        return True
    return None


def setup(app: Any) -> dict[str, Any]:
    """Register enum member documentation for autodoc."""
    app.connect("autodoc-process-docstring", add_enum_member_docs)
    app.connect("autodoc-skip-member", skip_enum_values)
    return {"version": "1.0", "parallel_read_safe": True}
