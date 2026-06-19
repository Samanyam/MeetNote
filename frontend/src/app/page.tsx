"use client";
import { useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { Calendar, CheckCircle2, Radio, Clock } from "lucide-react";
import { Navbar } from "@/components/dashboard/navbar";
import { MeetingCard } from "@/components/dashboard/meeting-card";
import { NewMeetingDialog } from "@/components/dashboard/new-meeting-dialog";
import { Card, CardContent } from "@/components/ui/card";
import { meetingsApi } from "@/lib/api";
import type { Meeting } from "@/types";

function StatCard({ icon: Icon, label, value, color }: any) {
  return (
    <Card>
      <CardContent className="flex items-center gap-4 p-5">
        <div className={`flex h-11 w-11 items-center justify-center rounded-lg ${color}`}>
          <Icon className="h-5 w-5 text-white" />
        </div>
        <div>
          <p className="text-2xl font-bold">{value}</p>
          <p className="text-xs text-muted-foreground">{label}</p>
        </div>
      </CardContent>
    </Card>
  );
}

export default function DashboardPage() {
  const { data: meetings = [], isLoading } = useQuery<Meeting[]>({
    queryKey: ["meetings"],
    queryFn: meetingsApi.list,
    refetchInterval: 10000,
  });

  const active = meetings.filter((m) => m.status === "active").length;
  const completed = meetings.filter((m) => m.status === "completed").length;
  const scheduled = meetings.filter((m) => m.status === "scheduled").length;

  return (
    <div className="min-h-screen bg-muted/30">
      <Navbar />
      <main className="mx-auto max-w-7xl px-6 py-8">
        <motion.div initial={{ opacity: 0, y: -10 }} animate={{ opacity: 1, y: 0 }}
          className="flex items-center justify-between">
          <div>
            <h1 className="text-3xl font-bold tracking-tight">Meetings</h1>
            <p className="mt-1 text-muted-foreground">Your AI-powered meeting assistant dashboard</p>
          </div>
          <NewMeetingDialog />
        </motion.div>

        <div className="mt-8 grid grid-cols-2 gap-4 lg:grid-cols-4">
          <StatCard icon={Radio} label="Live Now" value={active} color="bg-emerald-500" />
          <StatCard icon={Calendar} label="Scheduled" value={scheduled} color="bg-blue-500" />
          <StatCard icon={CheckCircle2} label="Completed" value={completed} color="bg-violet-500" />
          <StatCard icon={Clock} label="Total" value={meetings.length} color="bg-amber-500" />
        </div>

        <div className="mt-8">
          <h2 className="mb-4 text-lg font-semibold">All Meetings</h2>
          {isLoading ? (
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
              {[...Array(6)].map((_, i) => (
                <div key={i} className="h-36 animate-pulse rounded-xl bg-muted" />
              ))}
            </div>
          ) : meetings.length === 0 ? (
            <Card><CardContent className="py-16 text-center text-muted-foreground">
              No meetings yet. Create one to get started.
            </CardContent></Card>
          ) : (
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
              {meetings.map((m, i) => <MeetingCard key={m.id} meeting={m} index={i} />)}
            </div>
          )}
        </div>
      </main>
    </div>
  );
}
