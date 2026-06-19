"use client";
import Link from "next/link";
import { Mic, LayoutDashboard } from "lucide-react";
import { ThemeToggle } from "@/components/theme-toggle";

export function Navbar() {
  return (
    <header className="sticky top-0 z-40 border-b bg-background/80 backdrop-blur-md">
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-6">
        <Link href="/" className="flex items-center gap-2">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-primary text-primary-foreground">
            <Mic className="h-5 w-5" />
          </div>
          <span className="text-lg font-bold tracking-tight">MeetNote</span>
        </Link>
        <nav className="flex items-center gap-2">
          <Link href="/" className="flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium text-muted-foreground hover:bg-accent hover:text-foreground">
            <LayoutDashboard className="h-4 w-4" /> Dashboard
          </Link>
          <ThemeToggle />
        </nav>
      </div>
    </header>
  );
}
