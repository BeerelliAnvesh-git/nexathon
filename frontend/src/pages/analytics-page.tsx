import { useMemo } from "react"
import { Pie, PieChart, Cell, Bar, BarChart, XAxis, CartesianGrid } from "recharts"

import { Badge } from "@/components/ui/badge"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { ChartContainer, ChartTooltip, ChartTooltipContent, type ChartConfig } from "@/components/ui/chart"
import { Separator } from "@/components/ui/separator"
import { useTelemetry } from "@/providers/telemetry-provider"

const severityChartConfig = {
  value: { label: "Count", color: "var(--chart-4)" },
} satisfies ChartConfig

const impactChartConfig = {
  impact: { label: "Impact", color: "var(--chart-1)" },
} satisfies ChartConfig

export function AnalyticsPage() {
  const { filteredEvents, latest } = useTelemetry()

  const severityStats = useMemo(() => {
    const counts: Record<"LOW" | "MEDIUM" | "HIGH" | "CRITICAL", number> = {
      LOW: 0,
      MEDIUM: 0,
      HIGH: 0,
      CRITICAL: 0,
    }

    let sabotageAttempts = 0
    let onChainCount = 0
    let certifiedCritical = 0

    for (const item of filteredEvents) {
      counts[item.severity] += 1
      if (item.chain_tx_id) {
        onChainCount += 1
      }
      if (item.severity === "CRITICAL" && item.asset_id) {
        certifiedCritical += 1
      }
      if (item.anomaly_tags.some((tag) => tag === "sabotage" || tag.startsWith("sabotage_target:"))) {
        sabotageAttempts += 1
      }
    }

    return {
      counts,
      sabotageAttempts,
      onChainCount,
      certifiedCritical,
    }
  }, [filteredEvents])

  const severityData = useMemo(() => {
    const map = new Map<string, number>([
      ["LOW", 0],
      ["MEDIUM", 0],
      ["HIGH", 0],
      ["CRITICAL", 0],
    ])

    for (const item of filteredEvents) {
      map.set(item.severity, (map.get(item.severity) ?? 0) + 1)
    }

    return Array.from(map.entries()).map(([name, value], index) => ({
      name,
      value,
      fill: `var(--chart-${Math.min(index + 1, 5)})`,
    }))
  }, [filteredEvents])

  const shapData = useMemo(() => {
    if (!latest) {
      return []
    }
    return [
      { key: "temp", impact: Number((Math.abs(latest.temperature_c - 24) * 2.1).toFixed(2)) },
      { key: "shock", impact: Number((latest.shock_g * 15).toFixed(2)) },
      { key: "route", impact: Number((Math.abs(latest.progress_pct - 60) * 0.5).toFixed(2)) },
      { key: "speed", impact: Number((Math.abs(latest.speed_kmh - 55) * 0.45).toFixed(2)) },
      { key: "humidity", impact: Number((Math.abs(latest.humidity_pct - 45) * 0.26).toFixed(2)) },
    ]
      .sort((a, b) => b.impact - a.impact)
      .slice(0, 5)
  }, [latest])

  return (
    <div className="grid gap-3 lg:grid-cols-2">
      <Card className="lg:col-span-2">
        <CardHeader>
          <CardTitle>Anomaly Operations</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
          <Mini label="LOW" value={String(severityStats.counts.LOW)} />
          <Mini label="MEDIUM" value={String(severityStats.counts.MEDIUM)} />
          <Mini label="HIGH" value={String(severityStats.counts.HIGH)} />
          <Mini label="CRITICAL" value={String(severityStats.counts.CRITICAL)} />
          <Mini label="Sabotage attempts" value={String(severityStats.sabotageAttempts)} />
          <Mini label="On-chain logs" value={String(severityStats.onChainCount)} />
          <Mini label="Critical certified" value={String(severityStats.certifiedCritical)} />
          <Mini
            label="On-chain coverage"
            value={filteredEvents.length ? `${((severityStats.onChainCount / filteredEvents.length) * 100).toFixed(1)}%` : "0%"}
          />
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Severity Mix</CardTitle>
        </CardHeader>
        <CardContent>
          <ChartContainer config={severityChartConfig} className="h-[270px] w-full">
            <PieChart>
              <ChartTooltip content={<ChartTooltipContent />} />
              <Pie data={severityData} dataKey="value" nameKey="name" outerRadius={98}>
                {severityData.map((entry) => (
                  <Cell key={entry.name} fill={entry.fill} />
                ))}
              </Pie>
            </PieChart>
          </ChartContainer>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>SHAP Top Factors</CardTitle>
        </CardHeader>
        <CardContent>
          <ChartContainer config={impactChartConfig} className="h-[270px] w-full">
            <BarChart data={shapData} layout="vertical" margin={{ left: 8, right: 8 }}>
              <CartesianGrid horizontal={false} />
              <XAxis type="number" hide />
              <ChartTooltip content={<ChartTooltipContent />} />
              <Bar dataKey="impact" fill="var(--color-impact)" radius={6} />
            </BarChart>
          </ChartContainer>
        </CardContent>
      </Card>

      <Card className="lg:col-span-2">
        <CardHeader>
          <CardTitle className="flex items-center justify-between">
            <span>Current Snapshot</span>
            {latest ? <Badge>{latest.severity}</Badge> : <Badge variant="outline">N/A</Badge>}
          </CardTitle>
        </CardHeader>
        <CardContent className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
          <Mini label="Shipment" value={latest?.shipment_id ?? "-"} />
          <Mini label="Route" value={latest?.route_name ?? "-"} />
          <Mini label="Score" value={latest ? `${latest.anomaly_score.toFixed(1)}%` : "-"} />
          <Mini label="Tags" value={latest ? latest.anomaly_tags.join(", ") : "-"} />
          <Separator className="sm:col-span-2 lg:col-span-4" />
          <Mini label="Speed" value={latest ? `${latest.speed_kmh.toFixed(1)} km/h` : "-"} />
          <Mini label="Temp" value={latest ? `${latest.temperature_c.toFixed(1)} °C` : "-"} />
          <Mini label="Battery" value={latest ? `${latest.battery_pct.toFixed(1)}%` : "-"} />
          <Mini label="ETA" value={latest ? `${latest.eta_minutes}m` : "-"} />
        </CardContent>
      </Card>
    </div>
  )
}

function Mini({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border p-2">
      <div className="text-muted-foreground text-xs">{label}</div>
      <div className="truncate text-sm font-medium">{value}</div>
    </div>
  )
}
