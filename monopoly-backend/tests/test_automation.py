import os
import tempfile
from fastapi.testclient import TestClient

from app import main
from app.board_data import BOARD_SPACES, CHANCE_CARDS, COMMUNITY_CHEST_CARDS


def setup_function():
    # Isolate game_state.json per test
    main.SAVE_FILE = os.path.join(tempfile.gettempdir(), "test_monopoly_state.json")
    if os.path.exists(main.SAVE_FILE):
        os.remove(main.SAVE_FILE)
    client = TestClient(main.app)
    client.post("/game/reset")


def test_board_and_versions():
    client = TestClient(main.app)
    state = client.get("/game/state").json()
    assert len(state["board"]) == 40
    assert state["board"][0]["name"] == "Go"
    assert state["board"][1]["name"] == "Old Kent Road"
    assert state["board"][39]["name"] == "Mayfair"
    assert state["automation"]["turn_delay_seconds"] == 6.0

    client.post("/game/version", json={"version": "edinburgh"})
    ed_state = client.get("/game/state").json()
    assert ed_state["board"][1]["name"] == "Arthurs Seat"
    assert ed_state["board"][39]["name"] == "Edinburgh Castle"
    assert len(CHANCE_CARDS) == 16
    assert len(COMMUNITY_CHEST_CARDS) == 16
    assert len(BOARD_SPACES) == 40


def test_auto_buy_and_cash_reserve():
    client = TestClient(main.app)
    p1 = client.post("/players", json={"name": "Alice"}).json()["player"]
    p2 = client.post("/players", json={"name": "Bob"}).json()["player"]

    # Roll 1+2=3 -> Whitechapel Road (£60). Default auto_buy=True, reserve=0 -> buys it.
    res = client.post("/automation/step", json={"die1": 1, "die2": 2}).json()
    assert res["paused_for_manual"] is False
    assert res["turn_event"]["landed_space_index"] == 3
    state = client.get("/game/state").json()
    alice = next(p for p in state["players"] if p["id"] == p1["id"])
    assert alice["position"] == 3
    assert alice["cash"] == 1500 - 60
    assert len(alice["properties"]) == 1

    # Set Bob's reserve to £1450 so he skips buying King's Cross (£200)
    client.post(f"/players/{p2['id']}/automation", json={"min_cash_reserve": 1450})
    res2 = client.post("/automation/step", json={"die1": 2, "die2": 3}).json()
    assert res2["turn_event"]["landed_space_index"] == 5
    state = client.get("/game/state").json()
    bob = next(p for p in state["players"] if p["id"] == p2["id"])
    assert bob["position"] == 5
    assert bob["cash"] == 1500
    assert len(bob["properties"]) == 0


def test_tax_to_free_parking_and_collect():
    client = TestClient(main.app)
    p1 = client.post("/players", json={"name": "Alice"}).json()["player"]

    # Roll 1+3=4 -> Income Tax (£200 -> Free Parking)
    client.post("/automation/step", json={"die1": 1, "die2": 3})
    state = client.get("/game/state").json()
    assert state["free_parking_pot"] == 200
    alice = next(p for p in state["players"] if p["id"] == p1["id"])
    assert alice["cash"] == 1300

    # Move Alice to pos 14, then roll 2+4=6 -> Free Parking (20)
    main.game_state.players[p1["id"]].position = 14
    client.post("/automation/step", json={"die1": 2, "die2": 4})
    state = client.get("/game/state").json()
    assert state["free_parking_pot"] == 0
    alice = next(p for p in state["players"] if p["id"] == p1["id"])
    assert alice["cash"] == 1500


def test_insufficient_funds_pauses_and_settles():
    client = TestClient(main.app)
    p1 = client.post("/players", json={"name": "Alice"}).json()["player"]
    client.post("/players", json={"name": "Bob"})

    # Enable global automation, reduce Alice's cash to £50, roll onto Income Tax (£200)
    client.post("/automation/config", json={"enabled": True, "turn_delay_seconds": 6})
    main.game_state.players[p1["id"]].cash = 50
    client.post("/automation/step", json={"die1": 1, "die2": 3})

    state = client.get("/game/state").json()
    assert state["automation"]["enabled"] is False
    assert state["automation"]["pending_payment"] is not None
    assert state["automation"]["pending_payment"]["amount"] == 200

    # Cannot resume while pending
    resume_fail = client.post("/automation/config", json={"enabled": True})
    assert resume_fail.status_code == 400

    # Give Alice £200 from Bank, then settle
    client.post("/transfer", json={"from_player_id": None, "to_player_id": p1["id"], "amount": 200})
    settle = client.post("/automation/settle-pending")
    assert settle.status_code == 200

    state = client.get("/game/state").json()
    assert state["automation"]["pending_payment"] is None
    assert state["free_parking_pot"] == 200
    assert state["current_turn_index"] == 1


def test_manual_player_pauses_automation_and_resumes_on_next_turn():
    client = TestClient(main.app)
    p1 = client.post("/players", json={"name": "Alice"}).json()["player"]
    p2 = client.post("/players", json={"name": "Bob"}).json()["player"]

    # Set Alice to manual, Bob stays automated
    client.post(f"/players/{p1['id']}/automation", json={"enabled": False})
    client.post("/automation/config", json={"enabled": True})

    state = client.get("/game/state").json()
    assert state["automation"]["waiting_for_manual"] is True

    # Step returns paused_for_manual without rolling
    step = client.post("/automation/step").json()
    assert step["paused_for_manual"] is True

    # Manual roll moves Alice onto Whitechapel Road (unowned) and offers can_buy_property
    roll = client.post("/automation/roll", json={"die1": 1, "die2": 2}).json()
    assert roll["turn_event"]["can_buy_property"]["property_id"] == "whitechapel_road"

    # End turn advances to Bob (automated), so waiting_for_manual becomes False
    client.post("/turn/next")
    state = client.get("/game/state").json()
    assert state["current_turn_index"] == 1
    assert state["automation"]["waiting_for_manual"] is False
    assert state["automation"]["enabled"] is True

    # Bob's turn runs automatically
    step2 = client.post("/automation/step", json={"die1": 1, "die2": 2}).json()
    assert step2["paused_for_manual"] is False
    assert step2["turn_event"]["player_id"] == p2["id"]


def test_doubles_and_three_doubles_to_jail():
    client = TestClient(main.app)
    p1 = client.post("/players", json={"name": "Alice"}).json()["player"]
    client.post("/players", json={"name": "Bob"})

    # 1st double: 2+2=4 (Income Tax) -> extra turn for Alice
    r1 = client.post("/automation/step", json={"die1": 2, "die2": 2}).json()
    assert r1["turn_event"]["extra_turn"] is True
    assert client.get("/game/state").json()["current_turn_index"] == 0

    # 2nd double: 3+3=6 -> pos 10 (Just Visiting) -> extra turn for Alice
    r2 = client.post("/automation/step", json={"die1": 3, "die2": 3}).json()
    assert r2["turn_event"]["extra_turn"] is True

    # 3rd double: 1+1 -> Go to Jail, turn advances to Bob
    client.post("/automation/step", json={"die1": 1, "die2": 1})
    state = client.get("/game/state").json()
    alice = next(p for p in state["players"] if p["id"] == p1["id"])
    assert alice["in_jail"] is True
    assert alice["position"] == 10
    assert state["current_turn_index"] == 1


def test_auto_build_toggle():
    client = TestClient(main.app)
    p1 = client.post("/players", json={"name": "Alice"}).json()["player"]

    # Give Alice both brown properties
    client.post("/properties/buy", json={"player_id": p1["id"], "property_id": "old_kent_road"})
    client.post("/properties/buy", json={"player_id": p1["id"], "property_id": "whitechapel_road"})
    client.post(f"/players/{p1['id']}/automation", json={"auto_build": True, "min_cash_reserve": 1200})

    # Roll onto Just Visiting (pos 10); cash is 1380 -> can build 3 houses (£50 each = £150 -> 1230 >= 1200)
    client.post("/automation/step", json={"die1": 4, "die2": 6})
    state = client.get("/game/state").json()
    alice = next(p for p in state["players"] if p["id"] == p1["id"])
    total_houses = sum(p.get("houses", 0) for p in alice["properties"])
    assert total_houses == 3
    assert alice["cash"] == 1380 - 150
