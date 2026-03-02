import { Fragment, type ComponentType, useEffect, useMemo, useRef, useState } from "react"
import { CircleMarker, MapContainer, Polyline, Popup, TileLayer } from "react-leaflet"

import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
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

const MapContainerView = MapContainer as unknown as ComponentType<Record<string, unknown>>
const TileLayerView = TileLayer as unknown as ComponentType<Record<string, unknown>>
const PolylineView = Polyline as unknown as ComponentType<Record<string, unknown>>
const CircleMarkerView = CircleMarker as unknown as ComponentType<Record<string, unknown>>
const PopupView = Popup as unknown as ComponentType<Record<string, unknown>>

function severityColor(severity: string): string {
  if (severity === "CRITICAL") {
    return "#ef4444"
  }
  if (severity === "MEDIUM" || severity === "HIGH") {
    return "#f59e0b"
  }
  return "#22c55e"
}

export function MapPage() {
  const TABLE_PAGE_SIZE = 10
  const { filteredEvents } = useTelemetry()
  const [currentPage, setCurrentPage] = useState(1)
  const [mapInstance, setMapInstance] = useState<any>(null)
  const mapShellRef = useRef<HTMLDivElement | null>(null)

  const shipmentTracks = useMemo(() => {
    const grouped = new Map<string, typeof filteredEvents>()
    for (const event of filteredEvents) {
      const existing = grouped.get(event.shipment_id)
      if (existing) {
        existing.push(event)
      } else {
        grouped.set(event.shipment_id, [event])
      }
    }

    return Array.from(grouped.entries()).map(([shipmentId, events]) => {
      const latest = events[events.length - 1]
      const path = events.map((event) => [event.latitude, event.longitude] as [number, number])
      const fallbackPath: [number, number][] = [
        [latest.source_latitude, latest.source_longitude],
        [latest.destination_latitude, latest.destination_longitude],
      ]

      return {
        shipmentId,
        latest,
        events,
        path: path.length > 1 ? path : fallbackPath,
      }
    })
  }, [filteredEvents])

  const anomalyCount = useMemo(
    () => filteredEvents.filter((event) => isAnomaly(event.severity)).length,
    [filteredEvents],
  )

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

  const allCoordinates = useMemo<[number, number][]>(() => {
    const coords: [number, number][] = []
    for (const track of shipmentTracks) {
      coords.push([track.latest.source_latitude, track.latest.source_longitude])
      coords.push([track.latest.destination_latitude, track.latest.destination_longitude])
      for (const event of track.events) {
        coords.push([event.latitude, event.longitude])
      }
    }
    return coords
  }, [shipmentTracks])

  const fitAllToView = () => {
    if (!mapInstance || allCoordinates.length === 0) {
      return
    }
    mapInstance.fitBounds(allCoordinates, { padding: [24, 24] })
  }

  const resetView = () => {
    if (!mapInstance) {
      return
    }
    mapInstance.setView([20.5937, 78.9629], 5)
  }

  const toggleFullscreen = async () => {
    const shell = mapShellRef.current
    if (!shell) {
      return
    }
    if (document.fullscreenElement === shell) {
      await document.exitFullscreen()
      return
    }
    await shell.requestFullscreen()
  }

  return (
    <div className="grid gap-3">
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center justify-between gap-2">
            <span>Map</span>
            <Badge variant="outline">{shipmentTracks.length} shipments · {anomalyCount} anomalies</Badge>
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="mb-2 flex flex-wrap items-center gap-2 text-xs">
            <Badge className="bg-slate-100 text-slate-900 dark:bg-slate-500/20 dark:text-slate-300">Grey = Source</Badge>
            <Badge className="bg-blue-100 text-blue-900 dark:bg-blue-500/20 dark:text-blue-300">Blue = Destination</Badge>
            <Badge className="bg-green-100 text-green-900 dark:bg-green-500/20 dark:text-green-300">Green = Normal</Badge>
            <Badge className="bg-orange-100 text-orange-900 dark:bg-orange-500/20 dark:text-orange-300">Orange = Medium/High</Badge>
            <Badge className="bg-red-100 text-red-900 dark:bg-red-500/20 dark:text-red-300">Red = Critical</Badge>
          </div>
          <div ref={mapShellRef} className="relative h-[420px] overflow-hidden rounded-lg border">
            <div className="absolute right-2 top-2 z-[1000] flex flex-col gap-1">
              <Button size="sm" variant="secondary" onClick={() => void toggleFullscreen()}>
                Fullscreen
              </Button>
              <Button size="sm" variant="secondary" onClick={fitAllToView}>
                Fit to View
              </Button>
              <Button size="sm" variant="secondary" onClick={resetView}>
                Reset View
              </Button>
            </div>
            <MapContainerView
              whenCreated={(map: any) => setMapInstance(map)}
              center={[20.5937, 78.9629] as [number, number]}
              zoom={5}
              className="h-full w-full"
            >
              <TileLayerView
                attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
                url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
              />

              {shipmentTracks.map((track) => {
                const liveColor = severityColor(track.latest.severity)
                const traversedPoints = track.events
                const sourcePoint: [number, number] = [
                  track.latest.source_latitude,
                  track.latest.source_longitude,
                ]
                const traversedSegments = traversedPoints
                  .map((event, index) => ({
                    from:
                      index === 0
                        ? sourcePoint
                        : ([traversedPoints[index - 1].latitude, traversedPoints[index - 1].longitude] as [number, number]),
                    to: [event.latitude, event.longitude] as [number, number],
                    severity: event.severity,
                    key: index === 0
                      ? `${track.shipmentId}-source-${event.event_id}`
                      : `${track.shipmentId}-${traversedPoints[index - 1].event_id}-${event.event_id}`,
                  }))

                return (
                  <Fragment key={track.shipmentId}>
                    {traversedSegments.map((segment) => {
                      const segmentColor = severityColor(segment.severity)
                      return (
                        <PolylineView
                          key={segment.key}
                          positions={[
                            segment.from,
                            segment.to,
                          ]}
                          pathOptions={{ color: segmentColor, weight: 3, opacity: 0.8 }}
                        />
                      )
                    })}

                    {traversedPoints.map((event) => {
                      const pointColor = severityColor(event.severity)
                      return (
                        <CircleMarkerView
                          key={`${track.shipmentId}-${event.event_id}`}
                          center={[event.latitude, event.longitude]}
                          radius={4}
                          pathOptions={{
                            color: pointColor,
                            fillColor: pointColor,
                            fillOpacity: 0.55,
                            weight: 1,
                          }}
                        />
                      )
                    })}

                    <CircleMarkerView
                      center={[track.latest.source_latitude, track.latest.source_longitude]}
                      radius={7}
                      pathOptions={{ color: "#6b7280", fillColor: "#6b7280", fillOpacity: 0.95, weight: 2 }}
                    >
                      <PopupView>
                        <div className="space-y-1 text-xs">
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-semibold">{track.shipmentId}</span>
                            <Badge variant="outline">Source</Badge>
                          </div>
                          <div><span className="font-medium">City:</span> {track.latest.source_city}</div>
                          <div><span className="font-medium">Route:</span> {track.latest.route_name}</div>
                        </div>
                      </PopupView>
                    </CircleMarkerView>

                    <CircleMarkerView
                      center={[track.latest.destination_latitude, track.latest.destination_longitude]}
                      radius={7}
                      pathOptions={{ color: "#2563eb", fillColor: "#2563eb", fillOpacity: 0.85, weight: 2 }}
                    >
                      <PopupView>
                        <div className="space-y-1 text-xs">
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-semibold">{track.shipmentId}</span>
                            <Badge variant="outline">Destination</Badge>
                          </div>
                          <div><span className="font-medium">City:</span> {track.latest.destination_city}</div>
                          <div><span className="font-medium">Route:</span> {track.latest.route_name}</div>
                        </div>
                      </PopupView>
                    </CircleMarkerView>

                    <CircleMarkerView
                      center={[track.latest.latitude, track.latest.longitude]}
                      radius={8}
                      pathOptions={{
                        color: liveColor,
                        fillColor: liveColor,
                        fillOpacity: 0.95,
                        weight: 2,
                      }}
                    >
                      <PopupView>
                        <div className="space-y-1 text-xs">
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-semibold">{track.shipmentId}</span>
                            <Badge variant={severityBadgeVariant(track.latest.severity)}>{track.latest.severity}</Badge>
                          </div>
                          <div><span className="font-medium">Alert:</span> {track.latest.event_id}</div>
                          <div><span className="font-medium">Time:</span> {new Date(track.latest.timestamp).toLocaleString()}</div>
                          <div><span className="font-medium">Route:</span> {track.latest.route_name}</div>
                          <div className="break-all"><span className="font-medium">Hash:</span> {track.latest.payload_hash ?? "-"}</div>
                        </div>
                      </PopupView>
                    </CircleMarkerView>
                  </Fragment>
                )
              })}
            </MapContainerView>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader><CardTitle>Telemetry</CardTitle></CardHeader>
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Time</TableHead>
                <TableHead>Shipment</TableHead>
                <TableHead>Severity</TableHead>
                <TableHead>Lat</TableHead>
                <TableHead>Lon</TableHead>
                <TableHead>Speed</TableHead>
                <TableHead>Temp</TableHead>
                <TableHead>Fuel</TableHead>
                <TableHead>Hash</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {pagedRows.map((event) => (
                <TableRow key={event.event_id}>
                  <TableCell>{new Date(event.timestamp).toLocaleTimeString()}</TableCell>
                  <TableCell>{event.shipment_id}</TableCell>
                  <TableCell><Badge variant={severityBadgeVariant(event.severity)}>{event.severity}</Badge></TableCell>
                  <TableCell>{event.latitude.toFixed(4)}</TableCell>
                  <TableCell>{event.longitude.toFixed(4)}</TableCell>
                  <TableCell>{event.speed_kmh.toFixed(1)}</TableCell>
                  <TableCell>{event.temperature_c.toFixed(1)}</TableCell>
                  <TableCell>{event.fuel_level_pct.toFixed(1)}%</TableCell>
                  <TableCell className="max-w-[260px] truncate font-mono text-xs">{event.payload_hash ?? "-"}</TableCell>
                </TableRow>
              ))}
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
