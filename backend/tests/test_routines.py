"""Routines: managing them, and generating cards from them (all or nothing)."""

import pytest

from tests.conftest import auth_headers
from tests.test_boards import add_member, create_board
from tests.test_card_details import new_label
from tests.test_cards import add_card, board_layout, lists_by_name


@pytest.fixture
def board(client, user):
    return create_board(client, user)  # To do / Doing / Done, with Done as the done list.


@pytest.fixture
def lists(board):
    return lists_by_name(board)


def new_routine(client, user, board, title="Gym", **fields):
    response = client.post(f"/api/boards/{board['id']}/routines", json={"title": title, **fields}, headers=auth_headers(user))
    assert response.status_code == 201, response.text
    return response.json()


def routines(client, user, board):
    response = client.get(f"/api/boards/{board['id']}/routines", headers=auth_headers(user))
    assert response.status_code == 200, response.text
    return response.json()


def generate(client, user, board, routine_ids, **fields):
    return client.post(
        f"/api/boards/{board['id']}/routines/generate", json={"routine_ids": routine_ids, **fields}, headers=auth_headers(user)
    )


def cards_by_title(client, user, board):
    detail = client.get(f"/api/boards/{board['id']}", headers=auth_headers(user)).json()
    return {c["title"]: c for lst in detail["lists"] for c in lst["cards"]}


# ── Managing routines ──


def test_create_list_update_and_delete(client, user, board):
    health = new_label(client, user, board, "health", "green")
    gym = new_routine(client, user, board, "  Gym  ", count=3, description="Leg day", label_ids=[health["id"]], assignee_ids=[user.id])
    assert (gym["title"], gym["count"], gym["description"]) == ("Gym", 3, "Leg day")
    assert (gym["label_ids"], gym["assignee_ids"]) == ([health["id"]], [user.id])
    laundry = new_routine(client, user, board, "Laundry")
    assert laundry["count"] == 1 and laundry["label_ids"] == [] and laundry["position"] > gym["position"]

    listed = routines(client, user, board)
    assert [r["title"] for r in listed["routines"]] == ["Gym", "Laundry"]
    assert listed["last_generated_at"] is None and listed["last_generated_by"] is None

    # PATCH: absent fields stay, null clears the description, sent lists replace the whole set.
    response = client.patch(f"/api/routines/{gym['id']}", json={"count": 2, "description": None, "label_ids": []}, headers=auth_headers(user))
    assert response.status_code == 200, response.text
    updated = response.json()
    assert (updated["title"], updated["count"], updated["description"]) == ("Gym", 2, None)
    assert (updated["label_ids"], updated["assignee_ids"]) == ([], [user.id])

    assert client.delete(f"/api/routines/{gym['id']}", headers=auth_headers(user)).status_code == 204
    assert [r["title"] for r in routines(client, user, board)["routines"]] == ["Laundry"]
    assert client.patch(f"/api/routines/{gym['id']}", json={"count": 1}, headers=auth_headers(user)).status_code == 404


def test_reorder(client, user, board):
    a, b, c = (new_routine(client, user, board, t) for t in "ABC")
    move = lambda r, after: client.post(f"/api/routines/{r['id']}/move", json={"after_id": after}, headers=auth_headers(user))
    assert move(c, None).status_code == 200
    assert move(a, b["id"]).status_code == 200
    assert [r["title"] for r in routines(client, user, board)["routines"]] == ["C", "B", "A"]
    assert move(a, a["id"]).status_code == 422
    other = new_routine(client, user, create_board(client, user, name="Other"), "X")
    assert move(a, other["id"]).status_code == 422


@pytest.mark.parametrize(
    "fields",
    [
        {"title": "", "count": 1},
        {"title": "x" * 191, "count": 1},  # 190 max, so "(20/20)" still fits a card title.
        {"title": "Gym", "count": 0},
        {"title": "Gym", "count": 21},
    ],
)
def test_limits(client, user, board, fields):
    response = client.post(f"/api/boards/{board['id']}/routines", json=fields, headers=auth_headers(user))
    assert response.status_code == 422


def test_labels_and_assignees_must_belong_to_the_board(client, user, make_user, board):
    foreign_label = new_label(client, user, create_board(client, user, name="Other"))
    stranger = make_user("stranger@example.com")
    url = f"/api/boards/{board['id']}/routines"
    response = client.post(url, json={"title": "Gym", "label_ids": [foreign_label["id"]]}, headers=auth_headers(user))
    assert response.status_code == 422 and "labels of this board" in response.json()["detail"]
    response = client.post(url, json={"title": "Gym", "assignee_ids": [stranger.id]}, headers=auth_headers(user))
    assert response.status_code == 422 and "members" in response.json()["detail"]

    gym = new_routine(client, user, board)
    response = client.patch(f"/api/routines/{gym['id']}", json={"label_ids": [foreign_label["id"]]}, headers=auth_headers(user))
    assert response.status_code == 422


def test_routines_follow_the_board(client, user, make_user, board):
    """A deleted label or a member who leaves drops out of routines: nothing to trip over later."""
    friend = make_user("friend@example.com")
    add_member(client, user, board["id"], friend.email)
    label = new_label(client, user, board)
    gym = new_routine(client, user, board, label_ids=[label["id"]], assignee_ids=[user.id, friend.id])

    client.delete(f"/api/labels/{label['id']}", headers=auth_headers(user))
    client.delete(f"/api/boards/{board['id']}/members/{friend.id}", headers=auth_headers(friend))  # Leaves.

    [routine] = routines(client, user, board)["routines"]
    assert routine["id"] == gym["id"]
    assert (routine["label_ids"], routine["assignee_ids"]) == ([], [user.id])


# ── Generating ──


def test_generate_makes_numbered_cards_at_the_bottom_with_labels_and_assignees(client, user, board, lists):
    add_card(client, user, lists["To do"], "Already there")
    health, week = new_label(client, user, board, "health", "green"), new_label(client, user, board, "week 50", "blue")
    gym = new_routine(client, user, board, "Gym", count=3, description="Leg day", label_ids=[health["id"]])
    laundry = new_routine(client, user, board, "Laundry", assignee_ids=[user.id])

    # Asked in another order: cards still follow the routines' order.
    response = generate(client, user, board, [laundry["id"], gym["id"]], label_ids=[week["id"]])
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["list_id"] == lists["To do"]  # The default: leftmost, not the done list.
    assert [c["title"] for c in body["cards"]] == ["Gym (1/3)", "Gym (2/3)", "Gym (3/3)", "Laundry"]

    assert board_layout(client, user, board["id"])["To do"] == ["Already there", "Gym (1/3)", "Gym (2/3)", "Gym (3/3)", "Laundry"]
    cards = cards_by_title(client, user, board)
    assert cards["Gym (2/3)"]["label_ids"] == sorted([health["id"], week["id"]])
    assert cards["Gym (2/3)"]["description"] == "Leg day"
    assert (cards["Gym (2/3)"]["assignee_ids"], cards["Laundry"]["assignee_ids"]) == ([], [user.id])
    assert cards["Laundry"]["label_ids"] == [week["id"]]
    assert all(c["completed_at"] is None for c in body["cards"])

    listed = routines(client, user, board)
    assert listed["last_generated_at"] is not None
    assert listed["last_generated_by"]["display_name"] == user.display_name


def test_each_generated_card_is_an_ordinary_card_created_entry(client, user, board):
    gym = new_routine(client, user, board, count=2)
    generate(client, user, board, [gym["id"]])
    entries = client.get(f"/api/boards/{board['id']}/activity", headers=auth_headers(user)).json()["activities"]
    created = [e for e in entries if e["kind"] == "card.created"]
    assert sorted(e["data"]["card_title"] for e in created) == ["Gym (1/2)", "Gym (2/2)"]
    # Labels and assignees come with the card: no separate entries for them.
    assert not [e for e in entries if e["kind"] in ("label.added", "assignee.added")]


def test_generating_twice_makes_duplicates(client, user, board):
    """Generated cards don't know their routine (docs/adr/0001), so nothing is skipped or blocked."""
    gym = new_routine(client, user, board)
    assert generate(client, user, board, [gym["id"]]).status_code == 201
    assert generate(client, user, board, [gym["id"]]).status_code == 201
    assert board_layout(client, user, board["id"])["To do"] == ["Gym", "Gym"]

    # Deleting the routine leaves its cards alone.
    client.delete(f"/api/routines/{gym['id']}", headers=auth_headers(user))
    assert board_layout(client, user, board["id"])["To do"] == ["Gym", "Gym"]


def test_choosing_the_list(client, user, board, lists):
    gym = new_routine(client, user, board)
    response = generate(client, user, board, [gym["id"]], list_id=lists["Doing"])
    assert response.status_code == 201 and response.json()["list_id"] == lists["Doing"]

    # The default follows the board's order: move Done first and archive To do.
    client.post(f"/api/lists/{lists['Done']}/move", json={"after_id": None}, headers=auth_headers(user))
    client.patch(f"/api/lists/{lists['To do']}", json={"archived": True}, headers=auth_headers(user))
    assert routines(client, user, board)["default_list_id"] == lists["Doing"]


@pytest.mark.parametrize(
    ("problem", "status", "message"),
    [
        ("archived list", 422, "To do is archived"),
        ("done list", 422, "done list"),
        ("list of another board", 422, "not a list on this board"),
        ("label of another board", 422, "labels of this board"),
        ("routine of another board", 422, "routines of this board"),
        ("archived board", 409, "archived"),
    ],
)
def test_generate_is_all_or_nothing(client, user, board, lists, problem, status, message):
    other = create_board(client, user, name="Other")
    gym = new_routine(client, user, board, count=3)
    request: dict = {"routine_ids": [gym["id"]], "list_id": lists["To do"]}
    match problem:
        case "archived list":
            client.patch(f"/api/lists/{lists['To do']}", json={"archived": True}, headers=auth_headers(user))
        case "done list":
            request["list_id"] = lists["Done"]
        case "list of another board":
            request["list_id"] = lists_by_name(other)["To do"]
        case "label of another board":
            request["label_ids"] = [new_label(client, user, other)["id"]]
        case "routine of another board":
            request["routine_ids"].append(new_routine(client, user, other)["id"])
        case "archived board":
            client.patch(f"/api/boards/{board['id']}", json={"archived": True}, headers=auth_headers(user))

    response = client.post(f"/api/boards/{board['id']}/routines/generate", json=request, headers=auth_headers(user))
    assert response.status_code == status, response.text
    assert message in response.json()["detail"]
    layout = board_layout(client, user, board["id"], include_archived=True)
    assert all(cards == [] for cards in layout.values())  # Not even the first card.
    assert routines(client, user, board)["last_generated_at"] is None


def test_no_list_to_generate_into(client, user):
    board = create_board(client, user, default_lists=False)
    gym = new_routine(client, user, board)
    assert routines(client, user, board)["default_list_id"] is None
    response = generate(client, user, board, [gym["id"]])
    assert response.status_code == 422 and "no list to generate into" in response.json()["detail"]


# ── Who may do what ──


def test_below_editor_routines_are_read_only(client, user, make_user, board):
    gym = new_routine(client, user, board)
    contributor = make_user("contributor@example.com")
    add_member(client, user, board["id"], contributor.email, role="contributor")
    h = auth_headers(contributor)

    assert [r["title"] for r in routines(client, contributor, board)["routines"]] == ["Gym"]
    assert client.post(f"/api/boards/{board['id']}/routines", json={"title": "x"}, headers=h).status_code == 403
    assert client.patch(f"/api/routines/{gym['id']}", json={"count": 2}, headers=h).status_code == 403
    assert client.post(f"/api/routines/{gym['id']}/move", json={"after_id": None}, headers=h).status_code == 403
    assert client.delete(f"/api/routines/{gym['id']}", headers=h).status_code == 403
    assert generate(client, contributor, board, [gym["id"]]).status_code == 403


def test_non_members_see_nothing(client, user, make_user, board):
    gym = new_routine(client, user, board)
    h = auth_headers(make_user("stranger@example.com"))
    assert client.get(f"/api/boards/{board['id']}/routines", headers=h).status_code == 404
    assert client.patch(f"/api/routines/{gym['id']}", json={"count": 2}, headers=h).status_code == 404
    assert client.delete(f"/api/routines/{gym['id']}", headers=h).status_code == 404


def test_listing_routines_query_count_does_not_grow(client, user, board, db_session, count_queries):
    # Read before expunge_all() detaches `user`.
    h, uid = auth_headers(user), user.id
    label = new_label(client, user, board)

    def add(title: str) -> None:
        body = {"title": title, "label_ids": [label["id"]], "assignee_ids": [uid]}
        assert client.post(f"/api/boards/{board['id']}/routines", json=body, headers=h).status_code == 201

    def count() -> int:
        db_session.expunge_all()
        count_queries.clear()
        assert client.get(f"/api/boards/{board['id']}/routines", headers=h).status_code == 200
        return len(count_queries)

    add("A")
    few = count()
    for title in "BCDEF":
        add(title)
    assert count() == few
