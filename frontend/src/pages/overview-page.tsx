import { type ComponentType, type ReactNode, useEffect, useMemo, useState } from "react"
import { ActivityIcon, AlertTriangleIcon, DatabaseZapIcon, TrendingUpIcon } from "lucide-react"
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Pie, PieChart, XAxis } from "recharts"

import { Badge } from "@/components/ui/badge"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { ChartContainer, ChartTooltip, ChartTooltipContent, type ChartConfig } from "@/components/ui/chart"
import { Progress } from "@/components/ui/progress"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { TablePagination } from "@/components/table-pagination"
import { useTelemetry } from "@/providers/telemetry-provider"
import { isAnomaly, severityBadgeVariant } from "@/types/telemetry"

const chartConfig = {
  score: {
    label: "Score",
    color: "var(--chart-2)",
  },
  speed: {
    label: "Speed",
    color: "var(--chart-3)",
  },
} satisfies ChartConfig

const severityChartConfig = {
  value: { label: "Count", color: "var(--chart-4)" },
} satisfies ChartConfig

const impactChartConfig = {
  impact: { label: "Impact", color: "var(--chart-1)" },
} satisfies ChartConfig

export function OverviewPage() {
  const TABLE_PAGE_SIZE = 10
  const { filteredEvents, latest, avgScore, riskRate, source, loading } = useTelemetry()
  const [currentPage, setCurrentPage] = useState(1)

  const miniSeries = useMemo(() => filteredEvents.slice(-24).map((event) => ({
    tick: new Date(event.timestamp).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
    score: Number(event.anomaly_score.toFixed(1)),
    speed: Number(event.speed_kmh.toFixed(1)),
  })), [filteredEvents])

  const anomalies = useMemo(
    () => filteredEvents.filter((event) => isAnomaly(event.severity)).length,
    [filteredEvents],
  )

  const severityData = useMemo(() => {
    const counts = new Map<string, number>([
      ["LOW", 0],
      ["MEDIUM", 0],
      ["HIGH", 0],
      ["CRITICAL", 0],
    ])

    for (const item of filteredEvents) {
      counts.set(item.severity, (counts.get(item.severity) ?? 0) + 1)
    }

    return Array.from(counts.entries()).map(([name, value], index) => ({
      name,
      value,
      fill: `var(--chart-${Math.min(index + 1, 5)})`,
    }))
  }, [filteredEvents])

  const impactData = useMemo(() => {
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

  const opsMetrics = useMemo(() => {
    let sabotageAttempts = 0
    let onChainCount = 0
    let certifiedCritical = 0

    for (const item of filteredEvents) {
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
      sabotageAttempts,
      onChainCount,
      certifiedCritical,
      onChainCoveragePct: filteredEvents.length ? (onChainCount / filteredEvents.length) * 100 : 0,
    }
  }, [filteredEvents])

  const tableRows = useMemo(() => [...filteredEvents].reverse(), [filteredEvents])
  const totalPages = Math.max(1, Math.ceil(tableRows.length / TABLE_PAGE_SIZE))

  useEffect(() => {
    if (currentPage > totalPages) {
      setCurrentPage(totalPages)
    }
  }, [currentPage, totalPages])

  const pagedRows = useMemo(() => {
    const start = (currentPage - 1) * TABLE_PAGE_SIZE
    return tableRows.slice(start, start + TABLE_PAGE_SIZE)
  }, [tableRows, currentPage])

  return (
    <div className="grid gap-3">
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard title="Stream" value={source.toUpperCase()} icon={DatabaseZapIcon} right={<Badge variant="outline">{loading ? "SYNC" : "LIVE"}</Badge>} />
        <MetricCard title="Avg score" value={`${avgScore.toFixed(1)}%`} icon={TrendingUpIcon} right={<Progress value={avgScore} className="w-20" />} />
        <MetricCard title="Risk rate" value={`${riskRate.toFixed(1)}%`} icon={AlertTriangleIcon} right={<Progress value={riskRate} className="w-20" />} />
        <MetricCard title="Events" value={String(filteredEvents.length)} icon={ActivityIcon} right={<Badge>{anomalies} anom</Badge>} />
      </div>

      <Card>
        <CardHeader><CardTitle>Operations Metrics</CardTitle></CardHeader>
        <CardContent className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
          <Mini label="LOW" value={String(severityData.find((item) => item.name === "LOW")?.value ?? 0)} />
          <Mini label="MEDIUM" value={String(severityData.find((item) => item.name === "MEDIUM")?.value ?? 0)} />
          <Mini label="HIGH" value={String(severityData.find((item) => item.name === "HIGH")?.value ?? 0)} />
          <Mini label="CRITICAL" value={String(severityData.find((item) => item.name === "CRITICAL")?.value ?? 0)} />
          <Mini label="Sabotage attempts" value={String(opsMetrics.sabotageAttempts)} />
          <Mini label="On-chain logs" value={String(opsMetrics.onChainCount)} />
          <Mini label="Critical certified" value={String(opsMetrics.certifiedCritical)} />
          <Mini label="On-chain coverage" value={`${opsMetrics.onChainCoveragePct.toFixed(1)}%`} />
        </CardContent>
      </Card>

      <div className="grid gap-3 lg:grid-cols-2">
        <Card>
          <CardHeader><CardTitle>Risk Trend</CardTitle></CardHeader>
          <CardContent>
            <ChartContainer config={chartConfig} className="h-[240px] w-full">
              <AreaChart data={miniSeries} margin={{ left: 0, right: 0 }}>
                <CartesianGrid vertical={false} />
                <XAxis dataKey="tick" tickMargin={8} minTickGap={18} />
                <ChartTooltip content={<ChartTooltipContent />} />
                <Area type="monotone" dataKey="score" stroke="var(--color-score)" fill="var(--color-score)" fillOpacity={0.22} />
              </AreaChart>
            </ChartContainer>
          </CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle>Speed Trend</CardTitle></CardHeader>
          <CardContent>
            <ChartContainer config={chartConfig} className="h-[240px] w-full">
              <BarChart data={miniSeries} margin={{ left: 0, right: 0 }}>
                <CartesianGrid vertical={false} />
                <XAxis dataKey="tick" tickMargin={8} minTickGap={18} />
                <ChartTooltip content={<ChartTooltipContent />} />
                <Bar dataKey="speed" fill="var(--color-speed)" radius={6} />
              </BarChart>
            </ChartContainer>
          </CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle>Severity Mix</CardTitle></CardHeader>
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
          <CardHeader><CardTitle>Top Risk Factors</CardTitle></CardHeader>
          <CardContent>
            <ChartContainer config={impactChartConfig} className="h-[270px] w-full">
              <BarChart data={impactData} layout="vertical" margin={{ left: 8, right: 8 }}>
                <CartesianGrid horizontal={false} />
                <XAxis type="number" hide />
                <ChartTooltip content={<ChartTooltipContent />} />
                <Bar dataKey="impact" fill="var(--color-impact)" radius={6} />
              </BarChart>
            </ChartContainer>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader><CardTitle>Live Feed</CardTitle></CardHeader>
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Time</TableHead>
                <TableHead>Severity</TableHead>
                <TableHead>Score</TableHead>
                <TableHead>Route</TableHead>
                <TableHead>ETA</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {pagedRows.map((event) => (
                <TableRow key={event.event_id}>
                  <TableCell>{new Date(event.timestamp).toLocaleTimeString()}</TableCell>
                  <TableCell><Badge variant={severityBadgeVariant(event.severity)}>{event.severity}</Badge></TableCell>
                  <TableCell>{event.anomaly_score.toFixed(1)}%</TableCell>
                  <TableCell>{event.route_name}</TableCell>
                  <TableCell>{event.eta_minutes}m</TableCell>
                </TableRow>
              ))}
              {!latest ? (
                <TableRow>
                  <TableCell colSpan={5} className="text-muted-foreground text-center">No data</TableCell>
                </TableRow>
              ) : null}
            </TableBody>
          </Table>
          <TablePagination
            totalItems={tableRows.length}
            pageSize={TABLE_PAGE_SIZE}
            currentPage={currentPage}
            onPageChange={setCurrentPage}
          />
        </CardContent>
      </Card>
    </div>
  )
}

function MetricCard({
  title,
  value,
  icon: Icon,
  right,
}: {
  title: string
  value: string
  icon: ComponentType<{ className?: string }>
  right: ReactNode
}) {
  return (
    <Card>
      <CardContent className="flex items-center justify-between pt-6">
        <div>
          <div className="text-muted-foreground text-xs">{title}</div>
          <div className="text-lg font-semibold">{value}</div>
        </div>
        <div className="flex items-center gap-2">
          {right}
          <Icon className="text-muted-foreground size-4" />
        </div>
      </CardContent>
    </Card>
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
