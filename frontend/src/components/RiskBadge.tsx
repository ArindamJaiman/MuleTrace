import React from 'react'
import { AlertTriangle, Eye, ShieldCheck } from 'lucide-react'
import type { RiskLevel } from '../types'
import { riskBadgeClasses } from '../utils/format'

interface Props {
  level: RiskLevel
  score?: number
  compact?: boolean
}

export const RiskBadge: React.FC<Props> = ({ level, score, compact = false }) => {
  const Icon = level === 'high' ? AlertTriangle : level === 'monitor' ? Eye : ShieldCheck
  const label = level === 'high' ? 'HIGH' : level === 'monitor' ? 'MONITOR' : 'LOW'

  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full font-semibold tracking-wide ${
        compact ? 'px-2 py-0.5 text-[10px]' : 'px-2.5 py-1 text-[11px]'
      } ${riskBadgeClasses(level)}`}
    >
      <Icon className={compact ? 'h-3 w-3' : 'h-3.5 w-3.5'} />
      <span>{label}</span>
      {score !== undefined && <span className="mono-num opacity-90">{score.toFixed(1)}</span>}
    </span>
  )
}
