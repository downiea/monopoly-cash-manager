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
    # Clear default reset players so individual tests start with an empty roster
    main.game_state.players.clear()
    main.game_state.turn_order.clear()
    main.game_state.next_player_id = 1
    main.save_game_state()


def test_reset_game_prepopulates_default_players():
    client = TestClient(main.app)
    res = client.post("/game/reset")
    assert res.status_code == 200
    state = client.get("/game/state").json()
    names = [p["name"] for p in state["players"]]
    assert names == ["Andrew", "Mother", "Kirsty", "Father"]
    assert state["turn_order"] == [1, 2, 3, 4]
    assert state["current_turn_index"] == 0
    for p in state["players"]:
        assert p["cash"] == 1500
        assert p["position"] == 0
        assert p["automation"]["min_cash_reserve"] == 200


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


def test_default_min_cash_reserve_is_200():
    client = TestClient(main.app)
    p1 = client.post("/players", json={"name": "Alice"}).json()["player"]
    state = client.get("/game/state").json()
    alice = next(p for p in state["players"] if p["id"] == p1["id"])
    assert alice["automation"]["min_cash_reserve"] == 200


def test_manual_roll_blocks_second_roll_until_next_turn():
    client = TestClient(main.app)
    p1 = client.post("/players", json={"name": "Alice"}).json()["player"]
    client.post("/players", json={"name": "Bob"})
    client.post(f"/players/{p1['id']}/automation", json={"enabled": False})

    r1 = client.post("/automation/roll", json={"die1": 1, "die2": 2})
    assert r1.status_code == 200
    assert client.get("/game/state").json()["automation"]["manual_turn_rolled"] is True

    # Second roll or step before Next Turn must be rejected
    r2 = client.post("/automation/roll", json={"die1": 2, "die2": 3})
    assert r2.status_code == 400
    s2 = client.post("/automation/step", json={"force": True, "die1": 2, "die2": 3})
    assert s2.status_code == 400

    # After Next Turn, Bob can roll
    assert client.post("/turn/next").status_code == 200
    r3 = client.post("/automation/roll", json={"die1": 1, "die2": 2})
    assert r3.status_code == 200


def test_next_turn_blocked_during_pending_payment():
    client = TestClient(main.app)
    p1 = client.post("/players", json={"name": "Alice"}).json()["player"]
    client.post("/players", json={"name": "Bob"})

    main.game_state.players[p1["id"]].cash = 50
    client.post("/automation/step", json={"die1": 1, "die2": 3})  # Income Tax £200

    assert client.get("/game/state").json()["automation"]["pending_payment"] is not None
    assert client.post("/turn/next").status_code == 400


def test_settled_third_turn_jail_fine_releases_and_moves_player():
    client = TestClient(main.app)
    p1 = client.post("/players", json={"name": "Alice"}).json()["player"]
    client.post("/players", json={"name": "Bob"})

    alice = main.game_state.players[p1["id"]]
    alice.position = 10
    alice.in_jail = True
    alice.jail_turns = 2
    alice.cash = 30
    alice.automation.auto_pay_jail_fine = False
    alice.automation.auto_buy = False

    # 3rd failed doubles attempt (1+2=3): cannot cover £50 fine -> pending payment
    client.post("/automation/step", json={"die1": 1, "die2": 2})
    state = client.get("/game/state").json()
    assert state["automation"]["pending_payment"] is not None
    assert state["players"][0]["in_jail"] is True

    # Raise £20 and settle -> Alice should leave Jail, move 3 spaces to pos 13 (Whitehall), and advance turn to Bob
    client.post("/transfer", json={"from_player_id": None, "to_player_id": p1["id"], "amount": 20})
    settle = client.post("/automation/settle-pending")
    assert settle.status_code == 200

    state = client.get("/game/state").json()
    alice_state = next(p for p in state["players"] if p["id"] == p1["id"])
    assert alice_state["in_jail"] is False
    assert alice_state["jail_turns"] == 0
    assert alice_state["position"] == 13
    assert state["free_parking_pot"] == 50
    assert state["current_turn_index"] == 1


def test_chairman_pending_payment_stays_balanced_when_player_leaves():
    client = TestClient(main.app)
    p1 = client.post("/players", json={"name": "Alice"}).json()["player"]
    p2 = client.post("/players", json={"name": "Bob"}).json()["player"]
    p3 = client.post("/players", json={"name": "Carol"}).json()["player"]

    chairman_idx = next(i for i, c in enumerate(CHANCE_CARDS) if c["action"] == "pay_each_player")
    main.game_state.chance_deck = [chairman_idx] + [i for i in range(len(CHANCE_CARDS)) if i != chairman_idx]
    main.game_state.players[p1["id"]].position = 4
    main.game_state.players[p1["id"]].cash = 60  # Cannot cover £100 (2 other players * £50)

    client.post("/automation/step", json={"die1": 1, "die2": 2})  # pos 7 = Chance
    state = client.get("/game/state").json()
    assert state["automation"]["pending_payment"]["amount"] == 100

    # Carol leaves before settlement -> amount updates to £50 (only Bob left)
    client.delete(f"/players/{p3['id']}")
    state = client.get("/game/state").json()
    assert state["automation"]["pending_payment"]["amount"] == 50

    settle = client.post("/automation/settle-pending")
    assert settle.status_code == 200
    state = client.get("/game/state").json()
    alice_state = next(p for p in state["players"] if p["id"] == p1["id"])
    bob_state = next(p for p in state["players"] if p["id"] == p2["id"])
    assert alice_state["cash"] == 10  # 60 - 50
    assert bob_state["cash"] == 1550  # 1500 + 50


def test_birthday_card_preserves_unpaid_obligation():
    client = TestClient(main.app)
    p1 = client.post("/players", json={"name": "Alice"}).json()["player"]
    p2 = client.post("/players", json={"name": "Bob"}).json()["player"]
    p3 = client.post("/players", json={"name": "Carol"}).json()["player"]

    bday_idx = next(i for i, c in enumerate(COMMUNITY_CHEST_CARDS) if c["action"] == "collect_from_all")
    main.game_state.community_chest_deck = [bday_idx] + [i for i in range(len(COMMUNITY_CHEST_CARDS)) if i != bday_idx]
    main.game_state.players[p2["id"]].cash = 3  # Bob short of £10; Carol has £1500

    client.post("/automation/step", json={"die1": 1, "die2": 1})  # pos 2 = Community Chest (doubles!)
    state = client.get("/game/state").json()
    # Carol paid £10 immediately; Bob owes £10 as pending payment
    alice_state = next(p for p in state["players"] if p["id"] == p1["id"])
    carol_state = next(p for p in state["players"] if p["id"] == p3["id"])
    assert alice_state["cash"] == 1510
    assert carol_state["cash"] == 1490
    assert state["automation"]["pending_payment"]["player_id"] == p2["id"]
    assert state["automation"]["pending_payment"]["to_player_id"] == p1["id"]
    assert state["automation"]["pending_payment"]["amount"] == 10

    # Bob raises £10 and settles -> Alice receives Bob's £10 and keeps her doubles extra turn
    client.post("/transfer", json={"from_player_id": None, "to_player_id": p2["id"], "amount": 10})
    assert client.post("/automation/settle-pending").status_code == 200
    state = client.get("/game/state").json()
    alice_state = next(p for p in state["players"] if p["id"] == p1["id"])
    bob_state = next(p for p in state["players"] if p["id"] == p2["id"])
    assert alice_state["cash"] == 1520
    assert bob_state["cash"] == 3
    assert state["current_turn_index"] == 0  # Alice rolled doubles so still her turn


def test_goojf_card_kept_out_of_deck_until_used():
    client = TestClient(main.app)
    p1 = client.post("/players", json={"name": "Alice"}).json()["player"]

    goojf_idx = main.CHANCE_GOOJF_IDX
    main.game_state.chance_deck = [goojf_idx] + [i for i in range(len(CHANCE_CARDS)) if i != goojf_idx]
    main.game_state.players[p1["id"]].position = 4

    client.post("/automation/step", json={"die1": 1, "die2": 2})  # pos 7 = Chance -> draws GOOJF
    assert main.game_state.players[p1["id"]].get_out_of_jail_cards == 1
    assert goojf_idx not in main.game_state.chance_deck

    # Send Alice to Jail -> next turn uses GOOJF and returns it to Chance deck
    main.game_state.players[p1["id"]].in_jail = True
    main.game_state.players[p1["id"]].position = 10
    client.post("/automation/step", json={"die1": 1, "die2": 2})
    assert main.game_state.players[p1["id"]].get_out_of_jail_cards == 0
    assert goojf_idx in main.game_state.chance_deck


def test_non_finite_turn_delay_rejected():
    client = TestClient(main.app)
    r_nan = client.post(
        "/automation/config",
        content='{"turn_delay_seconds": NaN}',
        headers={"Content-Type": "application/json"},
    )
    assert r_nan.status_code in (400, 422)
    r_inf = client.post(
        "/automation/config",
        content='{"turn_delay_seconds": Infinity}',
        headers={"Content-Type": "application/json"},
    )
    assert r_inf.status_code in (400, 422)


def test_server_schedule_countdown_exposed():
    client = TestClient(main.app)
    client.post("/players", json={"name": "Alice"})
    assert client.get("/game/state").json()["automation"]["next_turn_in_seconds"] is None

    client.post("/automation/config", json={"enabled": True, "turn_delay_seconds": 5})
    state = client.get("/game/state").json()
    assert state["automation"]["next_turn_in_seconds"] is not None
    assert 0 <= state["automation"]["next_turn_in_seconds"] <= 5.0

