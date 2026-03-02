import { Link, NavLink } from "react-router-dom"
import { MapIcon, RadarIcon, SearchCheckIcon, ShieldCheckIcon } from "lucide-react"
import { type ComponentType } from "react"

import {
  Sidebar,
  SidebarContent,
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarRail,
} from "@/components/ui/sidebar"

type RoleMenuItem = {
  to: string
  label: string
  icon: ComponentType<{ className?: string }>
}

const commonMenu: RoleMenuItem[] = [
  { to: "/dashboard", label: "Overview", icon: RadarIcon },
  { to: "/dashboard/map", label: "Map", icon: MapIcon },
  { to: "/dashboard/alerts", label: "Alerts", icon: ShieldCheckIcon },
  { to: "/dashboard/verify", label: "Verify", icon: SearchCheckIcon },
]

export function RoleSidebar() {
  return (
    <Sidebar variant="inset" collapsible="icon">
      <SidebarHeader>
        <Link
          to="/dashboard"
          className="flex items-center gap-2 rounded-lg border p-2 group-data-[collapsible=icon]:size-8 group-data-[collapsible=icon]:justify-center group-data-[collapsible=icon]:p-0"
        >
          <div className="bg-primary text-primary-foreground grid size-6 place-content-center rounded-md text-xs font-semibold bg-red-500 text-white">MU</div>
          <div className="min-w-0 flex-1 group-data-[collapsible=icon]:hidden">
            <div className="truncate text-sm font-semibold">Risk Monitor</div>
            <div className="text-muted-foreground truncate text-xs">Agentic AI x Algorand</div>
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
      <SidebarRail />
    </Sidebar>
  )
}
