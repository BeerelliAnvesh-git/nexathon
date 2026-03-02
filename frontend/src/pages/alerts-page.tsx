import { CheckCircle2Icon, CircleAlertIcon, Clock3Icon, ExternalLinkIcon, ShieldAlertIcon } from "lucide-react"
import { useEffect, useMemo, useState } from "react"

import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { TablePagination } from "@/components/table-pagination"
import { useAuth } from "@/providers/auth-provider"
import { useTelemetry } from "@/providers/telemetry-provider"
import { severityBadgeVariant } from "@/types/telemetry"
import { type TelemetryEvent } from "@/types/telemetry"
import { toast } from "sonner"

const statusIcon = {
  PENDING: Clock3Icon,
  LOGGED: CheckCircle2Icon,
  CERTIFIED: ShieldAlertIcon,
} as const

function computeStatus(chainTxId?: string | null, assetId?: number | null) {
  if (assetId) return "CERTIFIED"
  if (chainTxId) return "LOGGED"
  return "PENDING"
}

function toErrorMessage(value: unknown): string | undefined {
  if (typeof value === "string") {
    return value
  }

  if (Array.isArray(value)) {
    const parts = value
      .map((item) => toErrorMessage(item))
      .filter((item): item is string => Boolean(item && item.trim().length > 0))
    return parts.length > 0 ? parts.join("; ") : undefined
  }

  if (value && typeof value === "object") {
    const candidate = value as { msg?: unknown; message?: unknown; detail?: unknown }
    return toErrorMessage(candidate.message) ?? toErrorMessage(candidate.msg) ?? toErrorMessage(candidate.detail)
  }

  return undefined
}

async function postJson<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch(path, {
    method: "POST",
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  })
  if (!response.ok) {
    const raw = await response.text()
    let detail: string | undefined
    if (raw) {
      try {
        const payload = JSON.parse(raw) as { detail?: unknown; message?: unknown }
        detail = toErrorMessage(payload.detail) ?? toErrorMessage(payload.message)
      } catch {
        detail = raw
      }
    }
    throw new Error(detail ?? `Request failed ${response.status}`)
  }
  return (await response.json()) as T
}

function openExternal(url?: string | null) {
  if (!url) return
  window.open(url, "_blank", "noopener,noreferrer")
}

type ConfirmResponse = {
  alert_id: string
  confirmed: boolean
  tx_id?: string
  explorer_tx_url?: string
  explorer_asset_url?: string
  error?: string
}

type CertificateResponse = {
  alert_id: string
  minted: boolean
  asset_id?: number
  explorer_asset_url?: string
  error?: string
}

function isChainBacked(event: TelemetryEvent): boolean {
  return Boolean(event.chain_tx_id || event.asset_id)
}

function isChainDerivedSabotage(event: TelemetryEvent): boolean {
  return isChainBacked(event) && event.severity !== "HIGH" && event.severity !== "CRITICAL"
}

function inferredOriginalSeverity(event: TelemetryEvent): "HIGH" | "CRITICAL" | null {
  if (event.asset_id) {
    return "CRITICAL"
  }
  if (event.chain_tx_id) {
    return "HIGH"
  }
  return null
}

export function AlertsPage() {
  const PAGE_SIZE = 10
  const { user } = useAuth()
  const { filteredEvents, appendEvent } = useTelemetry()
  const [sabotageOpen, setSabotageOpen] = useState(false)
  const [targetAlertId, setTargetAlertId] = useState("")
  const [targetSeverity, setTargetSeverity] = useState<"NORMAL" | "MEDIUM" | "HIGH" | "CRITICAL">("CRITICAL")
  const [submittingSabotage, setSubmittingSabotage] = useState(false)
  const [currentPage, setCurrentPage] = useState(1)

  const alertRows = filteredEvents
    .filter((item) => item.severity === "HIGH" || item.severity === "CRITICAL" || isChainDerivedSabotage(item))
    .slice(-80)
    .reverse()

  const totalPages = Math.max(1, Math.ceil(alertRows.length / PAGE_SIZE))

  useEffect(() => {
    if (currentPage > totalPages) {
      setCurrentPage(totalPages)
    }
  }, [currentPage, totalPages])

  const pagedAlertRows = useMemo(() => {
    const start = (currentPage - 1) * PAGE_SIZE
    return alertRows.slice(start, start + PAGE_SIZE)
  }, [alertRows, currentPage])

  return (
    <Card>
      <CardHeader>
        <div className="flex items-center justify-between gap-2">
          <CardTitle className="flex items-center gap-2">
            <CircleAlertIcon className="text-destructive" />
            Alerts
          </CardTitle>
          <div className="flex items-center gap-2">
            <Button
              size="sm"
              variant="destructive"
              disabled={user?.role !== "admin"}
              onClick={() => {
                if (user?.role !== "admin") {
                  return
                }

                void (async () => {
                  try {
                    const response = await postJson<{ armed: boolean; shipment_id?: string }>("/api/force-critical-next", {})
                    if (!response.armed) {
                      toast.error("Failed to arm critical trigger")
                      return
                    }
                    toast.success("Next live log is armed as CRITICAL")
                  } catch (error) {
                    toast.error(error instanceof Error ? error.message : "Failed to arm critical trigger")
                  }
                })()
              }}
            >
              Force next CRITICAL
            </Button>
            <Button
              size="sm"
              variant="outline"
              disabled={user?.role !== "admin"}
              onClick={() => setSabotageOpen(true)}
            >
              Sabotage by ID
            </Button>
          </div>
        </div>
      </CardHeader>
      <CardContent>
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Time</TableHead>
              <TableHead>Alert</TableHead>
              <TableHead>Severity</TableHead>
              <TableHead>Status</TableHead>
              <TableHead>Tx</TableHead>
              <TableHead>Action</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {pagedAlertRows.map((event) => {
              const status = computeStatus(event.chain_tx_id, event.asset_id)
              const StatusIcon = statusIcon[status]
              const isSabotage = isChainDerivedSabotage(event)
              const severityFrom = inferredOriginalSeverity(event)
              const severityTo = event.severity
              return (
                <TableRow key={event.event_id}>
                  <TableCell>{new Date(event.timestamp).toLocaleTimeString()}</TableCell>
                  <TableCell className="font-medium">
                    <div className="flex items-center gap-2">
                      <span>{event.event_id}</span>
                      {isSabotage ? <Badge className="bg-amber-100 text-amber-900 dark:bg-amber-500/20 dark:text-amber-300">SABOTAGE</Badge> : null}
                    </div>
                  </TableCell>
                  <TableCell>
                    <div className="flex flex-col gap-1">
                      <Badge variant={severityBadgeVariant(event.severity)}>{event.severity}</Badge>
                      {isSabotage && severityFrom ? (
                        <span className="text-muted-foreground text-[11px]">{severityFrom} → {severityTo}</span>
                      ) : null}
                    </div>
                  </TableCell>
                  <TableCell>
                    <Badge variant="outline" className="gap-1">
                      <StatusIcon className="size-3" /> {status}
                    </Badge>
                  </TableCell>
                  <TableCell>
                    {event.explorer_tx_url ? (
                      <Button variant="ghost" size="sm" asChild>
                        <a href={event.explorer_tx_url} target="_blank" rel="noreferrer">
                          <ExternalLinkIcon />
                        </a>
                      </Button>
                    ) : (
                      <span className="text-muted-foreground text-xs">-</span>
                    )}
                  </TableCell>
                  <TableCell>
                    <DropdownMenu>
                      <DropdownMenuTrigger asChild>
                        <Button variant="outline" size="sm">Open</Button>
                      </DropdownMenuTrigger>
                      <DropdownMenuContent align="end">
                        <DropdownMenuItem
                          disabled={user?.role !== "admin"}
                          onSelect={(ev) => {
                            ev.preventDefault()
                            if (user?.role !== "admin") {
                              return
                            }

                            const isSabotage = isChainDerivedSabotage(event)
                            if (!isSabotage && event.severity !== "HIGH" && event.severity !== "CRITICAL") {
                              toast.error("Log on-chain is only available for HIGH or CRITICAL alerts")
                              return
                            }

                            void (async () => {
                              try {
                                const response = await postJson<ConfirmResponse>(`/alerts/${event.event_id}/confirm`)
                                if (!response.confirmed) {
                                  toast.error(response.error ?? "On-chain log failed")
                                  return
                                }
                                toast.success(`Logged on-chain: ${response.alert_id}`, {
                                  description: response.explorer_tx_url ?? response.tx_id,
                                })
                                openExternal(response.explorer_tx_url)
                              } catch (error) {
                                toast.error(error instanceof Error ? error.message : "On-chain log failed")
                              }
                            })()
                          }}
                        >
                          Log on-chain
                        </DropdownMenuItem>
                        <DropdownMenuItem
                          disabled={user?.role !== "admin"}
                          onSelect={(ev) => {
                            ev.preventDefault()
                            if (user?.role !== "admin") {
                              return
                            }

                            const isSabotage = isChainDerivedSabotage(event)
                            if (!isSabotage && event.severity !== "CRITICAL") {
                              toast.error("Mint certificate is only available for CRITICAL alerts")
                              return
                            }

                            void (async () => {
                              try {
                                const response = await postJson<CertificateResponse>(`/alerts/${event.event_id}/certificate`)
                                if (!response.minted) {
                                  toast.error(response.error ?? "Certificate mint failed")
                                  return
                                }
                                toast.success(`Certificate minted: ${response.asset_id ?? "-"}`, {
                                  description: response.explorer_asset_url,
                                })
                                openExternal(response.explorer_asset_url)
                              } catch (error) {
                                toast.error(error instanceof Error ? error.message : "Certificate mint failed")
                              }
                            })()
                          }}
                        >
                          Mint certificate
                        </DropdownMenuItem>
                      </DropdownMenuContent>
                    </DropdownMenu>
                  </TableCell>
                </TableRow>
              )
            })}

            {!alertRows.length ? (
              <TableRow>
                <TableCell colSpan={6} className="text-muted-foreground text-center">No alerts</TableCell>
              </TableRow>
            ) : null}
          </TableBody>
        </Table>
        <TablePagination
          totalItems={alertRows.length}
          pageSize={PAGE_SIZE}
          currentPage={currentPage}
          onPageChange={setCurrentPage}
        />
      </CardContent>

      <Dialog open={sabotageOpen} onOpenChange={setSabotageOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Sabotage by alert ID</DialogTitle>
            <DialogDescription>
              Inject sabotage linked to any alert ID and select resulting anomaly severity.
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-3">
            <div className="space-y-1">
              <Label htmlFor="sabotage-id">Target alert ID</Label>
              <Input
                id="sabotage-id"
                value={targetAlertId}
                onChange={(event) => setTargetAlertId(event.target.value)}
                placeholder="Paste alert id"
              />
            </div>
            <div className="space-y-1">
              <Label>Result severity</Label>
              <Select value={targetSeverity} onValueChange={(value) => setTargetSeverity(value as "NORMAL" | "MEDIUM" | "HIGH" | "CRITICAL")}>
                <SelectTrigger className="w-full">
                  <SelectValue placeholder="Select severity" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="NORMAL">NORMAL</SelectItem>
                  <SelectItem value="MEDIUM">MEDIUM</SelectItem>
                  <SelectItem value="HIGH">HIGH</SelectItem>
                  <SelectItem value="CRITICAL">CRITICAL</SelectItem>
                </SelectContent>
              </Select>
            </div>
          </div>
          <DialogFooter>
            <Button
              disabled={submittingSabotage || user?.role !== "admin" || !targetAlertId.trim()}
              onClick={() => {
                if (user?.role !== "admin") {
                  return
                }

                void (async () => {
                  setSubmittingSabotage(true)
                  try {
                    const injectedEvent = await postJson<TelemetryEvent>("/ingest/manual-anomaly", {
                      severity: targetSeverity,
                      sabotage: true,
                      target_alert_id: targetAlertId.trim(),
                    })
                    appendEvent(injectedEvent)
                    toast.success("Sabotage injected", {
                      description: injectedEvent.event_id,
                    })
                    setSabotageOpen(false)
                    setTargetAlertId("")
                  } catch (error) {
                    toast.error(error instanceof Error ? error.message : "Sabotage injection failed")
                  } finally {
                    setSubmittingSabotage(false)
                  }
                })()
              }}
            >
              {submittingSabotage ? "Injecting..." : "Inject sabotage"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </Card>
  )
}
