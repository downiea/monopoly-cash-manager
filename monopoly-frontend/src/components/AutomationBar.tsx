import { useState, useEffect } from 'react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Badge } from '@/components/ui/badge'
import { Play, Pause, SkipForward, Dices, AlertTriangle, CheckCircle2, ShoppingBag } from 'lucide-react'
import { GameState, Player } from '@/types/game'

interface AutomationBarProps {
  gameState: GameState
  currentTurnPlayer: Player | undefined
  countdown: number | null
  busy: boolean
  onToggleAutomation: (enabled: boolean) => void
  onUpdateDelay: (seconds: number) => void
  onStepTurn: () => void
  onManualRoll: () => void
  onSettlePending: () => void
  onDismissPending: () => void
  onQuickBuy: (playerId: number, propertyId: string) => void
}

export function DieFace({ value, size = 'md' }: { value: number; size?: 'sm' | 'md' }) {
  const pips: Record<number, number[]> = {
    1: [4],
    2: [0, 8],
    3: [0, 4, 8],
    4: [0, 2, 6, 8],
    5: [0, 2, 4, 6, 8],
    6: [0, 2, 3, 5, 6, 8],
  }
  const active = pips[value] || []
  const boxClass = size === 'sm' ? 'w-7 h-7 p-1' : 'w-9 h-9 p-1.5'
  const dotClass = size === 'sm' ? 'w-1.5 h-1.5' : 'w-1.5 h-1.5'

  return (
    <div className={`${boxClass} bg-white border-2 border-gray-800 rounded-md shadow-sm grid grid-cols-3 grid-rows-3 place-items-center`}>
      {Array.from({ length: 9 }).map((_, idx) => (
        <span
          key={idx}
          className={`${dotClass} rounded-full ${active.includes(idx) ? 'bg-gray-900' : 'bg-transparent'}`}
        />
      ))}
    </div>
  )
}

export function AutomationBar({
  gameState,
  currentTurnPlayer,
  countdown,
  busy,
  onToggleAutomation,
  onUpdateDelay,
  onStepTurn,
  onManualRoll,
  onSettlePending,
  onDismissPending,
  onQuickBuy,
}: AutomationBarProps) {
  const { automation, turn_order } = gameState
  const [delayInput, setDelayInput] = useState(String(automation.turn_delay_seconds))

  useEffect(() => {
    setDelayInput(String(automation.turn_delay_seconds))
  }, [automation.turn_delay_seconds])

  if (turn_order.length === 0) return null

  const pending = automation.pending_payment
  const lastEvent = automation.last_turn_event
  const pendingPlayer = pending ? gameState.players.find(p => p.id === pending.player_id) : undefined
  const canSettlePending = Boolean(pending && pendingPlayer && pendingPlayer.cash >= pending.amount)

  const handleDelayBlur = () => {
    const val = parseFloat(delayInput)
    if (!Number.isNaN(val) && val >= 1 && val <= 60 && val !== automation.turn_delay_seconds) {
      onUpdateDelay(val)
    } else {
      setDelayInput(String(automation.turn_delay_seconds))
    }
  }

  let statusBadge: JSX.Element
  if (pending) {
    statusBadge = (
      <Badge variant="destructive" className="gap-1">
        <AlertTriangle className="h-3 w-3" />
        Paused: Insufficient Funds
      </Badge>
    )
  } else if (automation.manual_turn_rolled) {
    statusBadge = (
      <Badge className="bg-blue-100 text-blue-900 border border-blue-300 hover:bg-blue-100">
        {currentTurnPlayer?.name ?? 'Player'} rolled — click Next Turn
      </Badge>
    )
  } else if (automation.enabled && automation.waiting_for_manual) {
    statusBadge = (
      <Badge className="bg-amber-100 text-amber-900 border border-amber-300 hover:bg-amber-100">
        Paused for manual player: {currentTurnPlayer?.name ?? 'Unknown'}
      </Badge>
    )
  } else if (automation.enabled) {
    statusBadge = (
      <Badge className="bg-emerald-100 text-emerald-900 border border-emerald-300 hover:bg-emerald-100">
        Running{countdown !== null ? ` · next turn in ${countdown}s` : ''}
      </Badge>
    )
  } else {
    statusBadge = (
      <Badge variant="secondary">
        Automation Paused
      </Badge>
    )
  }

  // Only show quick-buy if the last event was a manual roll by the current turn player for an still-unowned property
  const showQuickBuy = Boolean(
    lastEvent?.can_buy_property &&
    currentTurnPlayer &&
    lastEvent.player_id === currentTurnPlayer.id &&
    gameState.available_properties.some(p => p.property_id === lastEvent.can_buy_property?.property_id)
  )

  return (
    <div className="bg-white rounded-lg p-3 mb-4 shadow space-y-2.5">
      <div className="flex items-center justify-between gap-2 flex-wrap">
        <div className="flex items-center gap-2 flex-wrap">
          <span className="text-sm font-semibold text-gray-700">Automation:</span>
          {automation.enabled ? (
            <Button
              size="sm"
              variant="outline"
              className="bg-amber-100 hover:bg-amber-200 text-amber-900 border-amber-300"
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
              disabled={busy || Boolean(pending)}
            >
              <Play className="h-3.5 w-3.5 mr-1" />
              Start Auto
            </Button>
          )}

          <Button
            size="sm"
            variant="outline"
            onClick={onStepTurn}
            disabled={busy || Boolean(pending) || automation.manual_turn_rolled}
            title={automation.manual_turn_rolled ? 'Click Next Turn to continue' : 'Run one automated turn now'}
          >
            <SkipForward className="h-3.5 w-3.5 mr-1" />
            Step Turn
          </Button>

          <Button
            size="sm"
            variant="outline"
            className="bg-indigo-50 hover:bg-indigo-100 text-indigo-800 border-indigo-200"
            onClick={onManualRoll}
            disabled={busy || Boolean(pending) || automation.manual_turn_rolled}
            title={automation.manual_turn_rolled ? 'Already rolled — click Next Turn to continue' : 'Emulate a 2d6 dice roll for the current player'}
          >
            <Dices className="h-3.5 w-3.5 mr-1" />
            Roll Dice ({currentTurnPlayer?.name ?? ''})
          </Button>

          <div className="flex items-center gap-1 text-xs text-gray-600 ml-1">
            <label htmlFor="turn-delay-input">Pause:</label>
            <Input
              id="turn-delay-input"
              type="number"
              min={1}
              max={60}
              step={1}
              value={delayInput}
              onChange={e => setDelayInput(e.target.value)}
              onBlur={handleDelayBlur}
              onKeyDown={e => {
                if (e.key === 'Enter') handleDelayBlur()
              }}
              className="h-7 w-16 text-xs px-2"
            />
            <span>s</span>
          </div>
        </div>

        <div className="flex items-center gap-2">
          {statusBadge}
        </div>
      </div>

      {pending && (
        <div className="flex items-center justify-between gap-3 flex-wrap bg-red-50 border border-red-300 rounded-md px-3 py-2 text-sm text-red-900">
          <div className="flex items-center gap-2">
            <AlertTriangle className="h-4 w-4 shrink-0 text-red-600" />
            <span>
              <strong>{pending.player_name}</strong> owes <strong>£{pending.amount}</strong> to{' '}
              <strong>{pending.each_other_player ? 'all other players' : pending.to_player_name}</strong> ({pending.description}) — currently has £{pendingPlayer?.cash ?? 0}.
              Mortgage or sell properties to cover it, then settle.
            </span>
          </div>
          <div className="flex items-center gap-2">
            <Button
              size="sm"
              className="bg-emerald-600 hover:bg-emerald-700 text-white h-7"
              disabled={!canSettlePending || busy}
              onClick={onSettlePending}
            >
              <CheckCircle2 className="h-3.5 w-3.5 mr-1" />
              Settle £{pending.amount}
            </Button>
            <Button size="sm" variant="outline" className="h-7" disabled={busy} onClick={onDismissPending}>
              Dismiss
            </Button>
          </div>
        </div>
      )}

      {lastEvent && (
        <div className="flex items-center justify-between gap-3 flex-wrap bg-slate-50 border border-slate-200 rounded-md px-3 py-2">
          <div className="flex items-center gap-3 flex-wrap">
            <div className="flex items-center gap-1.5">
              <DieFace value={lastEvent.die1} size="sm" />
              <DieFace value={lastEvent.die2} size="sm" />
              {lastEvent.is_double && (
                <Badge className="bg-purple-100 text-purple-800 hover:bg-purple-100 text-[10px] px-1.5">
                  DOUBLES
                </Badge>
              )}
            </div>
            <div className="text-xs text-gray-800 space-y-0.5">
              <div className="font-medium">
                {lastEvent.player_name} rolled {lastEvent.die1}+{lastEvent.die2}={lastEvent.total} →{' '}
                <span className="text-emerald-800 font-semibold">{lastEvent.landed_space_name}</span>
              </div>
              {lastEvent.card_drawn && (
                <div className="text-amber-800 font-medium">
                  [{lastEvent.card_drawn.deck}] {lastEvent.card_drawn.text}
                </div>
              )}
              {lastEvent.events.length > 0 && (
                <div className="text-gray-600">
                  {lastEvent.events.slice(-2).join(' · ')}
                </div>
              )}
            </div>
          </div>

          {showQuickBuy && lastEvent.can_buy_property && currentTurnPlayer && (
            <Button
              size="sm"
              className="bg-green-600 hover:bg-green-700 text-white h-8"
              disabled={busy || currentTurnPlayer.cash < lastEvent.can_buy_property.cost}
              onClick={() => onQuickBuy(currentTurnPlayer.id, lastEvent.can_buy_property!.property_id)}
            >
              <ShoppingBag className="h-3.5 w-3.5 mr-1" />
              Buy {lastEvent.can_buy_property.name} (£{lastEvent.can_buy_property.cost})
            </Button>
          )}
        </div>
      )}
    </div>
  )
}
