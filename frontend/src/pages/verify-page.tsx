import { useMemo, useState } from "react"
import { CheckCircle2Icon, SearchIcon, TriangleAlertIcon } from "lucide-react"

import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { useTelemetry } from "@/providers/telemetry-provider"
import { type TelemetryEvent } from "@/types/telemetry"
import { type VerifyResponse } from "@/types/telemetry"

function isChainDerivedSabotage(event: TelemetryEvent): boolean {
  const hasChainEvidence = Boolean(event.chain_tx_id || event.asset_id)
  return hasChainEvidence && event.severity !== "HIGH" && event.severity !== "CRITICAL"
}

export function VerifyPage() {
  const { filteredEvents } = useTelemetry()
  const [alertId, setAlertId] = useState("")
  const [result, setResult] = useState<VerifyResponse | null>(null)
  const [message, setMessage] = useState<string | null>(null)

  const knownIds = useMemo(() => {
    return filteredEvents
      .filter((event) => !!event.chain_tx_id || !!event.asset_id)
      .slice(-60)
      .reverse()
      .map((event) => event.event_id)
  }, [filteredEvents])

  return (
    <div className="grid gap-3 lg:grid-cols-[360px_1fr]">
      <Card>
        <CardHeader>
          <CardTitle>Verification</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="space-y-1">
            <Label htmlFor="alert-id">Alert ID</Label>
            <Input id="alert-id" value={alertId} onChange={(event) => setAlertId(event.target.value)} placeholder="SHIP-101-..." />
          </div>
          <Button
            className="w-full"
            onClick={async () => {
              const targetId = alertId.trim()
              if (!targetId) {
                setResult(null)
                setMessage("Enter an alert ID")
                return
              }

              setMessage(null)

              try {
                const response = await fetch(`/verify/${targetId}`)
                if (!response.ok) {
                  setResult(null)
                  try {
                    const payload = (await response.json()) as { detail?: string }
                    setMessage(payload.detail ?? (response.status === 404 ? "Alert not found" : "Verification failed"))
                  } catch {
                    setMessage(response.status === 404 ? "Alert not found" : "Verification failed")
                  }
                  return
                }

                const data = (await response.json()) as VerifyResponse
                const sabotageMatch = filteredEvents.find((event) => event.event_id === targetId)
                const isSabotageTarget = sabotageMatch ? isChainDerivedSabotage(sabotageMatch) : false
                if (data.status === "UNAVAILABLE" && !isSabotageTarget) {
                  setResult(null)
                  setMessage("Only on-chain alerts are shown in Verify")
                  return
                }
                setResult(data)
              } catch {
                setResult(null)
                setMessage("Backend unavailable")
              }
            }}
          >
            <SearchIcon data-icon="inline-start" />
            Verify
          </Button>

          <div className="space-y-1">
            <Label className="text-xs">Recent IDs</Label>
            <div className="max-h-40 space-y-1 overflow-auto rounded-md border p-2 text-xs">
              {knownIds.map((id) => (
                <button key={id} className="hover:bg-muted block w-full rounded px-1 py-0.5 text-left" onClick={() => setAlertId(id)}>
                  {id}
                </button>
              ))}
            </div>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Result</CardTitle>
        </CardHeader>
        <CardContent className="space-y-2">
          {message ? <div className="text-destructive text-sm">{message}</div> : null}
          {!result ? (
            <div className="text-muted-foreground text-sm">No result</div>
          ) : (
            <>
              <Badge variant={result.status === "VERIFIED" ? "default" : result.status === "UNAVAILABLE" ? "outline" : "destructive"} className="gap-1">
                {result.status === "VERIFIED" ? <CheckCircle2Icon className="size-3" /> : <TriangleAlertIcon className="size-3" />}
                {result.status}
              </Badge>

              <div className="grid gap-2 text-xs sm:grid-cols-2">
                <Item label="Alert" value={result.alert_id} />
                <Item label="On-chain" value={result.on_chain_hash ?? "-"} />
                <Item label="Recomputed" value={result.recomputed_hash} />
                <Item label="Certificate" value={result.certificate_status ?? "UNAVAILABLE"} />
                <Item label="Cert reason" value={result.certificate_reason ?? "-"} />
                <Item label="Explorer" value={result.explorer_tx_url ?? "-"} href={result.explorer_tx_url ?? undefined} />
                <Item label="Asset" value={result.explorer_asset_url ?? "-"} href={result.explorer_asset_url ?? undefined} />
              </div>
            </>
          )}
        </CardContent>
      </Card>
    </div>
  )
}

function Item({ label, value, href }: { label: string; value: string; href?: string }) {
  return (
    <div className="rounded-lg border p-2">
      <div className="text-muted-foreground text-[11px]">{label}</div>
      {href ? (
        <a href={href} target="_blank" rel="noreferrer" className="break-all text-sm underline">
          {value}
        </a>
      ) : (
        <div className="break-all text-sm">{value}</div>
      )}
    </div>
  )
}
