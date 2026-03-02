import { Link, NavLink } from "react-router-dom"
import { CheckCircle2Icon, MapIcon, RadarIcon, SearchCheckIcon, ShieldCheckIcon, TruckIcon } from "lucide-react"
import { type ComponentType } from "react"

import { useAuth, type UserRole } from "@/providers/auth-provider"
import { Badge } from "@/components/ui/badge"
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarRail,
} from "@/components/ui/sidebar"
import { Separator } from "@/components/ui/separator"

type RoleMenuItem = {
  to: string
  label: string
  icon: ComponentType<{ className?: string }>
}

const commonMenu: RoleMenuItem[] = [
  { to: "/dashboard", label: "Overview", icon: RadarIcon },
  { to: "/dashboard/map", label: "Map", icon: MapIcon },
  { to: "/dashboard/analytics", label: "Analytics", icon: TruckIcon },
  { to: "/dashboard/alerts", label: "Alerts", icon: ShieldCheckIcon },
  { to: "/dashboard/verify", label: "Verify", icon: SearchCheckIcon },
]

const roleAccent: Record<UserRole, string> = {
  supplier: "secondary",
  admin: "destructive",
  auditor: "default",
}

export function RoleSidebar() {
  const { user } = useAuth()

  return (
    <Sidebar variant="inset" collapsible="icon">
      <SidebarHeader>
        <Link
          to="/dashboard"
          className="flex items-center gap-2 rounded-lg border p-2 group-data-[collapsible=icon]:size-8 group-data-[collapsible=icon]:justify-center group-data-[collapsible=icon]:p-0"
        >
          <div className="bg-primary text-primary-foreground grid size-6 place-content-center rounded-md text-xs font-semibold">SC</div>
          <div className="min-w-0 flex-1 group-data-[collapsible=icon]:hidden">
            <div className="truncate text-sm font-semibold">Risk Monitor</div>
            <div className="text-muted-foreground truncate text-xs">Algorand + AI</div>
          </div>
        </Link>
      </SidebarHeader>

      <SidebarContent>
        <SidebarGroup>
          <SidebarGroupLabel>Workspace</SidebarGroupLabel>
          <SidebarGroupContent>
            <SidebarMenu>
              {commonMenu.map((item) => (
                <SidebarMenuItem key={item.to}>
                  <SidebarMenuButton asChild tooltip={item.label}>
                    <NavLink to={item.to} end={item.to === "/dashboard"} className="min-w-0">
                      <item.icon />
                      <span>{item.label}</span>
                    </NavLink>
                  </SidebarMenuButton>
                </SidebarMenuItem>
              ))}
            </SidebarMenu>
          </SidebarGroupContent>
        </SidebarGroup>
      </SidebarContent>

      <SidebarFooter>
        <Separator />
        <div className="rounded-lg border p-2 text-xs group-data-[collapsible=icon]:hidden">
          <div className="mb-1 flex items-center justify-between">
            <span className="text-muted-foreground">Role</span>
            {user ? (
              <Badge variant={roleAccent[user.role] as "default" | "secondary" | "destructive"}>
                {user.role}
              </Badge>
            ) : null}
          </div>
          <div className="mt-1 flex items-center gap-1 text-green-600 dark:text-green-400">
            <CheckCircle2Icon className="size-3" /> Live
          </div>
        </div>
        <div className="hidden items-center justify-center rounded-md border p-1 group-data-[collapsible=icon]:flex">
          <CheckCircle2Icon className="size-4 text-green-600 dark:text-green-400" />
        </div>
      </SidebarFooter>
      <SidebarRail />
    </Sidebar>
  )
}
