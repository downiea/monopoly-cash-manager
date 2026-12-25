import { useState } from 'react'
import { Card, CardContent } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { BoardSpace, GameState, Player, getPlayerTokenColor } from '@/types/game'
import { DieFace } from '@/components/AutomationBar'
import { ParkingCircle, Home, Hotel, Lock, Dices, Play, Pause, SkipForward } from 'lucide-react'

interface MonopolyBoardProps {
  gameState: GameState
  currentTurnPlayer: Player | undefined
  busy: boolean
  onToggleAutomation: (enabled: boolean) => void
  onStepTurn: () => void
  onManualRoll: () => void
}

const COLOR_BAR: Record<string, string> = {
  brown: 'bg-amber-800',
  light_blue: 'bg-sky-300',
  pink: 'bg-pink-400',
  orange: 'bg-orange-500',
  red: 'bg-red-600',
  yellow: 'bg-yellow-400',
  green: 'bg-green-600',
  dark_blue: 'bg-blue-800',
  station: 'bg-gray-700',
  utility: 'bg-slate-500',
}

// Map board index 0..39 to CSS Grid row & col (1-based on an 11x11 grid)
function getGridCoords(index: number): { row: number; col: number } {
  if (index <= 10) return { row: 11, col: 11 - index } // Bottom: Go (11,11) -> Jail (11,1)
  if (index <= 20) return { row: 11 - (index - 10), col: 1 } // Left: Pall Mall (10,1) -> Free Parking (1,1)
  if (index <= 30) return { row: 1, col: index - 19 } // Top: Strand (1,2) -> Go to Jail (1,11)
  return { row: index - 29, col: 11 } // Right: Regent St (2,11) -> Mayfair (10,11)
}

function getInitials(name: string): string {
  const parts = name.trim().split(/\s+/)
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase()
  return (parts[0][0] + parts[1][0]).toUpperCase()
}

export function MonopolyBoard({
  gameState,
  currentTurnPlayer,
  busy,
  onToggleAutomation,
  onStepTurn,
  onManualRoll,
}: MonopolyBoardProps) {
  const [selectedSpaceIdx, setSelectedSpaceIdx] = useState<number | null>(null)

  const selectedSpace: BoardSpace | null =
    selectedSpaceIdx !== null ? gameState.board[selectedSpaceIdx] ?? null : null

  const playersByPos: Record<number, Player[]> = {}
  for (const p of gameState.players) {
    if (!playersByPos[p.position]) playersByPos[p.position] = []
    playersByPos[p.position].push(p)
  }

  const lastEvent = gameState.automation.last_turn_event

  return (
    <div className="space-y-4">
      <div className="bg-emerald-950/90 p-2 sm:p-3 rounded-xl shadow-xl overflow-x-auto">
        <div
          className="grid gap-[2px] bg-gray-800 border-2 border-gray-900 rounded-lg mx-auto min-w-[780px] max-w-[1060px]"
          style={{
            gridTemplateColumns: '1.35fr repeat(9, 1fr) 1.35fr',
            gridTemplateRows: '1.35fr repeat(9, 1fr) 1.35fr',
          }}
        >
          {gameState.board.map(space => {
            const { row, col } = getGridCoords(space.index)
            const playersHere = playersByPos[space.index] || []
            const isCorner = space.index % 10 === 0
            const isSelected = selectedSpaceIdx === space.index
            const isLastLanded = lastEvent?.landed_space_index === space.index
            const ownerColor =
              space.owner_id != null
                ? getPlayerTokenColor(space.owner_id, gameState.turn_order)
                : null

            let spaceBg = 'bg-[#edf7ee]'
            if (space.type === 'chance') spaceBg = 'bg-orange-50'
            else if (space.type === 'community_chest') spaceBg = 'bg-sky-50'
            else if (space.type === 'tax') spaceBg = 'bg-rose-50'
            else if (isCorner) spaceBg = 'bg-emerald-100'
            if (space.is_mortgaged) spaceBg = 'bg-gray-200'

            return (
              <button
                key={space.index}
                type="button"
                onClick={() => setSelectedSpaceIdx(isSelected ? null : space.index)}
                style={{ gridRow: row, gridColumn: col }}
                className={`relative flex flex-col justify-between text-left ${spaceBg} hover:brightness-95 transition min-h-[66px] sm:min-h-[76px] p-1 overflow-hidden ${
                  isSelected ? 'ring-2 ring-blue-600 z-10' : ''
                } ${isLastLanded ? 'ring-2 ring-amber-400 z-10' : ''}`}
                title={`#${space.index} ${space.name}`}
              >
                {space.type === 'property' && space.color && (
                  <div className={`w-full h-2.5 -mx-1 -mt-1 px-1 mb-0.5 flex items-center justify-center gap-0.5 ${COLOR_BAR[space.color] || 'bg-gray-400'}`}>
                    {space.has_hotel && (
                      <span className="text-[9px] font-bold bg-red-700 text-white px-1 rounded leading-tight">H</span>
                    )}
                    {!space.has_hotel && (space.houses ?? 0) > 0 && (
                      <span className="flex items-center gap-0.5">
                        {Array.from({ length: space.houses ?? 0 }).map((_, i) => (
                          <span key={i} className="w-1.5 h-1.5 rounded-full bg-lime-300 border border-green-900" />
                        ))}
                      </span>
                    )}
                  </div>
                )}

                <div className="flex-1 flex flex-col justify-between w-full">
                  <div className="text-[9px] sm:text-[10px] font-semibold leading-tight text-gray-900 line-clamp-2 break-words">
                    {space.name}
                  </div>

                  <div className="flex items-center justify-between gap-0.5 mt-0.5">
                    {space.purchase_cost && (
                      <span className="text-[9px] font-medium text-gray-600">£{space.purchase_cost}</span>
                    )}
                    {space.type === 'tax' && space.amount && (
                      <span className="text-[9px] font-bold text-rose-700">£{space.amount}</span>
                    )}
                    {space.type === 'free_parking' && (
                      <span className="text-[9px] font-bold text-amber-800">£{gameState.free_parking_pot}</span>
                    )}
                    {space.type === 'go' && (
                      <span className="text-[9px] font-bold text-emerald-800">+£200</span>
                    )}
                    {space.is_mortgaged && (
                      <span className="text-[8px] font-bold bg-gray-700 text-white px-1 rounded">M</span>
                    )}
                    {ownerColor && !space.is_mortgaged && (
                      <span
                        className={`text-[8px] font-bold px-1 rounded border ${ownerColor}`}
                        title={`Owned by ${space.owner_name}`}
                      >
                        {getInitials(space.owner_name || '?')}
                      </span>
                    )}
                  </div>
                </div>

                {playersHere.length > 0 && (
                  <div className="flex flex-wrap gap-0.5 mt-0.5">
                    {playersHere.map(p => {
                      const isCurr = currentTurnPlayer?.id === p.id
                      return (
                        <span
                          key={p.id}
                          className={`inline-flex items-center justify-center text-[8px] sm:text-[9px] font-bold rounded-full w-4 h-4 sm:w-5 sm:h-5 border shadow-sm ${getPlayerTokenColor(p.id, gameState.turn_order)} ${
                            isCurr ? 'ring-2 ring-yellow-300 scale-110' : ''
                          }`}
                          title={`${p.name} (£${p.cash})${p.in_jail ? ' - In Jail' : ''}`}
                        >
                          {p.in_jail ? <Lock className="h-2.5 w-2.5" /> : getInitials(p.name)}
                        </span>
                      )
                    })}
                  </div>
                )}
              </button>
            )
          })}

          {/* Center 9x9 area */}
          <div
            className="bg-[#e3f4e5] p-3 sm:p-5 flex flex-col items-center justify-between gap-3"
            style={{ gridRow: '2 / 11', gridColumn: '2 / 11' }}
          >
            <div className="text-center space-y-1">
              <div className="inline-block bg-red-600 text-white font-black tracking-widest text-xl sm:text-3xl px-5 py-1.5 rounded border-2 border-white shadow">
                MONOPOLY
              </div>
              <div className="flex items-center justify-center gap-2 text-xs text-emerald-900 font-medium">
                <Badge variant="secondary" className="capitalize">
                  {gameState.version} Edition
                </Badge>
                <span className="inline-flex items-center gap-1 bg-yellow-100 text-yellow-900 px-2 py-0.5 rounded font-bold">
                  <ParkingCircle className="h-3.5 w-3.5" />
                  Free Parking: £{gameState.free_parking_pot}
                </span>
              </div>
            </div>

            {/* Live dice & turn activity */}
            <div className="w-full max-w-md space-y-2">
              {lastEvent ? (
                <Card className="bg-white/95 border-emerald-200 shadow-sm">
                  <CardContent className="p-3 space-y-2">
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <DieFace value={lastEvent.die1} />
                        <DieFace value={lastEvent.die2} />
                        <div>
                          <div className="text-sm font-bold text-gray-900">
                            {lastEvent.player_name} rolled {lastEvent.total}
                            {lastEvent.is_double ? ' (Doubles!)' : ''}
                          </div>
                          <div className="text-xs text-emerald-700 font-medium">
                            Landed on #{lastEvent.landed_space_index} {lastEvent.landed_space_name}
                          </div>
                        </div>
                      </div>
                    </div>

                    {lastEvent.card_drawn && (
                      <div
                        className={`rounded-md p-2 text-xs border-2 ${
                          lastEvent.card_drawn.deck === 'Chance'
                            ? 'bg-orange-50 border-orange-300 text-orange-950'
                            : 'bg-sky-50 border-sky-300 text-sky-950'
                        }`}
                      >
                        <div className="font-bold uppercase tracking-wide text-[10px] mb-0.5">
                          {lastEvent.card_drawn.deck}
                        </div>
                        {lastEvent.card_drawn.text}
                      </div>
                    )}

                    <ul className="text-xs text-gray-700 space-y-0.5 max-h-24 overflow-y-auto">
                      {lastEvent.events.map((ev, i) => (
                        <li key={i}>• {ev}</li>
                      ))}
                    </ul>
                  </CardContent>
                </Card>
              ) : (
                <div className="text-center text-sm text-emerald-900/70 bg-white/60 rounded-lg p-4">
                  Click <strong>Start Auto</strong>, <strong>Step Turn</strong>, or <strong>Roll Dice</strong> to begin moving tokens around the board.
                </div>
              )}

              {selectedSpace && (
                <Card className="bg-white border-blue-300 shadow-sm">
                  <CardContent className="p-3 text-xs space-y-1">
                    <div className="flex items-center justify-between">
                      <span className="font-bold text-sm text-gray-900">
                        #{selectedSpace.index} {selectedSpace.name}
                      </span>
                      <button
                        type="button"
                        className="text-gray-500 hover:text-gray-800"
                        onClick={() => setSelectedSpaceIdx(null)}
                      >
                        ✕
                      </button>
                    </div>
                    {selectedSpace.type === 'property' && (
                      <div className="space-y-1 text-gray-700">
                        <div className="flex gap-3 flex-wrap">
                          <span>Cost: <strong>£{selectedSpace.purchase_cost}</strong></span>
                          <span>Mortgage: <strong>£{selectedSpace.mortgage_value}</strong></span>
                          {selectedSpace.house_cost && <span>House: <strong>£{selectedSpace.house_cost}</strong></span>}
                        </div>
                        <div>
                          Owner:{' '}
                          <strong>{selectedSpace.owner_name ?? 'Unowned'}</strong>
                          {selectedSpace.is_mortgaged && ' (Mortgaged)'}
                          {selectedSpace.has_hotel && (
                            <span className="inline-flex items-center ml-2 text-red-700 font-semibold">
                              <Hotel className="h-3 w-3 mr-0.5" /> Hotel
                            </span>
                          )}
                          {!selectedSpace.has_hotel && (selectedSpace.houses ?? 0) > 0 && (
                            <span className="inline-flex items-center ml-2 text-green-700 font-semibold">
                              <Home className="h-3 w-3 mr-0.5" /> {selectedSpace.houses} house(s)
                            </span>
                          )}
                        </div>
                        {selectedSpace.rent && (
                          <div className="text-[11px] text-gray-600">
                            Rent: Base £{selectedSpace.rent['0']} · 1H £{selectedSpace.rent['1']} · 2H £{selectedSpace.rent['2']} · 3H £{selectedSpace.rent['3']} · 4H £{selectedSpace.rent['4']} · Hotel £{selectedSpace.rent['hotel']}
                          </div>
                        )}
                      </div>
                    )}
                    {selectedSpace.type === 'tax' && (
                      <div>Pay £{selectedSpace.amount} into the Free Parking pot.</div>
                    )}
                  </CardContent>
                </Card>
              )}
            </div>

            {/* Bottom legend & quick controls */}
            <div className="w-full flex flex-col items-center gap-2">
              {gameState.players.length > 0 && (
                <div className="flex items-center justify-center gap-2 flex-wrap">
                  {gameState.turn_order.map(pid => {
                    const p = gameState.players.find(pl => pl.id === pid)
                    if (!p) return null
                    const isCurr = currentTurnPlayer?.id === p.id
                    return (
                      <div
                        key={p.id}
                        className={`flex items-center gap-1.5 px-2 py-0.5 rounded-full text-xs bg-white border ${
                          isCurr ? 'ring-2 ring-emerald-600 font-bold' : 'border-gray-200'
                        }`}
                      >
                        <span className={`inline-flex items-center justify-center w-4 h-4 rounded-full text-[9px] font-bold ${getPlayerTokenColor(p.id, gameState.turn_order)}`}>
                          {getInitials(p.name)}
                        </span>
                        <span>{p.name}</span>
                        <span className="text-emerald-700 font-semibold">£{p.cash}</span>
                      </div>
                    )
                  })}
                </div>
              )}

              {gameState.turn_order.length > 0 && (
                <div className="flex items-center gap-2">
                  {gameState.automation.enabled ? (
                    <Button
                      size="sm"
                      variant="outline"
                      className="bg-amber-100 hover:bg-amber-200 text-amber-900"
                      onClick={() => onToggleAutomation(false)}
                      disabled={busy}
                    >
                      <Pause className="h-3.5 w-3.5 mr-1" />
                      Pause
                    </Button>
                  ) : (
                    <Button
                      size="sm"
                      className="bg-emerald-600 hover:bg-emerald-700 text-white"
                      onClick={() => onToggleAutomation(true)}
                      disabled={busy || Boolean(gameState.automation.pending_payment)}
                    >
                      <Play className="h-3.5 w-3.5 mr-1" />
                      Start Auto
                    </Button>
                  )}
                  <Button
                    size="sm"
                    variant="outline"
                    className="bg-white"
                    onClick={onStepTurn}
                    disabled={busy || Boolean(gameState.automation.pending_payment) || gameState.automation.manual_turn_rolled}
                  >
                    <SkipForward className="h-3.5 w-3.5 mr-1" />
                    Step
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    className="bg-white"
                    onClick={onManualRoll}
                    disabled={busy || Boolean(gameState.automation.pending_payment) || gameState.automation.manual_turn_rolled}
                  >
                    <Dices className="h-3.5 w-3.5 mr-1" />
                    Roll Dice
                  </Button>
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
