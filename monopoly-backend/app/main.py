from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from contextlib import asynccontextmanager
from pydantic import BaseModel, Field
from typing import Optional, List
from enum import Enum
from datetime import datetime
import asyncio
import math
import os
import json
import random
import time

from app.board_data import (
    BOARD_SPACES,
    CHANCE_CARDS,
    COMMUNITY_CHEST_CARDS,
    format_card_text,
    get_space_name,
)

SAVE_FILE = os.path.join(os.path.dirname(__file__), "..", "game_state.json")

CHANCE_GOOJF_IDX = next(i for i, c in enumerate(CHANCE_CARDS) if c["action"] == "get_out_of_jail")
CC_GOOJF_IDX = next(i for i, c in enumerate(COMMUNITY_CHEST_CARDS) if c["action"] == "get_out_of_jail")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    task = asyncio.create_task(_automation_scheduler_loop())
    try:
        yield
    finally:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass


app = FastAPI(lifespan=lifespan)

# Disable CORS. Do not remove this for full-stack development.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allows all origins
    allow_credentials=True,
    allow_methods=["*"],  # Allows all methods
    allow_headers=["*"],  # Allows all headers
)

class PropertyType(str, Enum):
    PROPERTY = "property"
    STATION = "station"
    UTILITY = "utility"

class PropertyColor(str, Enum):
    BROWN = "brown"
    LIGHT_BLUE = "light_blue"
    PINK = "pink"
    ORANGE = "orange"
    RED = "red"
    YELLOW = "yellow"
    GREEN = "green"
    DARK_BLUE = "dark_blue"
    STATION = "station"
    UTILITY = "utility"

PROPERTIES_DATA = {
    "old_kent_road": {
        "name": "Old Kent Road",
        "type": PropertyType.PROPERTY,
        "color": PropertyColor.BROWN,
        "purchase_cost": 60,
        "mortgage_value": 30,
        "house_cost": 50,
        "rent": {"0": 2, "1": 10, "2": 30, "3": 90, "4": 160, "hotel": 250}
    },
    "whitechapel_road": {
        "name": "Whitechapel Road",
        "type": PropertyType.PROPERTY,
        "color": PropertyColor.BROWN,
        "purchase_cost": 60,
        "mortgage_value": 30,
        "house_cost": 50,
        "rent": {"0": 4, "1": 20, "2": 60, "3": 180, "4": 320, "hotel": 450}
    },
    "angel_islington": {
        "name": "The Angel Islington",
        "type": PropertyType.PROPERTY,
        "color": PropertyColor.LIGHT_BLUE,
        "purchase_cost": 100,
        "mortgage_value": 50,
        "house_cost": 50,
        "rent": {"0": 6, "1": 30, "2": 90, "3": 270, "4": 400, "hotel": 550}
    },
    "euston_road": {
        "name": "Euston Road",
        "type": PropertyType.PROPERTY,
        "color": PropertyColor.LIGHT_BLUE,
        "purchase_cost": 100,
        "mortgage_value": 50,
        "house_cost": 50,
        "rent": {"0": 6, "1": 30, "2": 90, "3": 270, "4": 400, "hotel": 550}
    },
    "pentonville_road": {
        "name": "Pentonville Road",
        "type": PropertyType.PROPERTY,
        "color": PropertyColor.LIGHT_BLUE,
        "purchase_cost": 120,
        "mortgage_value": 60,
        "house_cost": 50,
        "rent": {"0": 8, "1": 40, "2": 100, "3": 300, "4": 450, "hotel": 600}
    },
    "pall_mall": {
        "name": "Pall Mall",
        "type": PropertyType.PROPERTY,
        "color": PropertyColor.PINK,
        "purchase_cost": 140,
        "mortgage_value": 70,
        "house_cost": 100,
        "rent": {"0": 10, "1": 50, "2": 150, "3": 450, "4": 625, "hotel": 750}
    },
    "whitehall": {
        "name": "Whitehall",
        "type": PropertyType.PROPERTY,
        "color": PropertyColor.PINK,
        "purchase_cost": 140,
        "mortgage_value": 70,
        "house_cost": 100,
        "rent": {"0": 10, "1": 50, "2": 150, "3": 450, "4": 625, "hotel": 750}
    },
    "northumberland_avenue": {
        "name": "Northumberland Avenue",
        "type": PropertyType.PROPERTY,
        "color": PropertyColor.PINK,
        "purchase_cost": 160,
        "mortgage_value": 80,
        "house_cost": 100,
        "rent": {"0": 12, "1": 60, "2": 180, "3": 500, "4": 700, "hotel": 900}
    },
    "bow_street": {
        "name": "Bow Street",
        "type": PropertyType.PROPERTY,
        "color": PropertyColor.ORANGE,
        "purchase_cost": 180,
        "mortgage_value": 90,
        "house_cost": 100,
        "rent": {"0": 14, "1": 70, "2": 200, "3": 550, "4": 750, "hotel": 950}
    },
    "marlborough_street": {
        "name": "Marlborough Street",
        "type": PropertyType.PROPERTY,
        "color": PropertyColor.ORANGE,
        "purchase_cost": 180,
        "mortgage_value": 90,
        "house_cost": 100,
        "rent": {"0": 14, "1": 70, "2": 200, "3": 550, "4": 750, "hotel": 950}
    },
    "vine_street": {
        "name": "Vine Street",
        "type": PropertyType.PROPERTY,
        "color": PropertyColor.ORANGE,
        "purchase_cost": 200,
        "mortgage_value": 100,
        "house_cost": 100,
        "rent": {"0": 16, "1": 80, "2": 220, "3": 600, "4": 800, "hotel": 1000}
    },
    "strand": {
        "name": "Strand",
        "type": PropertyType.PROPERTY,
        "color": PropertyColor.RED,
        "purchase_cost": 220,
        "mortgage_value": 110,
        "house_cost": 150,
        "rent": {"0": 18, "1": 90, "2": 250, "3": 700, "4": 875, "hotel": 1050}
    },
    "fleet_street": {
        "name": "Fleet Street",
        "type": PropertyType.PROPERTY,
        "color": PropertyColor.RED,
        "purchase_cost": 220,
        "mortgage_value": 110,
        "house_cost": 150,
        "rent": {"0": 18, "1": 90, "2": 250, "3": 700, "4": 875, "hotel": 1050}
    },
    "trafalgar_square": {
        "name": "Trafalgar Square",
        "type": PropertyType.PROPERTY,
        "color": PropertyColor.RED,
        "purchase_cost": 240,
        "mortgage_value": 120,
        "house_cost": 150,
        "rent": {"0": 20, "1": 100, "2": 300, "3": 750, "4": 925, "hotel": 1100}
    },
    "leicester_square": {
        "name": "Leicester Square",
        "type": PropertyType.PROPERTY,
        "color": PropertyColor.YELLOW,
        "purchase_cost": 260,
        "mortgage_value": 130,
        "house_cost": 150,
        "rent": {"0": 22, "1": 110, "2": 330, "3": 800, "4": 975, "hotel": 1150}
    },
    "coventry_street": {
        "name": "Coventry Street",
        "type": PropertyType.PROPERTY,
        "color": PropertyColor.YELLOW,
        "purchase_cost": 260,
        "mortgage_value": 130,
        "house_cost": 150,
        "rent": {"0": 22, "1": 110, "2": 330, "3": 800, "4": 975, "hotel": 1150}
    },
    "piccadilly": {
        "name": "Piccadilly",
        "type": PropertyType.PROPERTY,
        "color": PropertyColor.YELLOW,
        "purchase_cost": 280,
        "mortgage_value": 140,
        "house_cost": 150,
        "rent": {"0": 24, "1": 120, "2": 360, "3": 850, "4": 1025, "hotel": 1200}
    },
    "regent_street": {
        "name": "Regent Street",
        "type": PropertyType.PROPERTY,
        "color": PropertyColor.GREEN,
        "purchase_cost": 300,
        "mortgage_value": 150,
        "house_cost": 200,
        "rent": {"0": 26, "1": 130, "2": 390, "3": 900, "4": 1100, "hotel": 1275}
    },
    "oxford_street": {
        "name": "Oxford Street",
        "type": PropertyType.PROPERTY,
        "color": PropertyColor.GREEN,
        "purchase_cost": 300,
        "mortgage_value": 150,
        "house_cost": 200,
        "rent": {"0": 26, "1": 130, "2": 390, "3": 900, "4": 1100, "hotel": 1275}
    },
    "bond_street": {
        "name": "Bond Street",
        "type": PropertyType.PROPERTY,
        "color": PropertyColor.GREEN,
        "purchase_cost": 320,
        "mortgage_value": 160,
        "house_cost": 200,
        "rent": {"0": 28, "1": 150, "2": 450, "3": 1000, "4": 1200, "hotel": 1400}
    },
    "park_lane": {
        "name": "Park Lane",
        "type": PropertyType.PROPERTY,
        "color": PropertyColor.DARK_BLUE,
        "purchase_cost": 350,
        "mortgage_value": 175,
        "house_cost": 200,
        "rent": {"0": 35, "1": 175, "2": 500, "3": 1100, "4": 1300, "hotel": 1500}
    },
    "mayfair": {
        "name": "Mayfair",
        "type": PropertyType.PROPERTY,
        "color": PropertyColor.DARK_BLUE,
        "purchase_cost": 400,
        "mortgage_value": 200,
        "house_cost": 200,
        "rent": {"0": 50, "1": 200, "2": 600, "3": 1400, "4": 1700, "hotel": 2000}
    },
    "kings_cross_station": {
        "name": "King's Cross Station",
        "type": PropertyType.STATION,
        "color": PropertyColor.STATION,
        "purchase_cost": 200,
        "mortgage_value": 100
    },
    "marylebone_station": {
        "name": "Marylebone Station",
        "type": PropertyType.STATION,
        "color": PropertyColor.STATION,
        "purchase_cost": 200,
        "mortgage_value": 100
    },
    "fenchurch_street_station": {
        "name": "Fenchurch Street Station",
        "type": PropertyType.STATION,
        "color": PropertyColor.STATION,
        "purchase_cost": 200,
        "mortgage_value": 100
    },
    "liverpool_street_station": {
        "name": "Liverpool Street Station",
        "type": PropertyType.STATION,
        "color": PropertyColor.STATION,
        "purchase_cost": 200,
        "mortgage_value": 100
    },
    "electric_company": {
        "name": "Electric Company",
        "type": PropertyType.UTILITY,
        "color": PropertyColor.UTILITY,
        "purchase_cost": 150,
        "mortgage_value": 75
    },
    "water_works": {
        "name": "Water Works",
        "type": PropertyType.UTILITY,
        "color": PropertyColor.UTILITY,
        "purchase_cost": 150,
        "mortgage_value": 75
    }
}

STATION_RENT = {1: 25, 2: 50, 3: 100, 4: 200}

GAME_VERSIONS = ["london", "edinburgh"]

EDINBURGH_NAMES = {
    "old_kent_road": "Arthurs Seat",
    "whitechapel_road": "Calton Hill",
    "angel_islington": "Museum Of Childhood",
    "euston_road": "Museum of Edinburgh",
    "pentonville_road": "Edinburgh Zoo",
    "pall_mall": "Heart of Midlothian FC",
    "whitehall": "Hibernian FC",
    "northumberland_avenue": "Murrayfield",
    "bow_street": "Edinburgh St James",
    "marlborough_street": "Omni",
    "vine_street": "Multrees Walk",
    "strand": "Princes Street",
    "fleet_street": "Edinburgh News",
    "trafalgar_square": "Royal Mile",
    "leicester_square": "The Caledonian",
    "coventry_street": "Scottish Parliament",
    "piccadilly": "The Fringe",
    "regent_street": "George Watson College",
    "oxford_street": "Merchiston Castle School",
    "bond_street": "University of Edinburgh",
    "park_lane": "Scott Monument",
    "mayfair": "Edinburgh Castle",
    "kings_cross_station": "Edinburgh Airport",
    "marylebone_station": "Haymarket Station",
    "fenchurch_street_station": "Forth Bridge",
    "liverpool_street_station": "Waverley Station",
    "electric_company": "Scotmid Coop",
    "water_works": "Water of Leith",
}

COLOR_GROUPS = {
    PropertyColor.BROWN: ["old_kent_road", "whitechapel_road"],
    PropertyColor.LIGHT_BLUE: ["angel_islington", "euston_road", "pentonville_road"],
    PropertyColor.PINK: ["pall_mall", "whitehall", "northumberland_avenue"],
    PropertyColor.ORANGE: ["bow_street", "marlborough_street", "vine_street"],
    PropertyColor.RED: ["strand", "fleet_street", "trafalgar_square"],
    PropertyColor.YELLOW: ["leicester_square", "coventry_street", "piccadilly"],
    PropertyColor.GREEN: ["regent_street", "oxford_street", "bond_street"],
    PropertyColor.DARK_BLUE: ["park_lane", "mayfair"],
}

class PlayerAutomationConfig(BaseModel):
    enabled: bool = True
    auto_buy: bool = True
    min_cash_reserve: int = 200
    auto_pay_jail_fine: bool = True
    auto_build: bool = False


class Player(BaseModel):
    id: int
    name: str
    cash: int = 1500
    properties: dict = {}
    position: int = 0
    in_jail: bool = False
    jail_turns: int = 0
    get_out_of_jail_cards: int = 0
    held_goojf_decks: list[str] = Field(default_factory=list)
    consecutive_doubles: int = 0
    automation: PlayerAutomationConfig = Field(default_factory=PlayerAutomationConfig)

class OwnedProperty(BaseModel):
    property_id: str
    houses: int = 0
    has_hotel: bool = False
    is_mortgaged: bool = False

class Transaction(BaseModel):
    id: int
    timestamp: str
    type: str
    from_entity: str
    to_entity: str
    amount: int
    description: str


def _new_shuffled_deck(size: int, exclude: Optional[set[int]] = None) -> list[int]:
    excluded = exclude or set()
    deck = [i for i in range(size) if i not in excluded]
    random.shuffle(deck)
    return deck


class GameState:
    def __init__(self):
        self.players: dict[int, Player] = {}
        self.owned_properties: dict[str, OwnedProperty] = {}
        self.property_owners: dict[str, int] = {}
        self.free_parking_pot: int = 0
        self.next_player_id: int = 1
        self.version: str = "london"
        self.transactions: list[Transaction] = []
        self.next_transaction_id: int = 1
        self.turn_order: list[int] = []
        self.current_turn_index: int = 0
        self.automation_enabled: bool = False
        self.turn_delay_seconds: float = 6.0
        self.automation_pause_reason: Optional[str] = None
        self.pending_payment: Optional[dict] = None
        self.last_turn_event: Optional[dict] = None
        self.manual_turn_rolled: bool = False
        self.chance_deck: list[int] = _new_shuffled_deck(len(CHANCE_CARDS))
        self.community_chest_deck: list[int] = _new_shuffled_deck(len(COMMUNITY_CHEST_CARDS))
        self.next_auto_step_at: Optional[float] = None

def save_game_state():
    data = {
        "players": {str(k): v.model_dump() for k, v in game_state.players.items()},
        "owned_properties": {k: v.model_dump() for k, v in game_state.owned_properties.items()},
        "property_owners": game_state.property_owners,
        "free_parking_pot": game_state.free_parking_pot,
        "next_player_id": game_state.next_player_id,
        "version": game_state.version,
        "transactions": [t.model_dump() for t in game_state.transactions],
        "next_transaction_id": game_state.next_transaction_id,
        "turn_order": game_state.turn_order,
        "current_turn_index": game_state.current_turn_index,
        "automation_enabled": game_state.automation_enabled,
        "turn_delay_seconds": game_state.turn_delay_seconds,
        "automation_pause_reason": game_state.automation_pause_reason,
        "pending_payment": game_state.pending_payment,
        "last_turn_event": game_state.last_turn_event,
        "manual_turn_rolled": game_state.manual_turn_rolled,
        "chance_deck": game_state.chance_deck,
        "community_chest_deck": game_state.community_chest_deck,
    }
    with open(SAVE_FILE, "w") as f:
        json.dump(data, f, indent=2)

def load_game_state():
    if not os.path.exists(SAVE_FILE):
        return
    try:
        with open(SAVE_FILE, "r") as f:
            data = json.load(f)
        game_state.players = {int(k): Player(**v) for k, v in data.get("players", {}).items()}
        game_state.owned_properties = {k: OwnedProperty(**v) for k, v in data.get("owned_properties", {}).items()}
        game_state.property_owners = data.get("property_owners", {})
        game_state.free_parking_pot = data.get("free_parking_pot", 0)
        game_state.next_player_id = data.get("next_player_id", 1)
        game_state.version = data.get("version", "london")
        game_state.transactions = [Transaction(**t) for t in data.get("transactions", [])]
        game_state.next_transaction_id = data.get("next_transaction_id", 1)
        game_state.turn_order = data.get("turn_order", [])
        game_state.current_turn_index = data.get("current_turn_index", 0)
        game_state.automation_enabled = data.get("automation_enabled", False)
        raw_delay = float(data.get("turn_delay_seconds", 6.0))
        game_state.turn_delay_seconds = raw_delay if (math.isfinite(raw_delay) and 1 <= raw_delay <= 60) else 6.0
        game_state.automation_pause_reason = data.get("automation_pause_reason", None)
        game_state.pending_payment = data.get("pending_payment", None)
        game_state.last_turn_event = data.get("last_turn_event", None)
        game_state.manual_turn_rolled = data.get("manual_turn_rolled", False)
        game_state.chance_deck = data.get("chance_deck") or _new_shuffled_deck(len(CHANCE_CARDS))
        game_state.community_chest_deck = data.get("community_chest_deck") or _new_shuffled_deck(len(COMMUNITY_CHEST_CARDS))
        # Backfill held_goojf_decks for legacy count-only saves and remove held GOOJF cards from decks
        for p in game_state.players.values():
            while len(p.held_goojf_decks) < p.get_out_of_jail_cards:
                if "chance" not in p.held_goojf_decks:
                    p.held_goojf_decks.append("chance")
                else:
                    p.held_goojf_decks.append("community_chest")
            p.get_out_of_jail_cards = len(p.held_goojf_decks)
            if "chance" in p.held_goojf_decks and CHANCE_GOOJF_IDX in game_state.chance_deck:
                game_state.chance_deck.remove(CHANCE_GOOJF_IDX)
            if "community_chest" in p.held_goojf_decks and CC_GOOJF_IDX in game_state.community_chest_deck:
                game_state.community_chest_deck.remove(CC_GOOJF_IDX)
        game_state.next_auto_step_at = None
    except (json.JSONDecodeError, KeyError, TypeError):
        pass

game_state = GameState()
load_game_state()

def get_display_name(property_id: str) -> str:
    if game_state.version == "edinburgh" and property_id in EDINBURGH_NAMES:
        return EDINBURGH_NAMES[property_id]
    return PROPERTIES_DATA[property_id]["name"]

def get_player_name(player_id: Optional[int]) -> str:
    if player_id is None:
        return "Bank"
    if player_id in game_state.players:
        return game_state.players[player_id].name
    return f"Player {player_id}"

def add_transaction(trans_type: str, from_entity: str, to_entity: str, amount: int, description: str):
    transaction = Transaction(
        id=game_state.next_transaction_id,
        timestamp=datetime.now().isoformat(),
        type=trans_type,
        from_entity=from_entity,
        to_entity=to_entity,
        amount=amount,
        description=description
    )
    game_state.transactions.append(transaction)
    game_state.next_transaction_id += 1

class CreatePlayerRequest(BaseModel):
    name: str

class TransferMoneyRequest(BaseModel):
    from_player_id: Optional[int] = None
    to_player_id: Optional[int] = None
    amount: int
    is_fine: bool = False

class BuyPropertyRequest(BaseModel):
    player_id: int
    property_id: str

class MortgageRequest(BaseModel):
    player_id: int
    property_id: str

class BuildHouseRequest(BaseModel):
    player_id: int
    property_id: str

class PayRentRequest(BaseModel):
    from_player_id: int
    property_id: str
    dice_roll: Optional[int] = None

class CollectFreeParkingRequest(BaseModel):
    player_id: int

class SellPropertyRequest(BaseModel):
    player_id: int
    property_id: str

class TransferPropertyRequest(BaseModel):
    from_player_id: int
    to_player_id: int
    property_id: str
    sale_price: Optional[int] = None

class SetVersionRequest(BaseModel):
    version: str

class ReceiveFromAllRequest(BaseModel):
    player_id: int
    amount: int

class TransferAllCashRequest(BaseModel):
    from_player_id: int
    to_player_id: int

class TransferAllPropertiesRequest(BaseModel):
    from_player_id: int
    to_player_id: int

class SellAllBuildingsRequest(BaseModel):
    player_id: int

class SellAllPropertiesRequest(BaseModel):
    player_id: int

class CashOutRequest(BaseModel):
    player_id: int

class ReorderPlayersRequest(BaseModel):
    turn_order: List[int]

class AutomationConfigRequest(BaseModel):
    enabled: Optional[bool] = None
    turn_delay_seconds: Optional[float] = None

class PlayerAutomationRequest(BaseModel):
    enabled: Optional[bool] = None
    auto_buy: Optional[bool] = None
    min_cash_reserve: Optional[int] = None
    auto_pay_jail_fine: Optional[bool] = None
    auto_build: Optional[bool] = None

class AutomationStepRequest(BaseModel):
    force: bool = False
    die1: Optional[int] = None
    die2: Optional[int] = None

class ManualRollRequest(BaseModel):
    die1: Optional[int] = None
    die2: Optional[int] = None

@app.get("/healthz")
async def healthz():
    return {"status": "ok"}

@app.get("/game/versions")
async def get_game_versions():
    return {"versions": GAME_VERSIONS, "current_version": game_state.version}

@app.post("/game/version")
async def set_game_version(request: SetVersionRequest):
    if request.version not in GAME_VERSIONS:
        raise HTTPException(status_code=400, detail=f"Invalid version. Must be one of: {GAME_VERSIONS}")
    if len(game_state.players) > 0 or len(game_state.property_owners) > 0:
        raise HTTPException(status_code=400, detail="Cannot change version mid-game. Reset the game first.")
    game_state.version = request.version
    save_game_state()
    return {"message": f"Game version set to {request.version}", "version": request.version}

def build_board_payload():
    spaces = []
    for space in BOARD_SPACES:
        item = {
            "index": space["index"],
            "type": space["type"],
            "name": get_space_name(space["index"], get_display_name),
        }
        if space["type"] == "tax":
            item["amount"] = space["amount"]
        elif space["type"] == "property":
            prop_id = space["property_id"]
            prop_data = PROPERTIES_DATA[prop_id]
            owner_id = game_state.property_owners.get(prop_id)
            owned = game_state.owned_properties.get(prop_id)
            item.update({
                "property_id": prop_id,
                "property_type": prop_data["type"].value if isinstance(prop_data["type"], Enum) else prop_data["type"],
                "color": prop_data["color"].value if isinstance(prop_data["color"], Enum) else prop_data["color"],
                "purchase_cost": prop_data["purchase_cost"],
                "mortgage_value": prop_data["mortgage_value"],
                "house_cost": prop_data.get("house_cost"),
                "rent": prop_data.get("rent"),
                "owner_id": owner_id,
                "owner_name": get_player_name(owner_id) if owner_id is not None else None,
                "houses": owned.houses if owned else 0,
                "has_hotel": owned.has_hotel if owned else False,
                "is_mortgaged": owned.is_mortgaged if owned else False,
            })
        spaces.append(item)
    return spaces


def _is_waiting_for_manual() -> bool:
    if not game_state.turn_order:
        return False
    curr_id = game_state.turn_order[game_state.current_turn_index]
    curr_player = game_state.players.get(curr_id)
    if not curr_player:
        return False
    return not curr_player.automation.enabled


def _is_automation_runnable() -> bool:
    return (
        game_state.automation_enabled
        and len(game_state.turn_order) > 0
        and not _is_waiting_for_manual()
        and game_state.pending_payment is None
        and not game_state.manual_turn_rolled
    )


def _sync_automation_schedule(reset: bool = False):
    if _is_automation_runnable():
        if reset or game_state.next_auto_step_at is None:
            game_state.next_auto_step_at = time.monotonic() + game_state.turn_delay_seconds
    else:
        game_state.next_auto_step_at = None


async def _automation_scheduler_loop():
    while True:
        await asyncio.sleep(0.25)
        if _is_automation_runnable():
            if game_state.next_auto_step_at is None:
                game_state.next_auto_step_at = time.monotonic() + game_state.turn_delay_seconds
            elif time.monotonic() >= game_state.next_auto_step_at:
                game_state.next_auto_step_at = None
                try:
                    execute_turn(manual=False)
                except HTTPException:
                    pass
                _sync_automation_schedule(reset=True)
        else:
            game_state.next_auto_step_at = None


@app.get("/game/state")
async def get_game_state():
    players_list = []
    for player in game_state.players.values():
        player_properties = []
        for prop_id, owner_id in game_state.property_owners.items():
            if owner_id == player.id:
                owned_prop = game_state.owned_properties.get(prop_id)
                prop_data = PROPERTIES_DATA[prop_id].copy()
                prop_data["property_id"] = prop_id
                prop_data["name"] = get_display_name(prop_id)
                if owned_prop:
                    prop_data["houses"] = owned_prop.houses
                    prop_data["has_hotel"] = owned_prop.has_hotel
                    prop_data["is_mortgaged"] = owned_prop.is_mortgaged
                player_properties.append(prop_data)
        players_list.append({
            "id": player.id,
            "name": player.name,
            "cash": player.cash,
            "properties": player_properties,
            "position": player.position,
            "space_name": get_space_name(player.position, get_display_name),
            "in_jail": player.in_jail,
            "jail_turns": player.jail_turns,
            "get_out_of_jail_cards": player.get_out_of_jail_cards,
            "consecutive_doubles": player.consecutive_doubles,
            "automation": player.automation.model_dump(),
        })
    
    available_props = []
    for prop_id in PROPERTIES_DATA:
        if prop_id not in game_state.property_owners:
            prop_data = PROPERTIES_DATA[prop_id].copy()
            prop_data["property_id"] = prop_id
            prop_data["name"] = get_display_name(prop_id)
            available_props.append(prop_data)
    
    _sync_automation_schedule(reset=False)
    next_turn_in = (
        round(max(0.0, game_state.next_auto_step_at - time.monotonic()), 1)
        if game_state.next_auto_step_at is not None
        else None
    )

    return {
        "players": players_list,
        "free_parking_pot": game_state.free_parking_pot,
        "available_properties": available_props,
        "version": game_state.version,
        "versions": GAME_VERSIONS,
        "turn_order": game_state.turn_order,
        "current_turn_index": game_state.current_turn_index,
        "board": build_board_payload(),
        "automation": {
            "enabled": game_state.automation_enabled,
            "turn_delay_seconds": game_state.turn_delay_seconds,
            "next_turn_in_seconds": next_turn_in,
            "pause_reason": game_state.automation_pause_reason,
            "waiting_for_manual": _is_waiting_for_manual(),
            "manual_turn_rolled": game_state.manual_turn_rolled,
            "pending_payment": game_state.pending_payment,
            "last_turn_event": game_state.last_turn_event,
        },
    }

@app.get("/properties")
async def get_all_properties():
    props = []
    for prop_id, data in PROPERTIES_DATA.items():
        prop_data = data.copy()
        prop_data["property_id"] = prop_id
        prop_data["name"] = get_display_name(prop_id)
        props.append(prop_data)
    return {"properties": props}

@app.post("/players")
async def create_player(request: CreatePlayerRequest):
    if len(game_state.players) >= 8:
        raise HTTPException(status_code=400, detail="Maximum 8 players allowed")
    
    player = Player(
        id=game_state.next_player_id,
        name=request.name
    )
    game_state.players[player.id] = player
    game_state.turn_order.append(player.id)
    game_state.next_player_id += 1
    _sync_automation_schedule(reset=False)
    save_game_state()
    
    return {"player": {"id": player.id, "name": player.name, "cash": player.cash}}

@app.delete("/players/{player_id}")
async def remove_player(player_id: int):
    if player_id not in game_state.players:
        raise HTTPException(status_code=404, detail="Player not found")

    removed_player = game_state.players[player_id]
    while removed_player.held_goojf_decks:
        _return_goojf_card(removed_player)
    
    props_to_remove = [prop_id for prop_id, owner_id in game_state.property_owners.items() if owner_id == player_id]
    for prop_id in props_to_remove:
        del game_state.property_owners[prop_id]
        if prop_id in game_state.owned_properties:
            del game_state.owned_properties[prop_id]
    
    if player_id in game_state.turn_order:
        removed_index = game_state.turn_order.index(player_id)
        game_state.turn_order.remove(player_id)
        if game_state.current_turn_index >= len(game_state.turn_order) and len(game_state.turn_order) > 0:
            game_state.current_turn_index = 0
        elif removed_index < game_state.current_turn_index:
            game_state.current_turn_index -= 1
    
    del game_state.players[player_id]

    if game_state.pending_payment:
        pending = game_state.pending_payment
        # Prune removed player from any queued obligations
        if pending.get("queued_payments"):
            pending["queued_payments"] = [
                q for q in pending["queued_payments"]
                if q.get("player_id") != player_id and q.get("to_player_id") != player_id
            ]
        # Prune removed player from Chairman recipient list and keep total accurate
        if pending.get("each_other_player") and pending.get("recipient_ids") is not None:
            pending["recipient_ids"] = [rid for rid in pending["recipient_ids"] if rid != player_id and rid in game_state.players]
            per_player = pending.get("per_player_amount") or 0
            pending["amount"] = per_player * len(pending["recipient_ids"])
            if pending["amount"] <= 0:
                game_state.pending_payment = None
                game_state.automation_pause_reason = None
        if game_state.pending_payment and (
            pending.get("player_id") == player_id
            or pending.get("to_player_id") == player_id
        ):
            game_state.pending_payment = None
            game_state.automation_pause_reason = None
            _advance_queued_pending_or_finish(pending, [], advance_turn_on_empty=False)

    _sync_automation_schedule(reset=True)
    save_game_state()
    return {"message": "Player removed"}

@app.post("/transfer")
async def transfer_money(request: TransferMoneyRequest):
    if request.from_player_id is not None and request.from_player_id not in game_state.players:
        raise HTTPException(status_code=404, detail="From player not found")
    if request.to_player_id is not None and request.to_player_id not in game_state.players:
        raise HTTPException(status_code=404, detail="To player not found")
    
    from_name = get_player_name(request.from_player_id)
    
    if request.from_player_id is not None:
        player = game_state.players[request.from_player_id]
        if player.cash < request.amount:
            raise HTTPException(status_code=400, detail="Insufficient funds")
        player.cash -= request.amount
    
    if request.to_player_id is not None:
        game_state.players[request.to_player_id].cash += request.amount
        to_name = get_player_name(request.to_player_id)
        add_transaction("transfer", from_name, to_name, request.amount, f"{from_name} paid £{request.amount} to {to_name}")
    elif request.is_fine:
        game_state.free_parking_pot += request.amount
        add_transaction("fine", from_name, "Free Parking", request.amount, f"{from_name} paid £{request.amount} fine to Free Parking")
    else:
        add_transaction("transfer", from_name, "Bank", request.amount, f"{from_name} paid £{request.amount} to Bank")
    
    save_game_state()
    return {"message": "Transfer complete", "free_parking_pot": game_state.free_parking_pot}

@app.post("/properties/buy")
async def buy_property(request: BuyPropertyRequest):
    if request.player_id not in game_state.players:
        raise HTTPException(status_code=404, detail="Player not found")
    if request.property_id not in PROPERTIES_DATA:
        raise HTTPException(status_code=404, detail="Property not found")
    if request.property_id in game_state.property_owners:
        raise HTTPException(status_code=400, detail="Property already owned")
    
    player = game_state.players[request.player_id]
    prop_data = PROPERTIES_DATA[request.property_id]
    
    if player.cash < prop_data["purchase_cost"]:
        raise HTTPException(status_code=400, detail="Insufficient funds")
    
    player.cash -= prop_data["purchase_cost"]
    game_state.property_owners[request.property_id] = request.player_id
    game_state.owned_properties[request.property_id] = OwnedProperty(property_id=request.property_id)
    
    prop_name = get_display_name(request.property_id)
    player_name = get_player_name(request.player_id)
    add_transaction("purchase", player_name, "Bank", prop_data["purchase_cost"], f"{player_name} bought {prop_name} for £{prop_data['purchase_cost']}")
    
    save_game_state()
    
    return {"message": f"Property {prop_name} purchased", "player_cash": player.cash}

@app.post("/properties/mortgage")
async def mortgage_property(request: MortgageRequest):
    if request.player_id not in game_state.players:
        raise HTTPException(status_code=404, detail="Player not found")
    if request.property_id not in game_state.property_owners:
        raise HTTPException(status_code=404, detail="Property not owned")
    if game_state.property_owners[request.property_id] != request.player_id:
        raise HTTPException(status_code=400, detail="Player does not own this property")
    
    owned_prop = game_state.owned_properties[request.property_id]
    if owned_prop.is_mortgaged:
        raise HTTPException(status_code=400, detail="Property already mortgaged")
    if owned_prop.houses > 0 or owned_prop.has_hotel:
        raise HTTPException(status_code=400, detail="Must sell all houses/hotels before mortgaging")
    
    prop_data = PROPERTIES_DATA[request.property_id]
    player = game_state.players[request.player_id]
    
    owned_prop.is_mortgaged = True
    player.cash += prop_data["mortgage_value"]
    save_game_state()
    
    return {"message": f"Property {get_display_name(request.property_id)} mortgaged", "player_cash": player.cash}

@app.post("/properties/unmortgage")
async def unmortgage_property(request: MortgageRequest):
    if request.player_id not in game_state.players:
        raise HTTPException(status_code=404, detail="Player not found")
    if request.property_id not in game_state.property_owners:
        raise HTTPException(status_code=404, detail="Property not owned")
    if game_state.property_owners[request.property_id] != request.player_id:
        raise HTTPException(status_code=400, detail="Player does not own this property")
    
    owned_prop = game_state.owned_properties[request.property_id]
    if not owned_prop.is_mortgaged:
        raise HTTPException(status_code=400, detail="Property is not mortgaged")
    
    prop_data = PROPERTIES_DATA[request.property_id]
    player = game_state.players[request.player_id]
    unmortgage_cost = int(prop_data["mortgage_value"] * 1.1)
    
    if player.cash < unmortgage_cost:
        raise HTTPException(status_code=400, detail="Insufficient funds")
    
    owned_prop.is_mortgaged = False
    player.cash -= unmortgage_cost
    save_game_state()
    
    return {"message": f"Property {get_display_name(request.property_id)} unmortgaged", "player_cash": player.cash, "cost": unmortgage_cost}

@app.post("/properties/build")
async def build_house(request: BuildHouseRequest):
    if request.player_id not in game_state.players:
        raise HTTPException(status_code=404, detail="Player not found")
    if request.property_id not in game_state.property_owners:
        raise HTTPException(status_code=404, detail="Property not owned")
    if game_state.property_owners[request.property_id] != request.player_id:
        raise HTTPException(status_code=400, detail="Player does not own this property")
    
    prop_data = PROPERTIES_DATA[request.property_id]
    if prop_data["type"] != PropertyType.PROPERTY:
        raise HTTPException(status_code=400, detail="Cannot build on stations or utilities")
    
    color = prop_data["color"]
    color_group = COLOR_GROUPS.get(color, [])
    for prop_id in color_group:
        if prop_id not in game_state.property_owners or game_state.property_owners[prop_id] != request.player_id:
            raise HTTPException(status_code=400, detail="Must own all properties in color group to build")
    
    owned_prop = game_state.owned_properties[request.property_id]
    if owned_prop.is_mortgaged:
        raise HTTPException(status_code=400, detail="Cannot build on mortgaged property")
    if owned_prop.has_hotel:
        raise HTTPException(status_code=400, detail="Property already has a hotel")
    
    player = game_state.players[request.player_id]
    house_cost = prop_data["house_cost"]
    
    if player.cash < house_cost:
        raise HTTPException(status_code=400, detail="Insufficient funds")
    
    player.cash -= house_cost
    
    if owned_prop.houses == 4:
        owned_prop.houses = 0
        owned_prop.has_hotel = True
        save_game_state()
        return {"message": f"Hotel built on {get_display_name(request.property_id)}", "player_cash": player.cash}
    else:
        owned_prop.houses += 1
        save_game_state()
        return {"message": f"House built on {get_display_name(request.property_id)} (now {owned_prop.houses} houses)", "player_cash": player.cash}

@app.post("/properties/sell-building")
async def sell_building(request: BuildHouseRequest):
    if request.player_id not in game_state.players:
        raise HTTPException(status_code=404, detail="Player not found")
    if request.property_id not in game_state.property_owners:
        raise HTTPException(status_code=404, detail="Property not owned")
    if game_state.property_owners[request.property_id] != request.player_id:
        raise HTTPException(status_code=400, detail="Player does not own this property")
    
    prop_data = PROPERTIES_DATA[request.property_id]
    owned_prop = game_state.owned_properties[request.property_id]
    
    if not owned_prop.has_hotel and owned_prop.houses == 0:
        raise HTTPException(status_code=400, detail="No buildings to sell")
    
    player = game_state.players[request.player_id]
    sell_value = prop_data["house_cost"] // 2
    
    if owned_prop.has_hotel:
        owned_prop.has_hotel = False
        owned_prop.houses = 4
        player.cash += sell_value
        save_game_state()
        return {"message": f"Hotel sold on {get_display_name(request.property_id)} (now 4 houses)", "player_cash": player.cash}
    else:
        owned_prop.houses -= 1
        player.cash += sell_value
        save_game_state()
        return {"message": f"House sold on {get_display_name(request.property_id)} (now {owned_prop.houses} houses)", "player_cash": player.cash}

@app.post("/properties/sell")
async def sell_property(request: SellPropertyRequest):
    if request.player_id not in game_state.players:
        raise HTTPException(status_code=404, detail="Player not found")
    if request.property_id not in game_state.property_owners:
        raise HTTPException(status_code=404, detail="Property not owned")
    if game_state.property_owners[request.property_id] != request.player_id:
        raise HTTPException(status_code=400, detail="Player does not own this property")
    
    owned_prop = game_state.owned_properties[request.property_id]
    if owned_prop.houses > 0 or owned_prop.has_hotel:
        raise HTTPException(status_code=400, detail="Must sell all houses/hotels before selling property")
    
    prop_data = PROPERTIES_DATA[request.property_id]
    player = game_state.players[request.player_id]
    
    sale_value = prop_data["purchase_cost"]
    if owned_prop.is_mortgaged:
        sale_value = prop_data["purchase_cost"] - prop_data["mortgage_value"]
    
    player.cash += sale_value
    del game_state.property_owners[request.property_id]
    del game_state.owned_properties[request.property_id]
    save_game_state()
    
    return {
        "message": f"Property {get_display_name(request.property_id)} sold back to bank for £{sale_value}",
        "sale_value": sale_value,
        "player_cash": player.cash
    }

@app.post("/properties/transfer")
async def transfer_property(request: TransferPropertyRequest):
    if request.from_player_id not in game_state.players:
        raise HTTPException(status_code=404, detail="From player not found")
    if request.to_player_id not in game_state.players:
        raise HTTPException(status_code=404, detail="To player not found")
    if request.property_id not in game_state.property_owners:
        raise HTTPException(status_code=404, detail="Property not owned")
    if game_state.property_owners[request.property_id] != request.from_player_id:
        raise HTTPException(status_code=400, detail="From player does not own this property")
    
    owned_prop = game_state.owned_properties[request.property_id]
    if owned_prop.houses > 0 or owned_prop.has_hotel:
        raise HTTPException(status_code=400, detail="Must sell all houses/hotels before transferring property")
    
    prop_data = PROPERTIES_DATA[request.property_id]
    from_player = game_state.players[request.from_player_id]
    to_player = game_state.players[request.to_player_id]
    
    if request.sale_price is not None and request.sale_price > 0:
        if to_player.cash < request.sale_price:
            raise HTTPException(status_code=400, detail="Buyer has insufficient funds")
        to_player.cash -= request.sale_price
        from_player.cash += request.sale_price
    
    game_state.property_owners[request.property_id] = request.to_player_id
    save_game_state()
    
    message = f"Property {get_display_name(request.property_id)} transferred from {from_player.name} to {to_player.name}"
    if request.sale_price is not None and request.sale_price > 0:
        message += f" for £{request.sale_price}"
    
    return {
        "message": message,
        "from_player_cash": from_player.cash,
        "to_player_cash": to_player.cash
    }

def calculate_rent(property_id: str, dice_roll: Optional[int] = None) -> int:
    prop_data = PROPERTIES_DATA[property_id]
    owner_id = game_state.property_owners.get(property_id)
    
    if owner_id is None:
        return 0
    
    owned_prop = game_state.owned_properties.get(property_id)
    if owned_prop and owned_prop.is_mortgaged:
        return 0
    
    if prop_data["type"] == PropertyType.STATION:
        stations_owned = sum(
            1 for pid in ["kings_cross_station", "marylebone_station", "fenchurch_street_station", "liverpool_street_station"]
            if game_state.property_owners.get(pid) == owner_id
        )
        return STATION_RENT.get(stations_owned, 0)
    
    elif prop_data["type"] == PropertyType.UTILITY:
        if dice_roll is None:
            raise ValueError("Dice roll required for utility rent")
        utilities_owned = sum(
            1 for pid in ["electric_company", "water_works"]
            if game_state.property_owners.get(pid) == owner_id
        )
        multiplier = 10 if utilities_owned == 2 else 4
        return dice_roll * multiplier
    
    else:
        if owned_prop.has_hotel:
            return prop_data["rent"]["hotel"]
        elif owned_prop.houses > 0:
            return prop_data["rent"][str(owned_prop.houses)]
        else:
            base_rent = prop_data["rent"]["0"]
            color = prop_data["color"]
            color_group = COLOR_GROUPS.get(color, [])
            owns_all = all(
                game_state.property_owners.get(pid) == owner_id
                for pid in color_group
            )
            return base_rent * 2 if owns_all else base_rent

@app.post("/rent/calculate")
async def calculate_rent_endpoint(request: PayRentRequest):
    if request.property_id not in PROPERTIES_DATA:
        raise HTTPException(status_code=404, detail="Property not found")
    if request.property_id not in game_state.property_owners:
        return {"rent": 0, "message": "Property not owned"}
    
    prop_data = PROPERTIES_DATA[request.property_id]
    
    try:
        rent = calculate_rent(request.property_id, request.dice_roll)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    
    return {
        "rent": rent,
        "property_name": get_display_name(request.property_id),
        "owner_id": game_state.property_owners[request.property_id]
    }

@app.post("/rent/pay")
async def pay_rent(request: PayRentRequest):
    if request.from_player_id not in game_state.players:
        raise HTTPException(status_code=404, detail="Player not found")
    if request.property_id not in PROPERTIES_DATA:
        raise HTTPException(status_code=404, detail="Property not found")
    if request.property_id not in game_state.property_owners:
        return {"message": "Property not owned, no rent due"}
    
    owner_id = game_state.property_owners[request.property_id]
    if owner_id == request.from_player_id:
        return {"message": "Player owns this property, no rent due"}
    
    try:
        rent = calculate_rent(request.property_id, request.dice_roll)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    
    if rent == 0:
        return {"message": "No rent due (property mortgaged)"}
    
    payer = game_state.players[request.from_player_id]
    if payer.cash < rent:
        raise HTTPException(status_code=400, detail=f"Insufficient funds. Rent is £{rent}")
    
    payer.cash -= rent
    game_state.players[owner_id].cash += rent
    
    payer_name = get_player_name(request.from_player_id)
    owner_name = get_player_name(owner_id)
    prop_name = get_display_name(request.property_id)
    add_transaction("rent", payer_name, owner_name, rent, f"{payer_name} paid £{rent} rent to {owner_name} for {prop_name}")
    
    save_game_state()
    
    return {
        "message": f"Rent of £{rent} paid for {prop_name}",
        "rent": rent,
        "payer_cash": payer.cash,
        "owner_cash": game_state.players[owner_id].cash
    }

@app.post("/free-parking/collect")
async def collect_free_parking(request: CollectFreeParkingRequest):
    if request.player_id not in game_state.players:
        raise HTTPException(status_code=404, detail="Player not found")
    
    amount = game_state.free_parking_pot
    if amount > 0:
        game_state.players[request.player_id].cash += amount
        game_state.free_parking_pot = 0
        
        player_name = get_player_name(request.player_id)
        add_transaction("free_parking", "Free Parking", player_name, amount, f"{player_name} collected £{amount} from Free Parking")
        
        save_game_state()
    
    return {
        "message": f"Collected £{amount} from Free Parking",
        "amount": amount,
        "player_cash": game_state.players[request.player_id].cash
    }

@app.post("/receive-from-all")
async def receive_from_all(request: ReceiveFromAllRequest):
    if request.player_id not in game_state.players:
        raise HTTPException(status_code=404, detail="Player not found")
    
    receiver = game_state.players[request.player_id]
    total_received = 0
    
    for player_id, player in game_state.players.items():
        if player_id != request.player_id:
            if player.cash < request.amount:
                raise HTTPException(status_code=400, detail=f"{player.name} has insufficient funds")
            player.cash -= request.amount
            receiver.cash += request.amount
            total_received += request.amount
            add_transaction("transfer", player.name, receiver.name, request.amount, f"{player.name} paid £{request.amount} to {receiver.name}")
    
    save_game_state()
    return {
        "message": f"{receiver.name} received £{total_received} from all players",
        "total_received": total_received,
        "player_cash": receiver.cash
    }

@app.post("/transfer-all-cash")
async def transfer_all_cash(request: TransferAllCashRequest):
    if request.from_player_id not in game_state.players:
        raise HTTPException(status_code=404, detail="From player not found")
    if request.to_player_id not in game_state.players:
        raise HTTPException(status_code=404, detail="To player not found")
    
    from_player = game_state.players[request.from_player_id]
    to_player = game_state.players[request.to_player_id]
    
    amount = from_player.cash
    from_player.cash = 0
    to_player.cash += amount
    
    add_transaction("transfer", from_player.name, to_player.name, amount, f"{from_player.name} transferred all cash (£{amount}) to {to_player.name}")
    save_game_state()
    
    return {
        "message": f"Transferred £{amount} from {from_player.name} to {to_player.name}",
        "amount": amount,
        "from_player_cash": from_player.cash,
        "to_player_cash": to_player.cash
    }

@app.post("/transfer-all-properties")
async def transfer_all_properties(request: TransferAllPropertiesRequest):
    if request.from_player_id not in game_state.players:
        raise HTTPException(status_code=404, detail="From player not found")
    if request.to_player_id not in game_state.players:
        raise HTTPException(status_code=404, detail="To player not found")
    
    from_player = game_state.players[request.from_player_id]
    to_player = game_state.players[request.to_player_id]
    
    properties_to_transfer = [pid for pid, owner_id in game_state.property_owners.items() if owner_id == request.from_player_id]
    
    for prop_id in properties_to_transfer:
        owned_prop = game_state.owned_properties.get(prop_id)
        if owned_prop and (owned_prop.houses > 0 or owned_prop.has_hotel):
            raise HTTPException(status_code=400, detail=f"Must sell all buildings on {get_display_name(prop_id)} before transferring")
    
    for prop_id in properties_to_transfer:
        game_state.property_owners[prop_id] = request.to_player_id
    
    add_transaction("transfer", from_player.name, to_player.name, 0, f"{from_player.name} transferred {len(properties_to_transfer)} properties to {to_player.name}")
    save_game_state()
    
    return {
        "message": f"Transferred {len(properties_to_transfer)} properties from {from_player.name} to {to_player.name}",
        "properties_transferred": len(properties_to_transfer)
    }

@app.post("/sell-all-buildings")
async def sell_all_buildings(request: SellAllBuildingsRequest):
    if request.player_id not in game_state.players:
        raise HTTPException(status_code=404, detail="Player not found")
    
    player = game_state.players[request.player_id]
    total_value = 0
    buildings_sold = 0
    
    player_properties = [pid for pid, owner_id in game_state.property_owners.items() if owner_id == request.player_id]
    
    for prop_id in player_properties:
        owned_prop = game_state.owned_properties.get(prop_id)
        if owned_prop and (owned_prop.houses > 0 or owned_prop.has_hotel):
            prop_data = PROPERTIES_DATA[prop_id]
            sell_value = prop_data.get("house_cost", 0) // 2
            
            if owned_prop.has_hotel:
                total_value += sell_value * 5  # Hotel = 5 houses worth
                buildings_sold += 5
                owned_prop.has_hotel = False
                owned_prop.houses = 0
            else:
                total_value += sell_value * owned_prop.houses
                buildings_sold += owned_prop.houses
                owned_prop.houses = 0
    
    player.cash += total_value
    add_transaction("sale", player.name, "Bank", total_value, f"{player.name} sold {buildings_sold} buildings for £{total_value}")
    save_game_state()
    
    return {
        "message": f"Sold {buildings_sold} buildings for £{total_value}",
        "buildings_sold": buildings_sold,
        "total_value": total_value,
        "player_cash": player.cash
    }

@app.post("/sell-all-properties")
async def sell_all_properties(request: SellAllPropertiesRequest):
    if request.player_id not in game_state.players:
        raise HTTPException(status_code=404, detail="Player not found")
    
    player = game_state.players[request.player_id]
    total_value = 0
    properties_sold = 0
    
    player_properties = [pid for pid, owner_id in game_state.property_owners.items() if owner_id == request.player_id]
    
    for prop_id in player_properties:
        owned_prop = game_state.owned_properties.get(prop_id)
        if owned_prop and (owned_prop.houses > 0 or owned_prop.has_hotel):
            raise HTTPException(status_code=400, detail=f"Must sell all buildings on {get_display_name(prop_id)} first")
        
        prop_data = PROPERTIES_DATA[prop_id]
        sale_value = prop_data["purchase_cost"]
        if owned_prop and owned_prop.is_mortgaged:
            sale_value = prop_data["purchase_cost"] - prop_data["mortgage_value"]
        
        total_value += sale_value
        properties_sold += 1
        
        del game_state.property_owners[prop_id]
        del game_state.owned_properties[prop_id]
    
    player.cash += total_value
    add_transaction("sale", player.name, "Bank", total_value, f"{player.name} sold {properties_sold} properties for £{total_value}")
    save_game_state()
    
    return {
        "message": f"Sold {properties_sold} properties for £{total_value}",
        "properties_sold": properties_sold,
        "total_value": total_value,
        "player_cash": player.cash
    }

@app.post("/cash-out")
async def cash_out(request: CashOutRequest):
    if request.player_id not in game_state.players:
        raise HTTPException(status_code=404, detail="Player not found")
    
    player = game_state.players[request.player_id]
    total_value = 0
    buildings_sold = 0
    properties_sold = 0
    
    player_properties = [pid for pid, owner_id in game_state.property_owners.items() if owner_id == request.player_id]
    
    # First sell all buildings
    for prop_id in player_properties:
        owned_prop = game_state.owned_properties.get(prop_id)
        if owned_prop and (owned_prop.houses > 0 or owned_prop.has_hotel):
            prop_data = PROPERTIES_DATA[prop_id]
            sell_value = prop_data.get("house_cost", 0) // 2
            
            if owned_prop.has_hotel:
                total_value += sell_value * 5
                buildings_sold += 5
                owned_prop.has_hotel = False
                owned_prop.houses = 0
            else:
                total_value += sell_value * owned_prop.houses
                buildings_sold += owned_prop.houses
                owned_prop.houses = 0
    
    # Then sell all properties
    for prop_id in player_properties:
        owned_prop = game_state.owned_properties.get(prop_id)
        prop_data = PROPERTIES_DATA[prop_id]
        sale_value = prop_data["purchase_cost"]
        if owned_prop and owned_prop.is_mortgaged:
            sale_value = prop_data["purchase_cost"] - prop_data["mortgage_value"]
        
        total_value += sale_value
        properties_sold += 1
        
        del game_state.property_owners[prop_id]
        del game_state.owned_properties[prop_id]
    
    player.cash += total_value
    add_transaction("sale", player.name, "Bank", total_value, f"{player.name} cashed out: sold {buildings_sold} buildings and {properties_sold} properties for £{total_value}")
    save_game_state()
    
    return {
        "message": f"Cashed out: sold {buildings_sold} buildings and {properties_sold} properties for £{total_value}",
        "buildings_sold": buildings_sold,
        "properties_sold": properties_sold,
        "total_value": total_value,
        "player_cash": player.cash
    }

def _is_goojf_held(deck_type: str) -> bool:
    return any(deck_type in p.held_goojf_decks for p in game_state.players.values())


def _return_goojf_card(player: Player):
    if not player.held_goojf_decks:
        player.get_out_of_jail_cards = 0
        return
    deck_type = player.held_goojf_decks.pop(0)
    player.get_out_of_jail_cards = len(player.held_goojf_decks)
    if deck_type == "chance":
        if CHANCE_GOOJF_IDX not in game_state.chance_deck:
            game_state.chance_deck.append(CHANCE_GOOJF_IDX)
    else:
        if CC_GOOJF_IDX not in game_state.community_chest_deck:
            game_state.community_chest_deck.append(CC_GOOJF_IDX)


def _draw_card(deck_type: str) -> dict:
    if deck_type == "chance":
        if not game_state.chance_deck:
            exclude = {CHANCE_GOOJF_IDX} if _is_goojf_held("chance") else None
            game_state.chance_deck = _new_shuffled_deck(len(CHANCE_CARDS), exclude=exclude)
        idx = game_state.chance_deck.pop(0)
        card = CHANCE_CARDS[idx]
        if card["action"] != "get_out_of_jail":
            game_state.chance_deck.append(idx)
        return card
    else:
        if not game_state.community_chest_deck:
            exclude = {CC_GOOJF_IDX} if _is_goojf_held("community_chest") else None
            game_state.community_chest_deck = _new_shuffled_deck(len(COMMUNITY_CHEST_CARDS), exclude=exclude)
        idx = game_state.community_chest_deck.pop(0)
        card = COMMUNITY_CHEST_CARDS[idx]
        if card["action"] != "get_out_of_jail":
            game_state.community_chest_deck.append(idx)
        return card


def _send_to_jail(player: Player, events: list[str], reason: str):
    player.position = 10
    player.in_jail = True
    player.jail_turns = 0
    player.consecutive_doubles = 0
    events.append(f"{player.name} sent to Jail ({reason})")


def _attempt_payment(
    player: Player,
    amount: int,
    description: str,
    events: list[str],
    to_player_id: Optional[int] = None,
    to_free_parking: bool = False,
    each_other_player: bool = False,
    per_player_amount: Optional[int] = None,
    recipient_ids: Optional[list[int]] = None,
    advance_turn_after: bool = True,
    is_automated: bool = True,
) -> bool:
    other_players: list[Player] = []
    if each_other_player and per_player_amount is not None:
        if recipient_ids is not None:
            other_players = [
                game_state.players[rid]
                for rid in recipient_ids
                if rid in game_state.players and rid != player.id
            ]
        else:
            other_players = [p for p in game_state.players.values() if p.id != player.id]
        amount = per_player_amount * len(other_players)

    if amount <= 0:
        return True

    if player.cash < amount:
        game_state.pending_payment = {
            "player_id": player.id,
            "player_name": player.name,
            "to_player_id": to_player_id,
            "to_player_name": get_player_name(to_player_id) if to_player_id is not None else ("Free Parking" if to_free_parking else "Bank"),
            "to_free_parking": to_free_parking,
            "each_other_player": each_other_player,
            "per_player_amount": per_player_amount,
            "recipient_ids": [p.id for p in other_players] if each_other_player else None,
            "amount": amount,
            "description": description,
            "advance_turn_after": advance_turn_after,
            "is_automated": is_automated,
        }
        game_state.automation_enabled = False
        game_state.automation_pause_reason = (
            f"Insufficient funds: {player.name} owes £{amount} ({description}) but has £{player.cash}"
        )
        events.append(
            f"PAUSED: {player.name} cannot cover £{amount} ({description}) with £{player.cash}"
        )
        return False

    if each_other_player and per_player_amount is not None:
        player.cash -= amount
        for other in other_players:
            other.cash += per_player_amount
            add_transaction(
                "card",
                player.name,
                other.name,
                per_player_amount,
                description,
            )
        events.append(f"{player.name} paid £{per_player_amount} to each player (£{amount} total)")
    elif to_player_id is not None and to_player_id in game_state.players:
        owner = game_state.players[to_player_id]
        player.cash -= amount
        owner.cash += amount
        add_transaction("rent", player.name, owner.name, amount, description)
        events.append(f"{player.name} paid £{amount} to {owner.name} ({description})")
    elif to_free_parking:
        player.cash -= amount
        game_state.free_parking_pot += amount
        add_transaction("fine", player.name, "Free Parking", amount, description)
        events.append(f"{player.name} paid £{amount} to Free Parking ({description})")
    else:
        player.cash -= amount
        add_transaction("transfer", player.name, "Bank", amount, description)
        events.append(f"{player.name} paid £{amount} to Bank ({description})")
    return True


def _resolve_space(
    player: Player,
    dice_total: int,
    is_automated: bool,
    events: list[str],
    turn_event: dict,
    advance_turn_after: bool,
    depth: int = 0,
):
    if depth > 3:
        return

    space = BOARD_SPACES[player.position]
    space_name = get_space_name(player.position, get_display_name)
    space_type = space["type"]

    if space_type == "go":
        events.append(f"Landed on Go")
    elif space_type == "jail":
        events.append(f"Just Visiting Jail")
    elif space_type == "go_to_jail":
        _send_to_jail(player, events, "landed on Go to Jail")
    elif space_type == "free_parking":
        if game_state.free_parking_pot > 0:
            pot = game_state.free_parking_pot
            player.cash += pot
            game_state.free_parking_pot = 0
            add_transaction("free_parking", "Free Parking", player.name, pot, "Collected Free Parking pot")
            events.append(f"{player.name} collected £{pot} from Free Parking!")
        else:
            events.append("Landed on Free Parking (pot is £0)")
    elif space_type == "tax":
        amount = space["amount"]
        _attempt_payment(
            player,
            amount,
            space_name,
            events,
            to_free_parking=True,
            advance_turn_after=advance_turn_after,
            is_automated=is_automated,
        )
    elif space_type in ("chance", "community_chest"):
        card = _draw_card(space_type)
        card_text = format_card_text(card, get_display_name)
        deck_label = "Chance" if space_type == "chance" else "Community Chest"
        turn_event["card_drawn"] = {
            "deck": deck_label,
            "id": card["id"],
            "text": card_text,
        }
        events.append(f"Drew {deck_label}: {card_text}")
        action = card["action"]

        if action == "collect":
            amt = card["amount"]
            player.cash += amt
            add_transaction("card", "Bank", player.name, amt, f"{deck_label}: {card_text}")
            events.append(f"{player.name} received £{amt} from Bank")
        elif action == "pay_fine":
            _attempt_payment(
                player,
                card["amount"],
                f"{deck_label}: {card_text}",
                events,
                to_free_parking=True,
                advance_turn_after=advance_turn_after,
                is_automated=is_automated,
            )
        elif action == "repairs":
            houses = 0
            hotels = 0
            for prop_id, owner_id in game_state.property_owners.items():
                if owner_id == player.id:
                    owned = game_state.owned_properties.get(prop_id)
                    if owned:
                        if owned.has_hotel:
                            hotels += 1
                        else:
                            houses += owned.houses
            total_repair = houses * card["per_house"] + hotels * card["per_hotel"]
            if total_repair > 0:
                _attempt_payment(
                    player,
                    total_repair,
                    f"{deck_label}: Repairs ({houses}h, {hotels}H)",
                    events,
                    to_free_parking=True,
                    advance_turn_after=advance_turn_after,
                    is_automated=is_automated,
                )
            else:
                events.append("No buildings owned — £0 repairs")
        elif action == "collect_from_all":
            amt = card["amount"]
            total_received = 0
            unpaid_obligations: list[dict] = []
            for other in game_state.players.values():
                if other.id != player.id:
                    if other.cash >= amt:
                        other.cash -= amt
                        player.cash += amt
                        total_received += amt
                        add_transaction("card", other.name, player.name, amt, f"{deck_label}: {card_text}")
                    else:
                        unpaid_obligations.append({
                            "player_id": other.id,
                            "player_name": other.name,
                            "to_player_id": player.id,
                            "to_player_name": player.name,
                            "to_free_parking": False,
                            "each_other_player": False,
                            "per_player_amount": None,
                            "recipient_ids": None,
                            "amount": amt,
                            "description": f"{deck_label}: {card_text}",
                            "advance_turn_after": advance_turn_after,
                            "is_automated": is_automated,
                            "resume_player_id": player.id,
                        })
            if total_received > 0:
                events.append(f"{player.name} collected £{total_received} from other players")
            if unpaid_obligations:
                first_pending = unpaid_obligations.pop(0)
                if unpaid_obligations:
                    first_pending["queued_payments"] = unpaid_obligations
                game_state.pending_payment = first_pending
                game_state.automation_enabled = False
                debtor = game_state.players[first_pending["player_id"]]
                game_state.automation_pause_reason = (
                    f"Insufficient funds: {debtor.name} owes £{amt} to {player.name} ({deck_label}: {card_text}) but has £{debtor.cash}"
                )
                events.append(
                    f"PAUSED: {debtor.name} cannot cover £{amt} to {player.name} ({deck_label}: {card_text})"
                )
        elif action == "pay_each_player":
            amt = card["amount"]
            others = [p for p in game_state.players.values() if p.id != player.id]
            total = amt * len(others)
            if total > 0:
                _attempt_payment(
                    player,
                    total,
                    f"{deck_label}: {card_text}",
                    events,
                    each_other_player=True,
                    per_player_amount=amt,
                    recipient_ids=[p.id for p in others],
                    advance_turn_after=advance_turn_after,
                    is_automated=is_automated,
                )
        elif action == "get_out_of_jail":
            player.held_goojf_decks.append(space_type)
            player.get_out_of_jail_cards = len(player.held_goojf_decks)
            events.append(f"{player.name} kept Get Out of Jail Free card (total: {player.get_out_of_jail_cards})")
        elif action == "go_to_jail":
            _send_to_jail(player, events, deck_label)
        elif action == "move_to":
            target = card["target_pos"]
            if card.get("collect_go", False) and (target < player.position or target == 0):
                player.cash += 200
                add_transaction("go", "Bank", player.name, 200, "Passed Go (£200)")
                events.append(f"{player.name} passed Go and collected £200")
            player.position = target
            turn_event["landed_space_index"] = player.position
            turn_event["landed_space_name"] = get_space_name(player.position, get_display_name)
            _resolve_space(player, dice_total, is_automated, events, turn_event, advance_turn_after, depth + 1)
        elif action == "move_back":
            player.position = (player.position - card["spaces"]) % 40
            turn_event["landed_space_index"] = player.position
            turn_event["landed_space_name"] = get_space_name(player.position, get_display_name)
            events.append(f"Moved back to {turn_event['landed_space_name']}")
            _resolve_space(player, dice_total, is_automated, events, turn_event, advance_turn_after, depth + 1)
    elif space_type == "property":
        prop_id = space["property_id"]
        prop_data = PROPERTIES_DATA[prop_id]
        owner_id = game_state.property_owners.get(prop_id)

        if owner_id is None:
            cost = prop_data["purchase_cost"]
            if is_automated:
                cfg = player.automation
                if cfg.auto_buy and (player.cash - cost) >= cfg.min_cash_reserve:
                    player.cash -= cost
                    game_state.property_owners[prop_id] = player.id
                    game_state.owned_properties[prop_id] = OwnedProperty(property_id=prop_id)
                    add_transaction("buy", player.name, "Bank", cost, f"Bought {space_name}")
                    events.append(f"{player.name} bought {space_name} for £{cost}")
                else:
                    reason = "auto-buy disabled" if not cfg.auto_buy else f"reserve £{cfg.min_cash_reserve} / cash £{player.cash}"
                    events.append(f"{player.name} skipped buying {space_name} (£{cost}, {reason})")
            else:
                turn_event["can_buy_property"] = {
                    "property_id": prop_id,
                    "name": space_name,
                    "cost": cost,
                    "can_afford": player.cash >= cost,
                }
                events.append(f"{space_name} is unowned (£{cost})")
        elif owner_id == player.id:
            events.append(f"{player.name} already owns {space_name}")
        else:
            owned_prop = game_state.owned_properties.get(prop_id)
            if owned_prop and owned_prop.is_mortgaged:
                events.append(f"{space_name} is mortgaged — no rent due")
            else:
                rent = calculate_rent(prop_id, dice_total)
                if rent > 0:
                    _attempt_payment(
                        player,
                        rent,
                        f"Rent for {space_name}",
                        events,
                        to_player_id=owner_id,
                        advance_turn_after=advance_turn_after,
                        is_automated=is_automated,
                    )


def _perform_auto_build(player: Player, events: list[str]):
    cfg = player.automation
    if not cfg.auto_build:
        return

    builds_done = 0
    max_builds_per_turn = 4

    while builds_done < max_builds_per_turn:
        built_this_pass = False
        for color, prop_ids in COLOR_GROUPS.items():
            # Must own every property in the group and none may be mortgaged
            if not all(game_state.property_owners.get(pid) == player.id for pid in prop_ids):
                continue
            owned_list = [game_state.owned_properties.get(pid) for pid in prop_ids]
            if any(o is None or o.is_mortgaged for o in owned_list):
                continue

            # Pick the property with the fewest buildings (even building rule)
            def level(pid: str) -> int:
                o = game_state.owned_properties[pid]
                return 5 if o.has_hotel else o.houses

            candidates = [pid for pid in prop_ids if level(pid) < 5]
            if not candidates:
                continue
            target_pid = min(candidates, key=level)
            house_cost = PROPERTIES_DATA[target_pid]["house_cost"]
            if (player.cash - house_cost) < cfg.min_cash_reserve:
                continue

            owned = game_state.owned_properties[target_pid]
            prop_name = get_display_name(target_pid)
            player.cash -= house_cost
            if owned.houses == 4:
                owned.houses = 0
                owned.has_hotel = True
                add_transaction("build", player.name, "Bank", house_cost, f"Auto-built hotel on {prop_name}")
                events.append(f"{player.name} auto-built hotel on {prop_name} (£{house_cost})")
            else:
                owned.houses += 1
                add_transaction("build", player.name, "Bank", house_cost, f"Auto-built house #{owned.houses} on {prop_name}")
                events.append(f"{player.name} auto-built house #{owned.houses} on {prop_name} (£{house_cost})")

            builds_done += 1
            built_this_pass = True
            if builds_done >= max_builds_per_turn:
                break

        if not built_this_pass:
            break


def _advance_turn_index():
    if len(game_state.turn_order) > 0:
        prev_id = game_state.turn_order[game_state.current_turn_index]
        if prev_id in game_state.players:
            game_state.players[prev_id].consecutive_doubles = 0
        game_state.current_turn_index = (game_state.current_turn_index + 1) % len(game_state.turn_order)
    game_state.manual_turn_rolled = False


def execute_turn(
    manual: bool = False,
    die1_override: Optional[int] = None,
    die2_override: Optional[int] = None,
) -> dict:
    if len(game_state.turn_order) == 0:
        raise HTTPException(status_code=400, detail="No players in game")
    if game_state.pending_payment is not None:
        raise HTTPException(status_code=400, detail="Resolve pending payment before continuing")
    if game_state.manual_turn_rolled:
        raise HTTPException(
            status_code=400,
            detail="Current player has already rolled this turn. Click Next Turn to continue.",
        )

    player_id = game_state.turn_order[game_state.current_turn_index]
    player = game_state.players[player_id]
    is_automated = not manual

    die1 = die1_override if die1_override is not None else random.randint(1, 6)
    die2 = die2_override if die2_override is not None else random.randint(1, 6)
    if not (1 <= die1 <= 6 and 1 <= die2 <= 6):
        raise HTTPException(status_code=400, detail="Dice values must be between 1 and 6")

    dice_total = die1 + die2
    is_double = die1 == die2
    events: list[str] = []
    escaped_jail_on_double = False

    turn_event: dict = {
        "timestamp": datetime.now().isoformat(),
        "player_id": player.id,
        "player_name": player.name,
        "manual": manual,
        "die1": die1,
        "die2": die2,
        "total": dice_total,
        "is_double": is_double,
        "start_position": player.position,
        "landed_space_index": player.position,
        "landed_space_name": get_space_name(player.position, get_display_name),
        "card_drawn": None,
        "can_buy_property": None,
        "extra_turn": False,
        "events": events,
    }

    # Handle Jail
    if player.in_jail:
        if player.get_out_of_jail_cards > 0 and (manual or player.automation.auto_pay_jail_fine):
            _return_goojf_card(player)
            player.in_jail = False
            player.jail_turns = 0
            events.append(f"{player.name} used Get Out of Jail Free card")
        elif is_automated and player.automation.auto_pay_jail_fine and player.cash >= 50:
            _attempt_payment(player, 50, "Jail fine", events, to_free_parking=True, advance_turn_after=False, is_automated=is_automated)
            player.in_jail = False
            player.jail_turns = 0
        else:
            if is_double:
                player.in_jail = False
                player.jail_turns = 0
                escaped_jail_on_double = True
                events.append(f"{player.name} rolled doubles ({die1}+{die2}) and left Jail!")
            else:
                player.jail_turns += 1
                if player.jail_turns >= 3:
                    paid = _attempt_payment(
                        player,
                        50,
                        "Mandatory 3rd-turn Jail fine",
                        events,
                        to_free_parking=True,
                        advance_turn_after=True,
                        is_automated=is_automated,
                    )
                    if not paid:
                        if game_state.pending_payment is not None:
                            game_state.pending_payment["jail_release_roll"] = {
                                "die1": die1,
                                "die2": die2,
                                "manual": manual,
                            }
                        game_state.last_turn_event = turn_event
                        _sync_automation_schedule(reset=True)
                        save_game_state()
                        return turn_event
                    player.in_jail = False
                    player.jail_turns = 0
                    events.append(f"{player.name} paid £50 on 3rd Jail turn and moves {dice_total}")
                else:
                    events.append(f"{player.name} rolled {die1}+{die2} and stays in Jail (turn {player.jail_turns}/3)")
                    if is_automated:
                        _advance_turn_index()
                    else:
                        game_state.manual_turn_rolled = True
                    game_state.last_turn_event = turn_event
                    _sync_automation_schedule(reset=True)
                    save_game_state()
                    return turn_event

    # Track consecutive doubles (not counting escaping jail on doubles)
    if is_double and not escaped_jail_on_double:
        player.consecutive_doubles += 1
        if player.consecutive_doubles >= 3:
            _send_to_jail(player, events, "rolled 3 consecutive doubles")
            turn_event["landed_space_index"] = player.position
            turn_event["landed_space_name"] = get_space_name(player.position, get_display_name)
            if is_automated:
                _advance_turn_index()
            else:
                game_state.manual_turn_rolled = True
            game_state.last_turn_event = turn_event
            _sync_automation_schedule(reset=True)
            save_game_state()
            return turn_event
    else:
        player.consecutive_doubles = 0

    # Move player
    old_pos = player.position
    new_pos = (old_pos + dice_total) % 40
    if new_pos < old_pos:
        player.cash += 200
        add_transaction("go", "Bank", player.name, 200, "Passed Go (£200)")
        events.append(f"{player.name} passed Go and collected £200")

    player.position = new_pos
    turn_event["landed_space_index"] = new_pos
    turn_event["landed_space_name"] = get_space_name(new_pos, get_display_name)
    events.append(f"{player.name} rolled {die1}+{die2}={dice_total} -> {turn_event['landed_space_name']}")

    gets_extra_turn = is_double and not escaped_jail_on_double
    _resolve_space(
        player,
        dice_total,
        is_automated,
        events,
        turn_event,
        advance_turn_after=not gets_extra_turn,
    )

    # Re-check extra turn in case player was sent to Jail by space/card
    if player.in_jail:
        gets_extra_turn = False

    # Optional auto-build for automated player when no payment is pending
    if is_automated and game_state.pending_payment is None:
        _perform_auto_build(player, events)

    if game_state.pending_payment is None:
        if gets_extra_turn:
            turn_event["extra_turn"] = True
            events.append(f"Doubles! {player.name} rolls again")
            game_state.manual_turn_rolled = False
        else:
            if is_automated:
                _advance_turn_index()
            else:
                game_state.manual_turn_rolled = True

    game_state.last_turn_event = turn_event
    _sync_automation_schedule(reset=True)
    save_game_state()
    return turn_event


def _advance_queued_pending_or_finish(
    completed_pending: dict,
    events: list[str],
    advance_turn_on_empty: bool = True,
):
    queued = list(completed_pending.get("queued_payments") or [])
    while queued:
        next_ob = queued.pop(0)
        debtor = game_state.players.get(next_ob["player_id"])
        creditor_id = next_ob.get("to_player_id")
        if debtor is None or (creditor_id is not None and creditor_id not in game_state.players):
            continue
        if queued:
            next_ob["queued_payments"] = queued
        game_state.pending_payment = next_ob
        game_state.automation_enabled = False
        game_state.automation_pause_reason = (
            f"Insufficient funds: {debtor.name} owes £{next_ob['amount']} ({next_ob['description']}) but has £{debtor.cash}"
        )
        return

    if not advance_turn_on_empty:
        return

    is_automated = completed_pending.get("is_automated", True)
    resume_player_id = completed_pending.get("resume_player_id")
    if resume_player_id is not None and is_automated and resume_player_id in game_state.players:
        _perform_auto_build(game_state.players[resume_player_id], events)

    if completed_pending.get("advance_turn_after", True):
        if is_automated:
            _advance_turn_index()
        else:
            game_state.manual_turn_rolled = True
    else:
        game_state.manual_turn_rolled = False


@app.post("/automation/config")
async def update_automation_config(request: AutomationConfigRequest):
    if request.turn_delay_seconds is not None:
        if (
            not math.isfinite(request.turn_delay_seconds)
            or request.turn_delay_seconds < 1
            or request.turn_delay_seconds > 60
        ):
            raise HTTPException(status_code=400, detail="Turn delay must be a finite number between 1 and 60 seconds")
        game_state.turn_delay_seconds = round(float(request.turn_delay_seconds), 1)

    if request.enabled is not None:
        if request.enabled and game_state.pending_payment is not None:
            raise HTTPException(
                status_code=400,
                detail="Settle or dismiss the pending payment before resuming automation",
            )
        game_state.automation_enabled = request.enabled
        if request.enabled:
            game_state.automation_pause_reason = None

    _sync_automation_schedule(reset=True)
    save_game_state()
    return {
        "enabled": game_state.automation_enabled,
        "turn_delay_seconds": game_state.turn_delay_seconds,
        "pause_reason": game_state.automation_pause_reason,
    }


@app.post("/players/{player_id}/automation")
async def update_player_automation(player_id: int, request: PlayerAutomationRequest):
    if player_id not in game_state.players:
        raise HTTPException(status_code=404, detail="Player not found")
    player = game_state.players[player_id]
    cfg = player.automation
    if request.enabled is not None:
        cfg.enabled = request.enabled
    if request.auto_buy is not None:
        cfg.auto_buy = request.auto_buy
    if request.min_cash_reserve is not None:
        if request.min_cash_reserve < 0:
            raise HTTPException(status_code=400, detail="Minimum cash reserve cannot be negative")
        cfg.min_cash_reserve = request.min_cash_reserve
    if request.auto_pay_jail_fine is not None:
        cfg.auto_pay_jail_fine = request.auto_pay_jail_fine
    if request.auto_build is not None:
        cfg.auto_build = request.auto_build
    _sync_automation_schedule(reset=False)
    save_game_state()
    return {"player_id": player.id, "automation": cfg.model_dump()}


@app.post("/automation/step")
async def automation_step(request: Optional[AutomationStepRequest] = None):
    req = request or AutomationStepRequest()
    if len(game_state.turn_order) == 0:
        raise HTTPException(status_code=400, detail="Add players before running automation")
    if game_state.pending_payment is not None:
        raise HTTPException(status_code=400, detail="Resolve pending payment before continuing")
    if game_state.manual_turn_rolled:
        raise HTTPException(
            status_code=400,
            detail="Current player has already rolled this turn. Click Next Turn to continue.",
        )

    curr_id = game_state.turn_order[game_state.current_turn_index]
    curr_player = game_state.players[curr_id]

    if not curr_player.automation.enabled and not req.force:
        return {
            "paused_for_manual": True,
            "player_id": curr_player.id,
            "player_name": curr_player.name,
            "message": f"Waiting for manual player {curr_player.name}",
        }

    turn_event = execute_turn(manual=False, die1_override=req.die1, die2_override=req.die2)
    return {"paused_for_manual": False, "turn_event": turn_event}


@app.post("/automation/roll")
async def manual_roll(request: Optional[ManualRollRequest] = None):
    req = request or ManualRollRequest()
    turn_event = execute_turn(manual=True, die1_override=req.die1, die2_override=req.die2)
    return {"turn_event": turn_event}


@app.post("/automation/settle-pending")
async def settle_pending_payment():
    pending = game_state.pending_payment
    if not pending:
        raise HTTPException(status_code=400, detail="No pending payment to settle")

    player = game_state.players.get(pending["player_id"])
    if not player:
        game_state.pending_payment = None
        game_state.automation_pause_reason = None
        _advance_queued_pending_or_finish(pending, [], advance_turn_on_empty=False)
        _sync_automation_schedule(reset=True)
        save_game_state()
        return {"message": "Player no longer in game; pending payment cleared"}

    recipient_ids = pending.get("recipient_ids")
    amount = pending["amount"]
    if pending.get("each_other_player") and pending.get("per_player_amount") is not None:
        if recipient_ids is not None:
            active_recipients = [rid for rid in recipient_ids if rid in game_state.players and rid != player.id]
        else:
            active_recipients = [pid for pid in game_state.players if pid != player.id]
        recipient_ids = active_recipients
        amount = pending["per_player_amount"] * len(active_recipients)

    if player.cash < amount:
        raise HTTPException(
            status_code=400,
            detail=f"{player.name} still needs £{amount - player.cash} more (has £{player.cash}, owes £{amount})",
        )

    events: list[str] = []
    game_state.pending_payment = None
    game_state.automation_pause_reason = None
    _attempt_payment(
        player,
        amount,
        pending["description"],
        events,
        to_player_id=pending.get("to_player_id"),
        to_free_parking=pending.get("to_free_parking", False),
        each_other_player=pending.get("each_other_player", False),
        per_player_amount=pending.get("per_player_amount"),
        recipient_ids=recipient_ids,
        advance_turn_after=pending.get("advance_turn_after", True),
        is_automated=pending.get("is_automated", True),
    )

    jail_roll = pending.get("jail_release_roll")
    if jail_roll:
        die1 = jail_roll["die1"]
        die2 = jail_roll["die2"]
        dice_total = die1 + die2
        manual = bool(jail_roll.get("manual", False))
        is_automated = not manual

        player.in_jail = False
        player.jail_turns = 0
        player.consecutive_doubles = 0

        old_pos = player.position
        new_pos = (old_pos + dice_total) % 40
        if new_pos < old_pos:
            player.cash += 200
            add_transaction("go", "Bank", player.name, 200, "Passed Go (£200)")
            events.append(f"{player.name} passed Go and collected £200")
        player.position = new_pos

        turn_event: dict = {
            "timestamp": datetime.now().isoformat(),
            "player_id": player.id,
            "player_name": player.name,
            "manual": manual,
            "die1": die1,
            "die2": die2,
            "total": dice_total,
            "is_double": False,
            "start_position": old_pos,
            "landed_space_index": new_pos,
            "landed_space_name": get_space_name(new_pos, get_display_name),
            "card_drawn": None,
            "can_buy_property": None,
            "extra_turn": False,
            "events": events,
        }
        events.append(f"{player.name} left Jail and moved {dice_total} -> {turn_event['landed_space_name']}")
        _resolve_space(
            player,
            dice_total,
            is_automated,
            events,
            turn_event,
            advance_turn_after=True,
        )
        if is_automated and game_state.pending_payment is None:
            _perform_auto_build(player, events)
        if game_state.pending_payment is None:
            if is_automated:
                _advance_turn_index()
            else:
                game_state.manual_turn_rolled = True
        game_state.last_turn_event = turn_event
    else:
        _advance_queued_pending_or_finish(pending, events, advance_turn_on_empty=True)

    _sync_automation_schedule(reset=True)
    save_game_state()
    return {"message": "Pending payment settled", "events": events}


@app.post("/automation/dismiss-pending")
async def dismiss_pending_payment():
    pending = game_state.pending_payment
    if not pending:
        raise HTTPException(status_code=400, detail="No pending payment to dismiss")
    events: list[str] = []
    game_state.pending_payment = None
    game_state.automation_pause_reason = None
    _advance_queued_pending_or_finish(pending, events, advance_turn_on_empty=True)
    _sync_automation_schedule(reset=True)
    save_game_state()
    return {"message": "Pending payment dismissed"}


@app.post("/turn/next")
async def next_turn():
    if len(game_state.turn_order) == 0:
        raise HTTPException(status_code=400, detail="No players in turn order")
    if game_state.pending_payment is not None:
        raise HTTPException(
            status_code=400,
            detail="Resolve or dismiss the pending payment before advancing the turn",
        )
    _advance_turn_index()
    _sync_automation_schedule(reset=True)
    save_game_state()
    current_player_id = game_state.turn_order[game_state.current_turn_index]
    return {
        "current_turn_index": game_state.current_turn_index,
        "current_player_id": current_player_id,
        "current_player_name": get_player_name(current_player_id)
    }

@app.post("/turn/reorder")
async def reorder_players(request: ReorderPlayersRequest):
    if set(request.turn_order) != set(game_state.turn_order):
        raise HTTPException(status_code=400, detail="Invalid turn order - must contain same players")
    current_player_id = game_state.turn_order[game_state.current_turn_index] if game_state.turn_order else None
    game_state.turn_order = request.turn_order
    if current_player_id is not None and current_player_id in game_state.turn_order:
        game_state.current_turn_index = game_state.turn_order.index(current_player_id)
    else:
        game_state.current_turn_index = 0
    save_game_state()
    return {"turn_order": game_state.turn_order, "current_turn_index": game_state.current_turn_index}

DEFAULT_RESET_PLAYERS = ("Andrew", "Mother", "Kirsty", "Father")

@app.post("/game/reset")
async def reset_game():
    game_state.players.clear()
    game_state.owned_properties.clear()
    game_state.property_owners.clear()
    game_state.free_parking_pot = 0
    game_state.next_player_id = 1
    game_state.version = "london"
    game_state.transactions.clear()
    game_state.next_transaction_id = 1
    game_state.turn_order.clear()
    game_state.current_turn_index = 0
    game_state.automation_enabled = False
    game_state.turn_delay_seconds = 6.0
    game_state.automation_pause_reason = None
    game_state.pending_payment = None
    game_state.last_turn_event = None
    game_state.manual_turn_rolled = False
    game_state.chance_deck = _new_shuffled_deck(len(CHANCE_CARDS))
    game_state.community_chest_deck = _new_shuffled_deck(len(COMMUNITY_CHEST_CARDS))
    game_state.next_auto_step_at = None
    for name in DEFAULT_RESET_PLAYERS:
        player = Player(id=game_state.next_player_id, name=name)
        game_state.players[player.id] = player
        game_state.turn_order.append(player.id)
        game_state.next_player_id += 1
    save_game_state()
    return {"message": "Game reset"}

@app.get("/transactions")
async def get_transactions():
    return {"transactions": [t.model_dump() for t in game_state.transactions]}

STATIC_DIR = os.path.join(os.path.dirname(__file__), "..", "static")

@app.get("/")
async def serve_index():
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))

if os.path.exists(STATIC_DIR):
    app.mount("/assets", StaticFiles(directory=os.path.join(STATIC_DIR, "assets")), name="assets")
