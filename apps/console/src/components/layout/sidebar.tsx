"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";
import { useSidebarStore, useCommandPaletteStore } from "@/lib/store";
import {
  LayoutDashboard,
  Brain,
  Network,
  Video,
  Key,
  Shield,
  BarChart3,
  Settings,
  ArrowLeft,
  Search,
  HelpCircle,
  ChevronDown,
  ChevronRight,
  Download,
  Play,
} from "lucide-react";

interface NavItem {
  title: string;
  href: string;
  icon: React.ElementType;
  badge?: string;
}

// Setup submenu items
const setupItems: NavItem[] = [
  { title: "Install Backtrack", href: "/setup/install", icon: Download },
  { title: "Playground", href: "/playground", icon: Play },
];

const mainNavItems: NavItem[] = [
  { title: "Dashboard", href: "/dashboard", icon: LayoutDashboard },
  { title: "Memory Browser", href: "/memories", icon: Brain },
  { title: "Scene Graphs", href: "/scene-graphs", icon: Network },
  { title: "Video Timeline", href: "/videos", icon: Video },
  { title: "Analytics", href: "/analytics", icon: BarChart3 },
];

const settingsNavItems: NavItem[] = [
  { title: "API Keys", href: "/settings/api-keys", icon: Key },
  { title: "Compliance", href: "/settings/compliance", icon: Shield },
  { title: "Settings", href: "/settings", icon: Settings },
];

// Elegant Logo with gentle /.. ↔ Backtrack animation loop
function AnimatedLogo({ isCollapsed }: { isCollapsed: boolean }) {
  const [phase, setPhase] = React.useState<"typing" | "logo" | "fading-to-name" | "name" | "fading-to-logo">("typing");
  const [typedChars, setTypedChars] = React.useState(0);
  const logo = "/..";

  React.useEffect(() => {
    if (isCollapsed) {
      // Static logo when collapsed
      setPhase("logo");
      setTypedChars(logo.length);
      return;
    }

    // Animation loop for expanded state
    let timeout: NodeJS.Timeout;

    if (phase === "typing") {
      if (typedChars < logo.length) {
        timeout = setTimeout(() => setTypedChars(typedChars + 1), 120);
      } else {
        timeout = setTimeout(() => setPhase("logo"), 200);
      }
    } else if (phase === "logo") {
      timeout = setTimeout(() => setPhase("fading-to-name"), 3000);
    } else if (phase === "fading-to-name") {
      timeout = setTimeout(() => setPhase("name"), 400);
    } else if (phase === "name") {
      timeout = setTimeout(() => setPhase("fading-to-logo"), 3000);
    } else if (phase === "fading-to-logo") {
      timeout = setTimeout(() => {
        setTypedChars(0);
        setPhase("typing");
      }, 400);
    }

    return () => clearTimeout(timeout);
  }, [phase, typedChars, isCollapsed]);

  // Static logo when collapsed
  if (isCollapsed) {
    return (
      <span className="font-mono font-semibold text-xs text-foreground">
        /..
      </span>
    );
  }

  // Show logo during typing/logo phases
  const showLogo = phase === "typing" || phase === "logo" || phase === "fading-to-name";
  // Show name during name phase
  const showName = phase === "name" || phase === "fading-to-logo";

  // Fade transition
  const isFading = phase === "fading-to-name" || phase === "fading-to-logo";

  return (
    <div className="relative h-4 flex items-center overflow-hidden">
      {/* Logo /.. */}
      <span
        className={cn(
          "font-mono font-semibold text-xs text-foreground transition-opacity duration-400",
          showLogo ? "opacity-100" : "opacity-0",
          isFading && phase === "fading-to-name" && "opacity-0"
        )}
        style={{ position: showName ? "absolute" : "relative" }}
      >
        {logo.slice(0, typedChars)}
      </span>

      {/* Name "Backtrack" */}
      <span
        className={cn(
          "text-xs font-medium text-foreground transition-opacity duration-400",
          showName ? "opacity-100" : "opacity-0",
          isFading && phase === "fading-to-logo" && "opacity-0"
        )}
        style={{ position: showLogo && !isFading ? "absolute" : "relative" }}
      >
        Backtrack
      </span>
    </div>
  );
}

export function Sidebar() {
  const pathname = usePathname();
  const { isCollapsed, toggle } = useSidebarStore();
  const { open: openCommandPalette } = useCommandPaletteStore();
  const [setupOpen, setSetupOpen] = React.useState(true);

  return (
    <aside
      className={cn(
        "fixed left-0 top-0 z-30 h-screen border-r border-border/40 bg-background transition-all duration-200",
        isCollapsed ? "w-11" : "w-48"
      )}
    >
      {/* Header: Logo + Collapse */}
      <div className="flex h-11 items-center justify-between border-b border-border/40 px-2.5">
        <Link href="/dashboard" className="flex items-center">
          <AnimatedLogo isCollapsed={isCollapsed} />
        </Link>

        {/* Collapse toggle - clear left arrow */}
        {!isCollapsed && (
          <button
            onClick={toggle}
            className="flex h-5 w-5 items-center justify-center rounded hover:bg-muted/60 transition-colors"
            title="Collapse sidebar"
          >
            <ArrowLeft className="h-3 w-3 text-muted-foreground" />
          </button>
        )}
      </div>

      {/* Expand button when collapsed */}
      {isCollapsed && (
        <div className="px-2 py-2">
          <button
            onClick={toggle}
            className="flex h-6 w-6 items-center justify-center rounded hover:bg-muted/60 transition-colors mx-auto"
            title="Expand sidebar"
          >
            <ChevronRight className="h-3 w-3 text-muted-foreground" />
          </button>
        </div>
      )}

      {/* Compact Search */}
      {!isCollapsed && (
        <div className="px-2 py-1.5">
          <button
            onClick={openCommandPalette}
            className="flex w-full items-center gap-1.5 rounded border border-border/40 bg-muted/20 px-2 py-1 text-[11px] text-muted-foreground hover:bg-muted/40 transition-colors"
          >
            <Search className="h-2.5 w-2.5" />
            <span className="flex-1 text-left">Search...</span>
            <kbd className="text-[9px] bg-background/80 border border-border/40 px-1 rounded">⌘K</kbd>
          </button>
        </div>
      )}

      {/* Navigation */}
      <nav className="flex-1 overflow-y-auto px-1.5 py-1">
        {/* Setup Section (Collapsible) */}
        {!isCollapsed && (
          <div className="mb-1.5">
            <button
              onClick={() => setSetupOpen(!setupOpen)}
              className="flex w-full items-center gap-1 px-1.5 py-0.5 text-[9px] font-semibold uppercase tracking-wider text-muted-foreground/70 hover:text-muted-foreground transition-colors"
            >
              {setupOpen ? <ChevronDown className="h-2.5 w-2.5" /> : <ChevronRight className="h-2.5 w-2.5" />}
              Setup
            </button>
            {setupOpen && (
              <div className="mt-0.5 space-y-px pl-1">
                {setupItems.map((item) => (
                  <NavLink key={item.href} item={item} isCollapsed={false} pathname={pathname} compact />
                ))}
              </div>
            )}
          </div>
        )}

        {/* Activity Section */}
        {!isCollapsed && (
          <div className="px-1.5 py-0.5 text-[9px] font-semibold uppercase tracking-wider text-muted-foreground/70">
            Activity
          </div>
        )}

        <div className="space-y-px">
          {mainNavItems.map((item) => (
            <NavLink key={item.href} item={item} isCollapsed={isCollapsed} pathname={pathname} />
          ))}
        </div>

        <div className="my-1.5 mx-1.5 h-px bg-border/40" />

        {/* Admin Section */}
        {!isCollapsed && (
          <div className="px-1.5 py-0.5 text-[9px] font-semibold uppercase tracking-wider text-muted-foreground/70">
            Admin
          </div>
        )}

        <div className="space-y-px">
          {settingsNavItems.map((item) => (
            <NavLink key={item.href} item={item} isCollapsed={isCollapsed} pathname={pathname} />
          ))}
        </div>
      </nav>

      {/* Footer */}
      <div className="border-t border-border/40 px-1.5 py-1.5">
        {!isCollapsed && (
          <Link
            href="/help"
            className="flex items-center gap-1.5 rounded px-1.5 py-1 text-[11px] text-muted-foreground hover:bg-muted/40 hover:text-foreground transition-colors"
          >
            <HelpCircle className="h-2.5 w-2.5" />
            <span>Help & Support</span>
          </Link>
        )}
      </div>
    </aside>
  );
}

function NavLink({
  item,
  isCollapsed,
  pathname,
  compact = false,
}: {
  item: NavItem;
  isCollapsed: boolean;
  pathname: string;
  compact?: boolean;
}) {
  const isActive = pathname === item.href || pathname.startsWith(`${item.href}/`);

  return (
    <Link
      href={item.href}
      className={cn(
        "flex items-center gap-1.5 rounded px-1.5 transition-colors",
        compact ? "py-0.5 text-[11px]" : "py-1 text-[11px]",
        isActive
          ? "bg-primary/10 text-primary font-medium"
          : "text-muted-foreground hover:bg-muted/40 hover:text-foreground",
        isCollapsed && "justify-center px-0 py-1.5"
      )}
      title={isCollapsed ? item.title : undefined}
    >
      <item.icon className={cn("shrink-0", compact ? "h-2.5 w-2.5" : "h-3 w-3")} />
      {!isCollapsed && (
        <>
          <span className="flex-1 truncate">{item.title}</span>
          {item.badge && (
            <span className="text-[8px] font-medium text-muted-foreground bg-muted px-1 py-0.5 rounded">
              {item.badge}
            </span>
          )}
        </>
      )}
    </Link>
  );
}
