import { type ComponentType, type ReactNode } from "react"
import { ActivityIcon, AlertTriangleIcon, DatabaseZapIcon, TrendingUpIcon } from "lucide-react"
import { Area, AreaChart, Bar, BarChart, CartesianGrid, XAxis } from "recharts"

import { Badge } from "@/components/ui/badge"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { ChartContainer, ChartTooltip, ChartTooltipContent, type ChartConfig } from "@/components/ui/chart"
import { Progress } from "@/components/ui/progress"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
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

export function OverviewPage() {
  const { filteredEvents, latest, avgScore, riskRate, source, loading } = useTelemetry()

  const miniSeries = filteredEvents.slice(-24).map((event) => ({
    tick: new Date(event.timestamp).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
    score: Number(event.anomaly_score.toFixed(1)),
    speed: Number(event.speed_kmh.toFixed(1)),
  }))

  const anomalies = filteredEvents.filter((event) => isAnomaly(event.severity)).length

  return (
    <div className="grid gap-3">
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard title="Stream" value={source.toUpperCase()} icon={DatabaseZapIcon} right={<Badge variant="outline">{loading ? "SYNC" : "LIVE"}</Badge>} />
        <MetricCard title="Avg score" value={`${avgScore.toFixed(1)}%`} icon={TrendingUpIcon} right={<Progress value={avgScore} className="w-20" />} />
        <MetricCard title="Risk rate" value={`${riskRate.toFixed(1)}%`} icon={AlertTriangleIcon} right={<Progress value={riskRate} className="w-20" />} />
        <MetricCard title="Events" value={String(filteredEvents.length)} icon={ActivityIcon} right={<Badge>{anomalies} anom</Badge>} />
      </div>

      <Tabs defaultValue="charts">
        <TabsList>
          <TabsTrigger value="charts">Charts</TabsTrigger>
          <TabsTrigger value="table">Table</TabsTrigger>
        </TabsList>

        <TabsContent value="charts" className="grid gap-3 lg:grid-cols-2">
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
        </TabsContent>

        <TabsContent value="table">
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
                  {filteredEvents.slice(-18).reverse().map((event) => (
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
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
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
