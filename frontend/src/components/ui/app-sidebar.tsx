import { Sidebar, SidebarContent, SidebarFooter, SidebarGroup, SidebarGroupContent, SidebarGroupLabel, SidebarHeader, SidebarMenu, SidebarMenuButton, SidebarMenuItem } from "@/components/ui/sidebar"
import Image from "next/image"
import { Bot, Calendar, CalendarDays, UserCircle, LogOut } from "lucide-react"
import { useAuth } from "@/context/AuthContext"
import { DiceAvatar } from "./dice-avatar"
import { ModeToggle } from "./mode-toggle"

interface AppSidebarProps {
  currentView: string;
  setCurrentView: (view: string) => void;
}

export function AppSidebar({ currentView, setCurrentView }: AppSidebarProps) {
  const { user, signOut } = useAuth();

  const items = [
    {
      title: "Assistant",
      url: "chat",
      icon: Bot,
    },
    {
      title: "Appointments",
      url: "dashboard",
      icon: Calendar,
    },
    {
      title: "Calendar",
      url: "calendar",
      icon: CalendarDays,
    },
    {
      title: "My Profile",
      url: "profile",
      icon: UserCircle,
    },
  ]

  return (
    <Sidebar variant="inset" collapsible="icon" className="border-r border-border/70">
      <SidebarHeader className="p-4 border-b bg-sidebar/70">
        <div className="flex items-center gap-3 font-bold text-lg text-primary">
          <Image src="/mediflow_bgrm.png" alt="MediFlow AI" width={42} height={42} className="h-10 w-10 shrink-0" priority />
          <span className="group-data-[collapsible=icon]:hidden leading-tight">MediFlow AI</span>
        </div>
      </SidebarHeader>
      <SidebarContent>
        <SidebarGroup>
          <SidebarGroupLabel>Menu</SidebarGroupLabel>
          <SidebarGroupContent>
            <SidebarMenu>
              {items.map((item) => (
                <SidebarMenuItem key={item.title}>
                  <SidebarMenuButton 
                    isActive={currentView === item.url}
                    onClick={() => setCurrentView(item.url)}
                    tooltip={item.title}
                  >
                    <item.icon />
                    <span>{item.title}</span>
                  </SidebarMenuButton>
                </SidebarMenuItem>
              ))}
            </SidebarMenu>
          </SidebarGroupContent>
        </SidebarGroup>
      </SidebarContent>
      <SidebarFooter className="border-t p-4 bg-sidebar/70">
        <div className="flex flex-col gap-4">
          <div className="flex items-center gap-3">
             <DiceAvatar seed={user?.email || "guest"} size={32} />
             <div className="flex flex-col group-data-[collapsible=icon]:hidden">
                <span className="text-sm font-medium truncate w-32">{user?.email?.split('@')[0]}</span>
                <span className="text-xs text-muted-foreground truncate w-32">{user?.email}</span>
             </div>
          </div>
          <div className="flex items-center justify-between group-data-[collapsible=icon]:hidden">
             <ModeToggle />
             <button onClick={() => signOut()} className="p-2 hover:bg-muted rounded-full text-muted-foreground hover:text-foreground transition-colors" title="Sign out">
                <LogOut className="h-4 w-4" />
             </button>
          </div>
        </div>
      </SidebarFooter>
    </Sidebar>
  )
}
