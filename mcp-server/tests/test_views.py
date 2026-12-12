"""Pure view functions: no server, no database."""

from typing import Any

import pytest

from ptashka_mcp.views import describe


def entry(kind: str, data: dict[str, Any]) -> dict[str, Any]:
    return {"kind": kind, "data": data, "actor": {"display_name": "Olena"}}


RENAMED = {"changed": ["name"], "from": {"name": "Home"}, "to": {"name": "Work"}}


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        (RENAMED, "Olena renamed the board from “Home” to “Work”"),
        ({"changed": ["description"], "from": {}, "to": {}}, "Olena edited the board description"),
        ({**RENAMED, "changed": ["description", "name"]}, "Olena renamed the board from “Home” to “Work” and edited its description"),
    ],
)
def test_board_updates_say_what_changed(data: dict[str, Any], expected: str) -> None:
    assert describe(entry("board.updated", data)) == expected
