export type Severity = "LOW" | "MEDIUM" | "HIGH" | "CRITICAL"

export type ShipmentRoute = {
  route_id: string
  route_name: string
  source_city: string
  destination_city: string
  source_latitude: number
  source_longitude: number
  destination_latitude: number
  destination_longitude: number
  transport_mode: "SEA" | "ROAD" | "TRAIN"
}

export type TelemetryEvent = ShipmentRoute & {
  event_id: string
  timestamp: string
  shipment_id: string
  device_id: string
  latitude: number
  longitude: number
  speed_kmh: number
  heading_deg: number
  temperature_c: number
  humidity_pct: number
  pressure_kpa: number
  vibration_g: number
  shock_g: number
  door_open: boolean
  battery_pct: number
  fuel_level_pct: number
  light_lux: number
  co2_ppm: number
  eta_minutes: number
  progress_pct: number
  anomaly_score: number
  severity: Severity
  anomaly_tags: string[]
  payload_hash?: string | null
  chain_tx_id?: string | null
  chain_mode?: string | null
  chain_logged_at?: string | null
  asset_id?: number | null
  asset_tx_id?: string | null
  explorer_tx_url?: string | null
  explorer_asset_url?: string | null
}

export type VerifyResponse = {
  alert_id: string
  status: "VERIFIED" | "TAMPERED" | "UNAVAILABLE"
  on_chain_hash: string | null
  recomputed_hash: string
  tx_id: string | null
  asset_id: number | null
  chain_mode: string | null
  explorer_tx_url: string | null
  explorer_asset_url?: string | null
  certificate_status?: "VERIFIED" | "TAMPERED" | "UNAVAILABLE" | null
  certificate_reason?: string | null
}

export function isAnomaly(severity: Severity): boolean {
  return severity === "MEDIUM" || severity === "HIGH" || severity === "CRITICAL"
}

export function severityBadgeVariant(
  severity: Severity
): "default" | "secondary" | "outline" | "destructive" {
  if (severity === "CRITICAL" || severity === "HIGH") {
    return "destructive"
  }
  if (severity === "MEDIUM") {
    return "secondary"
  }
  return "outline"
}
