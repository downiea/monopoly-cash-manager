export interface Property {
  property_id: string
  name: string
  type: 'property' | 'station' | 'utility'
  color: string
  purchase_cost: number
  mortgage_value: number
  house_cost?: number
  rent?: Record<string, number>
  houses?: number
  has_hotel?: boolean
  is_mortgaged?: boolean
}

export interface PlayerAutomationConfig {
  enabled: boolean
  auto_buy: boolean
  min_cash_reserve: number
  auto_pay_jail_fine: boolean
  auto_build: boolean
}

export interface Player {
  id: number
  name: string
  cash: number
  properties: Property[]
  position: number
  space_name: string
  in_jail: boolean
  jail_turns: number
  get_out_of_jail_cards: number
  consecutive_doubles: number
  automation: PlayerAutomationConfig
}

export interface Transaction {
  id: number
  timestamp: string
  type: string
  from_entity: string
  to_entity: string
  amount: number
  description: string
}

export interface BoardSpace {
  index: number
  type: 'go' | 'property' | 'community_chest' | 'tax' | 'chance' | 'jail' | 'free_parking' | 'go_to_jail'
  name: string
  amount?: number
  property_id?: string
  property_type?: 'property' | 'station' | 'utility'
  color?: string
  purchase_cost?: number
  mortgage_value?: number
  house_cost?: number
  rent?: Record<string, number>
  owner_id?: number | null
  owner_name?: string | null
  houses?: number
  has_hotel?: boolean
  is_mortgaged?: boolean
}

export interface PendingPayment {
  player_id: number
  player_name: string
  to_player_id: number | null
  to_player_name: string
  to_free_parking: boolean
  each_other_player: boolean
  per_player_amount: number | null
  amount: number
  description: string
  advance_turn_after: boolean
}

export interface TurnEvent {
  timestamp: string
  player_id: number
  player_name: string
  manual: boolean
  die1: number
  die2: number
  total: number
  is_double: boolean
  start_position: number
  landed_space_index: number
  landed_space_name: string
  card_drawn: {
    deck: string
    id: string
    text: string
  } | null
  can_buy_property: {
    property_id: string
    name: string
    cost: number
    can_afford: boolean
  } | null
  extra_turn: boolean
  events: string[]
}

export interface AutomationState {
  enabled: boolean
  turn_delay_seconds: number
  next_turn_in_seconds: number | null
  pause_reason: string | null
  waiting_for_manual: boolean
  manual_turn_rolled: boolean
  pending_payment: PendingPayment | null
  last_turn_event: TurnEvent | null
}

export interface GameState {
  players: Player[]
  free_parking_pot: number
  available_properties: Property[]
  version: string
  versions: string[]
  turn_order: number[]
  current_turn_index: number
  board: BoardSpace[]
  automation: AutomationState
}

export const PLAYER_TOKEN_COLORS = [
  'bg-red-600 text-white border-red-900',
  'bg-blue-600 text-white border-blue-900',
  'bg-emerald-600 text-white border-emerald-900',
  'bg-amber-500 text-black border-amber-800',
  'bg-purple-600 text-white border-purple-900',
  'bg-pink-600 text-white border-pink-900',
  'bg-cyan-600 text-white border-cyan-900',
  'bg-slate-700 text-white border-slate-950',
]

export function getPlayerTokenColor(playerId: number, turnOrder: number[]): string {
  const idx = turnOrder.indexOf(playerId)
  const colorIdx = idx >= 0 ? idx : playerId
  return PLAYER_TOKEN_COLORS[colorIdx % PLAYER_TOKEN_COLORS.length]
}
