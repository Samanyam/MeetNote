import { Badge } from "@/components/ui/badge";
import type { MeetingStatus } from "@/types";

const config: Record<MeetingStatus, { label: string; variant: any }> = {
  scheduled: { label: "Scheduled", variant: "secondary" },
  joining: { label: "Joining...", variant: "warning" },
  active: { label: "Live", variant: "success" },
  processing: { label: "Processing", variant: "warning" },
  completed: { label: "Completed", variant: "default" },
  failed: { label: "Failed", variant: "destructive" },
};

export function StatusBadge({ status }: { status: MeetingStatus }) {
  const c = config[status] ?? config.scheduled;
  return (
    <Badge variant={c.variant} className="gap-1.5">
      {status === "active" && <span className="h-2 w-2 animate-pulse-dot rounded-full bg-white" />}
      {c.label}
    </Badge>
  );
}
