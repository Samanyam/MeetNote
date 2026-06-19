"use client";
import { useParams, useRouter } from "next/navigation";
import { useQuery, useMutation } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { PhoneOff, Radio, FileText, Wifi, WifiOff } from "lucide-react";
import { toast } from "sonner";
import { Navbar } from "@/components/dashboard/navbar";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { TranscriptPanel } from "@/components/meeting/transcript-panel";
import { LiveSummary } from "@/components/meeting/live-summary";
import { useMeetingSocket } from "@/hooks/useMeetingSocket";
import { meetingsApi } from "@/lib/api";
import type { Meeting } from "@/types";

export default function LiveMeetingPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { transcript, summary, connected } = useMeetingSocket(id);

  const { data: meeting } = useQuery<Meeting>({
    queryKey: ["meeting", id],
    queryFn: () => meetingsApi.get(id),
    refetchInterval: 5000,
  });

  const joinMutation = useMutation({
    mutationFn: () => meetingsApi.join(id),
    onSuccess: () => toast.success("AI Notetaker is joining the meeting"),
  });

  const endMutation = useMutation({
    mutationFn: () => meetingsApi.end(id, {}),
    onSuccess: () => {
      toast.success("Meeting ended. Generating Minutes of Meeting...");
      setTimeout(() => router.push(`/mom/${id}`), 1500);
    },
  });

  const isActive = meeting?.status === "active" || meeting?.status === "joining";

  return (
    <div className="min-h-screen bg-muted/30">
      <Navbar />
      <main className="mx-auto max-w-7xl px-6 py-6">
        <motion.div initial={{ opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }}
          className="flex items-center justify-between">
          <div>
            <div className="flex items-center gap-3">
              <h1 className="text-2xl font-bold">{meeting?.title || "Meeting"}</h1>
              {isActive && <Badge variant="success" className="gap-1.5">
                <span className="h-2 w-2 animate-pulse-dot rounded-full bg-white" /> Live
              </Badge>}
            </div>
            <div className="mt-1 flex items-center gap-2 text-sm text-muted-foreground">
              {connected ? <Wifi className="h-3.5 w-3.5 text-emerald-500" /> : <WifiOff className="h-3.5 w-3.5 text-amber-500" />}
              {connected ? "Connected" : "Reconnecting..."}
            </div>
          </div>
          <div className="flex gap-2">
            {meeting?.status === "scheduled" && (
              <Button onClick={() => joinMutation.mutate()} className="gap-2">
                <Radio className="h-4 w-4" /> Join with Bot
              </Button>
            )}
            {isActive && (
              <Button variant="destructive" onClick={() => endMutation.mutate()} className="gap-2">
                <PhoneOff className="h-4 w-4" /> End & Generate MoM
              </Button>
            )}
            {meeting?.status === "completed" && (
              <Button onClick={() => router.push(`/mom/${id}`)} className="gap-2">
                <FileText className="h-4 w-4" /> View MoM
              </Button>
            )}
          </div>
        </motion.div>

        <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-5">
          <Card className="lg:col-span-3 flex flex-col" style={{ height: "calc(100vh - 220px)" }}>
            <CardHeader className="border-b pb-3">
              <CardTitle className="flex items-center gap-2 text-base">
                <Radio className="h-4 w-4 text-primary" /> Live Transcription
              </CardTitle>
            </CardHeader>
            <CardContent className="flex-1 overflow-hidden pt-4">
              <TranscriptPanel transcript={transcript} />
            </CardContent>
          </Card>

          <Card className="lg:col-span-2 flex flex-col" style={{ height: "calc(100vh - 220px)" }}>
            <CardHeader className="border-b pb-3">
              <CardTitle className="flex items-center gap-2 text-base">
                <FileText className="h-4 w-4 text-primary" /> Live AI Summary
              </CardTitle>
            </CardHeader>
            <CardContent className="flex-1 overflow-hidden pt-4">
              <LiveSummary summary={summary} />
            </CardContent>
          </Card>
        </div>
      </main>
    </div>
  );
}
