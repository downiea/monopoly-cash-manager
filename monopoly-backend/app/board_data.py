from typing import Callable, Optional

BOARD_SPACES = [
    {"index": 0, "type": "go", "name": "Go"},
    {"index": 1, "type": "property", "property_id": "old_kent_road"},
    {"index": 2, "type": "community_chest", "name": "Community Chest"},
    {"index": 3, "type": "property", "property_id": "whitechapel_road"},
    {"index": 4, "type": "tax", "name": "Income Tax", "amount": 200},
    {"index": 5, "type": "property", "property_id": "kings_cross_station"},
    {"index": 6, "type": "property", "property_id": "angel_islington"},
    {"index": 7, "type": "chance", "name": "Chance"},
    {"index": 8, "type": "property", "property_id": "euston_road"},
    {"index": 9, "type": "property", "property_id": "pentonville_road"},
    {"index": 10, "type": "jail", "name": "Jail / Just Visiting"},
    {"index": 11, "type": "property", "property_id": "pall_mall"},
    {"index": 12, "type": "property", "property_id": "electric_company"},
    {"index": 13, "type": "property", "property_id": "whitehall"},
    {"index": 14, "type": "property", "property_id": "northumberland_avenue"},
    {"index": 15, "type": "property", "property_id": "marylebone_station"},
    {"index": 16, "type": "property", "property_id": "bow_street"},
    {"index": 17, "type": "community_chest", "name": "Community Chest"},
    {"index": 18, "type": "property", "property_id": "marlborough_street"},
    {"index": 19, "type": "property", "property_id": "vine_street"},
    {"index": 20, "type": "free_parking", "name": "Free Parking"},
    {"index": 21, "type": "property", "property_id": "strand"},
    {"index": 22, "type": "chance", "name": "Chance"},
    {"index": 23, "type": "property", "property_id": "fleet_street"},
    {"index": 24, "type": "property", "property_id": "trafalgar_square"},
    {"index": 25, "type": "property", "property_id": "fenchurch_street_station"},
    {"index": 26, "type": "property", "property_id": "leicester_square"},
    {"index": 27, "type": "property", "property_id": "coventry_street"},
    {"index": 28, "type": "property", "property_id": "water_works"},
    {"index": 29, "type": "property", "property_id": "piccadilly"},
    {"index": 30, "type": "go_to_jail", "name": "Go to Jail"},
    {"index": 31, "type": "property", "property_id": "regent_street"},
    {"index": 32, "type": "property", "property_id": "oxford_street"},
    {"index": 33, "type": "community_chest", "name": "Community Chest"},
    {"index": 34, "type": "property", "property_id": "bond_street"},
    {"index": 35, "type": "property", "property_id": "liverpool_street_station"},
    {"index": 36, "type": "chance", "name": "Chance"},
    {"index": 37, "type": "property", "property_id": "park_lane"},
    {"index": 38, "type": "tax", "name": "Super Tax", "amount": 100},
    {"index": 39, "type": "property", "property_id": "mayfair"},
]

# Standard 16 UK (London) Chance cards, with dynamic property name formatting for Edinburgh
CHANCE_CARDS = [
    {
        "id": "chance_go",
        "text": "Advance to Go (Collect £200)",
        "action": "move_to",
        "target_pos": 0,
        "collect_go": True,
    },
    {
        "id": "chance_trafalgar",
        "text": "Advance to {prop}. If you pass Go, collect £200",
        "property_id": "trafalgar_square",
        "action": "move_to",
        "target_pos": 24,
        "collect_go": True,
    },
    {
        "id": "chance_mayfair",
        "text": "Advance to {prop}",
        "property_id": "mayfair",
        "action": "move_to",
        "target_pos": 39,
        "collect_go": True,
    },
    {
        "id": "chance_pall_mall",
        "text": "Advance to {prop}. If you pass Go, collect £200",
        "property_id": "pall_mall",
        "action": "move_to",
        "target_pos": 11,
        "collect_go": True,
    },
    {
        "id": "chance_marylebone",
        "text": "Take a trip to {prop}. If you pass Go, collect £200",
        "property_id": "marylebone_station",
        "action": "move_to",
        "target_pos": 15,
        "collect_go": True,
    },
    {
        "id": "chance_dividend",
        "text": "Bank pays you dividend of £50",
        "action": "collect",
        "amount": 50,
    },
    {
        "id": "chance_goojf",
        "text": "Get Out of Jail Free",
        "action": "get_out_of_jail",
    },
    {
        "id": "chance_back_3",
        "text": "Go back 3 spaces",
        "action": "move_back",
        "spaces": 3,
    },
    {
        "id": "chance_jail",
        "text": "Go to Jail. Move directly to Jail. Do not pass Go, do not collect £200",
        "action": "go_to_jail",
    },
    {
        "id": "chance_repairs",
        "text": "Make general repairs on all your property: £25 per house, £100 per hotel",
        "action": "repairs",
        "per_house": 25,
        "per_hotel": 100,
    },
    {
        "id": "chance_speeding",
        "text": "Speeding fine £15",
        "action": "pay_fine",
        "amount": 15,
    },
    {
        "id": "chance_school_fees",
        "text": "Pay school fees of £150",
        "action": "pay_fine",
        "amount": 150,
    },
    {
        "id": "chance_drunk_fine",
        "text": "Drunk in charge fine £20",
        "action": "pay_fine",
        "amount": 20,
    },
    {
        "id": "chance_building_loan",
        "text": "Your building loan matures. Receive £150",
        "action": "collect",
        "amount": 150,
    },
    {
        "id": "chance_crossword",
        "text": "You have won a crossword competition. Collect £100",
        "action": "collect",
        "amount": 100,
    },
    {
        "id": "chance_chairman",
        "text": "You have been elected Chairman of the Board. Pay each player £50",
        "action": "pay_each_player",
        "amount": 50,
    },
]

# Standard 16 UK (London) Community Chest cards, with dynamic property name formatting for Edinburgh
COMMUNITY_CHEST_CARDS = [
    {
        "id": "cc_go",
        "text": "Advance to Go (Collect £200)",
        "action": "move_to",
        "target_pos": 0,
        "collect_go": True,
    },
    {
        "id": "cc_bank_error",
        "text": "Bank error in your favour. Collect £200",
        "action": "collect",
        "amount": 200,
    },
    {
        "id": "cc_doctor",
        "text": "Doctor's fee. Pay £50",
        "action": "pay_fine",
        "amount": 50,
    },
    {
        "id": "cc_stock_sale",
        "text": "From sale of stock you get £50",
        "action": "collect",
        "amount": 50,
    },
    {
        "id": "cc_goojf",
        "text": "Get Out of Jail Free",
        "action": "get_out_of_jail",
    },
    {
        "id": "cc_jail",
        "text": "Go to Jail. Move directly to Jail. Do not pass Go, do not collect £200",
        "action": "go_to_jail",
    },
    {
        "id": "cc_old_kent",
        "text": "Go back to {prop}",
        "property_id": "old_kent_road",
        "action": "move_to",
        "target_pos": 1,
        "collect_go": False,
    },
    {
        "id": "cc_holiday_fund",
        "text": "Holiday fund matures. Receive £100",
        "action": "collect",
        "amount": 100,
    },
    {
        "id": "cc_tax_refund",
        "text": "Income tax refund. Collect £20",
        "action": "collect",
        "amount": 20,
    },
    {
        "id": "cc_birthday",
        "text": "It is your birthday. Collect £10 from each player",
        "action": "collect_from_all",
        "amount": 10,
    },
    {
        "id": "cc_annuity",
        "text": "Annuity matures. Collect £100",
        "action": "collect",
        "amount": 100,
    },
    {
        "id": "cc_hospital",
        "text": "Pay hospital fees of £100",
        "action": "pay_fine",
        "amount": 100,
    },
    {
        "id": "cc_insurance",
        "text": "Pay your insurance premium of £50",
        "action": "pay_fine",
        "amount": 50,
    },
    {
        "id": "cc_preference_shares",
        "text": "Receive interest on 7% preference shares: £25",
        "action": "collect",
        "amount": 25,
    },
    {
        "id": "cc_inherit",
        "text": "You inherit £100",
        "action": "collect",
        "amount": 100,
    },
    {
        "id": "cc_beauty_contest",
        "text": "You have won second prize in a beauty contest. Collect £10",
        "action": "collect",
        "amount": 10,
    },
]


def format_card_text(card: dict, get_display_name: Callable[[str], str]) -> str:
    prop_id: Optional[str] = card.get("property_id")
    if prop_id:
        return card["text"].format(prop=get_display_name(prop_id))
    return card["text"]


def get_space_name(space_index: int, get_display_name: Callable[[str], str]) -> str:
    space = BOARD_SPACES[space_index % 40]
    if space["type"] == "property":
        return get_display_name(space["property_id"])
    return space["name"]
