import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react"

import { isAnomaly } from "@/types/telemetry"
import { type TelemetryEvent } from "@/types/telemetry"

const HISTORY_LIMIT = 300
const RETRY_INTERVAL_MS = 4000

type TelemetryContextValue = {
  events: TelemetryEvent[]
  filteredEvents: TelemetryEvent[]
  latest: TelemetryEvent | null
  source: "live" | "offline"
  backendReady: boolean
  loading: boolean
  error: string | null
  riskRate: number
  avgScore: number
  appendEvent: (event: TelemetryEvent) => void
}

const TelemetryContext = createContext<TelemetryContextValue | null>(null)

async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(path)
  if (!response.ok) {
    throw new Error(`Request failed ${response.status}`)
  }
  return (await response.json()) as T
}

export function TelemetryProvider({ children }: { children: ReactNode }) {
  const [events, setEvents] = useState<TelemetryEvent[]>([])
  const [backendReady, setBackendReady] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>("Connecting to backend...")

  useEffect(() => {
    let cancelled = false

    const bootstrap = async () => {
      try {
        const [remote, history] = await Promise.all([
          getJson<string[]>("/api/shipments"),
          getJson<TelemetryEvent[]>(`/telemetry/history?limit=${HISTORY_LIMIT}`),
        ])
        if (cancelled) {
          return
        }

        if (!remote.length) {
          throw new Error("No shipments available")
        }

        setEvents(history)
        setBackendReady(true)
        setError(null)
        setLoading(false)
      } catch {
        if (cancelled) {
          return
        }

        setBackendReady(false)
        setEvents([])
        setLoading(true)
        setError("Waiting for backend telemetry...")
      }
    }

    void bootstrap()

    const retryId = window.setInterval(() => {
      if (!backendReady) {
        void bootstrap()
      }
    }, RETRY_INTERVAL_MS)

    return () => {
      cancelled = true
      window.clearInterval(retryId)
    }
  }, [backendReady])

  useEffect(() => {
    if (!backendReady) {
      return
    }

    const source = new EventSource("/telemetry/stream?interval_ms=1000")

    source.onmessage = (message) => {
      try {
        const event = JSON.parse(message.data) as TelemetryEvent
        setEvents((previous) => {
          const existingIndex = previous.findIndex((item) => item.event_id === event.event_id)
          if (existingIndex >= 0) {
            const next = [...previous]
            next[existingIndex] = event
            return next
          }
          return [...previous, event].slice(-HISTORY_LIMIT)
        })
        setError(null)
      } catch {
        setError("Invalid telemetry stream payload")
      }
    }

    source.onerror = () => {
      source.close()
      setBackendReady(false)
      setError("Backend unavailable. Reconnecting...")
    }

    return () => source.close()
  }, [backendReady])

  const filteredEvents = events

  const metrics = useMemo(() => {
    if (!events.length) {
      return {
        latest: null as TelemetryEvent | null,
        avgScore: 0,
        riskRate: 0,
      }
    }

    let scoreSum = 0
    let anomalies = 0
    for (const item of events) {
      scoreSum += item.anomaly_score
      if (isAnomaly(item.severity)) {
        anomalies += 1
      }
    }

    return {
      latest: events[events.length - 1],
      avgScore: scoreSum / events.length,
      riskRate: (anomalies / events.length) * 100,
    }
  }, [events])

  const appendEvent = useCallback((event: TelemetryEvent) => {
    setEvents((previous) => {
      const existingIndex = previous.findIndex((item) => item.event_id === event.event_id)
      if (existingIndex >= 0) {
        const next = [...previous]
        next[existingIndex] = event
        return next
      }
      return [...previous, event].slice(-HISTORY_LIMIT)
    })
  }, [])

  const value = useMemo<TelemetryContextValue>(() => ({
    events,
    filteredEvents,
    latest: metrics.latest,
    source: backendReady ? "live" : "offline",
    backendReady,
    loading,
    error,
    riskRate: metrics.riskRate,
    avgScore: metrics.avgScore,
    appendEvent,
  }), [
    events,
    filteredEvents,
    metrics,
    backendReady,
    loading,
    error,
    appendEvent,
  ])

  return <TelemetryContext.Provider value={value}>{children}</TelemetryContext.Provider>
}

export function useTelemetry() {
  const context = useContext(TelemetryContext)
  if (!context) {
    throw new Error("useTelemetry must be used inside TelemetryProvider")
  }
  return context
}
