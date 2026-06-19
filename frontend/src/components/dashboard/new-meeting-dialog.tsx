"use client";
import { useState } from "react";
import { Plus } from "lucide-react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { meetingsApi } from "@/lib/api";
import type { Platform } from "@/types";

export function NewMeetingDialog() {
  const [open, setOpen] = useState(false);
  const [title, setTitle] = useState("");
  const [url, setUrl] = useState("");
  const [platform, setPlatform] = useState<Platform>("zoom");
  const qc = useQueryClient();

  const mutation = useMutation({
    mutationFn: () => meetingsApi.create({ title, meeting_url: url, platform }),
    onSuccess: () => {
      toast.success("Meeting created. Bot is ready to join.");
      qc.invalidateQueries({ queryKey: ["meetings"] });
      setOpen(false);
      setTitle(""); setUrl("");
    },
    onError: () => toast.error("Failed to create meeting"),
  });

  return (
    <>
      <Button onClick={() => setOpen(true)} className="gap-2">
        <Plus className="h-4 w-4" /> New Meeting
      </Button>
      {open && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-sm p-4" onClick={() => setOpen(false)}>
          <div className="w-full max-w-md rounded-xl border bg-card p-6 shadow-xl" onClick={(e) => e.stopPropagation()}>
            <h2 className="text-lg font-semibold">Add a Meeting</h2>
            <p className="mt-1 text-sm text-muted-foreground">The AI Notetaker bot will join automatically.</p>
            <div className="mt-5 space-y-4">
              <div>
                <label className="text-sm font-medium">Title</label>
                <input value={title} onChange={(e) => setTitle(e.target.value)}
                  placeholder="Weekly Sync" className="mt-1 w-full rounded-lg border bg-background px-3 py-2 text-sm focus:ring-2 focus:ring-ring focus:outline-none" />
              </div>
              <div>
                <label className="text-sm font-medium">Platform</label>
                <select value={platform} onChange={(e) => setPlatform(e.target.value as Platform)}
                  className="mt-1 w-full rounded-lg border bg-background px-3 py-2 text-sm">
                  <option value="zoom">Zoom</option>
                  <option value="teams">Microsoft Teams</option>
                  <option value="google_meet">Google Meet</option>
                </select>
              </div>
              <div>
                <label className="text-sm font-medium">Meeting Link</label>
                <input value={url} onChange={(e) => setUrl(e.target.value)}
                  placeholder="https://zoom.us/j/..." className="mt-1 w-full rounded-lg border bg-background px-3 py-2 text-sm focus:ring-2 focus:ring-ring focus:outline-none" />
              </div>
            </div>
            <div className="mt-6 flex justify-end gap-2">
              <Button variant="ghost" onClick={() => setOpen(false)}>Cancel</Button>
              <Button onClick={() => mutation.mutate()} disabled={!url || mutation.isPending}>
                {mutation.isPending ? "Creating..." : "Create"}
              </Button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
