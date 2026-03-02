import { Link, Outlet, useLocation, useNavigate } from "react-router-dom"
import { LogOutIcon } from "lucide-react"

import { RoleSidebar } from "@/components/role-sidebar"
import { ThemeToggle } from "@/components/theme-toggle"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import {
  Breadcrumb,
  BreadcrumbItem,
  BreadcrumbLink,
  BreadcrumbList,
  BreadcrumbPage,
  BreadcrumbSeparator,
} from "@/components/ui/breadcrumb"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Separator } from "@/components/ui/separator"
import {
  SidebarInset,
  SidebarProvider,
  SidebarTrigger,
} from "@/components/ui/sidebar"
import { Spinner } from "@/components/ui/spinner"
import { useAuth, type UserRole } from "@/providers/auth-provider"
import { useTelemetry } from "@/providers/telemetry-provider"

function titleFromPath(pathname: string) {
  if (pathname.endsWith("/map")) return "Map"
  if (pathname.endsWith("/analytics")) return "Analytics"
  if (pathname.endsWith("/alerts")) return "Alerts"
  if (pathname.endsWith("/verify")) return "Verify"
  return "Overview"
}

export function DashboardLayout() {
  const location = useLocation()
  const navigate = useNavigate()
  const { user, logout, switchRole } = useAuth()
  const { backendReady, error } = useTelemetry()

  return (
    <SidebarProvider defaultOpen>
      <RoleSidebar />
      <SidebarInset>
        <header className="bg-card/60 sticky top-0 z-20 flex h-14 items-center gap-2 border-b px-3 backdrop-blur md:px-4">
          <SidebarTrigger />
          <Separator orientation="vertical" className="mr-1 h-4" />
          <Breadcrumb className="hidden sm:block">
            <BreadcrumbList>
              <BreadcrumbItem>
                <BreadcrumbLink asChild>
                  <Link to="/dashboard">Dashboard</Link>
                </BreadcrumbLink>
              </BreadcrumbItem>
              <BreadcrumbSeparator />
              <BreadcrumbItem>
                <BreadcrumbPage>{titleFromPath(location.pathname)}</BreadcrumbPage>
              </BreadcrumbItem>
            </BreadcrumbList>
          </Breadcrumb>

          <div className="ml-auto flex items-center gap-2">
            <BadgeLiveStatus ready={backendReady} />
            <Select
              value={user?.role ?? "auditor"}
              onValueChange={(role) => switchRole(role as UserRole)}
            >
              <SelectTrigger size="sm" className="w-[110px]">
                <SelectValue placeholder="Role" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="supplier">Supplier</SelectItem>
                <SelectItem value="admin">Admin</SelectItem>
                <SelectItem value="auditor">Auditor</SelectItem>
              </SelectContent>
            </Select>

            <ThemeToggle />
            <Button
              variant="outline"
              size="icon-sm"
              onClick={() => {
                logout()
                navigate("/login")
              }}
              aria-label="Logout"
            >
              <LogOutIcon />
            </Button>
          </div>
        </header>

        <div className="flex-1 p-3 md:p-4">
          {backendReady ? (
            <Outlet />
          ) : (
            <div className="grid min-h-[calc(100svh-8rem)] place-items-center p-4">
              <Card className="w-full max-w-sm">
                <CardHeader>
                  <CardTitle className="text-center">Connecting</CardTitle>
                </CardHeader>
                <CardContent className="text-muted-foreground flex items-center justify-center gap-2 text-sm">
                  <Spinner />
                  <span>{error ?? "Waiting for backend telemetry..."}</span>
                </CardContent>
              </Card>
            </div>
          )}
        </div>
      </SidebarInset>
    </SidebarProvider>
  )
}

function BadgeLiveStatus({ ready }: { ready: boolean }) {
  return (
    <span className="text-xs font-medium">
      {ready ? "ALL SHIPMENTS LIVE" : "CONNECTING"}
    </span>
  )
}
