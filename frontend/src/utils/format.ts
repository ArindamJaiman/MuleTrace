import type { RiskLevel } from '../types'

export function formatINR(paise: number, compact = false): string {
  const rupees = paise / 100
  if (compact) {
    if (Math.abs(rupees) >= 10000000) return `₹${(rupees / 10000000).toFixed(2)}Cr`
    if (Math.abs(rupees) >= 100000) return `₹${(rupees / 100000).toFixed(2)}L`
    if (Math.abs(rupees) >= 1000) return `₹${(rupees / 1000).toFixed(1)}k`
  }
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: rupees >= 100 ? 0 : 2,
  }).format(rupees)
}

/** Display simulated UTC ISO timestamps consistently in IST (+05:30). */
export function formatIST(isoUtc: string | null | undefined, withSeconds = false): string {
  if (!isoUtc) return '—'
  const dt = new Date(isoUtc)
  if (Number.isNaN(dt.getTime())) return isoUtc
  return (
    new Intl.DateTimeFormat('en-IN', {
      timeZone: 'Asia/Kolkata',
      month: 'short',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      ...(withSeconds ? { second: '2-digit' } : {}),
      hour12: false,
    }).format(dt) + ' IST'
  )
}

export function formatPct(val: number | null | undefined, digits = 1): string {
  if (val === null || val === undefined) return '—'
  return `${(val * 100).toFixed(digits)}%`
}

export function riskBadgeClasses(level: RiskLevel): string {
  if (level === 'high') {
    return 'bg-red-500/15 text-red-300 border border-red-500/35'
  }
  if (level === 'monitor') {
    return 'bg-amber-500/15 text-amber-300 border border-amber-500/35'
  }
  return 'bg-emerald-500/15 text-emerald-300 border border-emerald-500/30'
}

export function riskColorHex(level: RiskLevel): string {
  if (level === 'high') return '#ef4444'
  if (level === 'monitor') return '#f59e0b'
  return '#10b981'
}

export const BANK_COLOR_MAP: Record<string, string> = {
  INDUS: '#38bdf8',
  SOVRN: '#818cf8',
  KAVRI: '#2dd4bf',
  ARAV: '#94a3b8',
}

export const BANK_SHORT_MAP: Record<string, string> = {
  INDUS: 'Indus Crest',
  SOVRN: 'Sovereign',
  KAVRI: 'Kaveri',
  ARAV: 'Aravalli',
}

export const REASON_LABELS: Record<string, string> = {
  RAPID_PASS_THROUGH: 'Rapid Pass-Through',
  PASS_THROUGH_RATIO: 'High Pass-Through Ratio',
  CLOSED_TRANSFER_LOOP: 'Closed Loop',
  MULTI_HOP_CHAIN: 'Multi-Hop Chain',
  LINKED_SUSPICIOUS_CLUSTER: 'Linked Cluster',
  RAPID_FAN_IN_OUT: 'Fan-In / Fan-Out',
  NARROW_FUNNEL_CONCENTRATION: 'Narrow Funnel',
  SHARED_LAYER_PEERS: 'Shared Layer Peers',
  VOLUME_CONCENTRATION_BURST: 'Volume Burst',
  NEW_ACCOUNT_HIGH_VELOCITY: 'New Acc. High Velocity',
  VELOCITY_SPIKE: 'Velocity Spike',
  CROSS_BANK_RELAY: 'Cross-Bank Relay',
  MERCHANT_CONTEXT_OFFSET: 'Retail Context Offset',
}

export function humanReason(code: string): string {
  return REASON_LABELS[code] || code.replace(/_/g, ' ')
}

export function formatDwell(minutes: number | null | undefined): string {
  if (minutes === null || minutes === undefined) return '—'
  if (minutes < 60) return `${Math.round(minutes)}m`
  const hrs = minutes / 60
  if (hrs < 48) return `${hrs.toFixed(1)}h`
  return `${(hrs / 24).toFixed(1)}d`
}
