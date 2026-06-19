"use client";
import { useState } from "react";
import { FileDown, FileText, Mail, Slack, Share2 } from "lucide-react";
import { useMutation } from "@tanstack/react-query";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { momApi } from "@/lib/api";

export function ExportBar({ meetingId }: { meetingId: string }) {
  const [showShare, setShowShare] = useState(false);
  const [emails, setEmails] = useState("");
  const [slackChannel, setSlackChannel] = useState("");

  const shareMutation = useMutation({
    mutationFn: () =>
      momApi.share(meetingId, {
        emails: emails ? emails.split(",").map((e) => e.trim()) : undefined,
        slack_channel: slackChannel || undefined,
      }),
    onSuccess: () => {
      toast.success("Minutes of Meeting shared successfully");
      setShowShare(false);
    },
    onError: () => toast.error("Failed to share"),
  });

  return (
    <div className="flex flex-wrap items-center gap-2">
      <Button variant="outline" asChild>
        <a href={momApi.exportUrl(meetingId, "pdf")} target="_blank" rel="noopener noreferrer">
          <FileDown className="h-4 w-4" /> PDF
        </a>
      </Button>
      <Button variant="outline" asChild>
        <a href={momApi.exportUrl(meetingId, "docx")} target="_blank" rel="noopener noreferrer">
          <FileText className="h-4 w-4" /> DOCX
        </a>
      </Button>
      <Button onClick={() => setShowShare(true)} className="gap-2">
        <Share2 className="h-4 w-4" /> Share
      </Button>

      {showShare && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 backdrop-blur-sm" onClick={() => setShowShare(false)}>
          <div className="w-full max-w-md rounded-xl border bg-card p-6 shadow-xl" onClick={(e) => e.stopPropagation()}>
            <h2 className="text-lg font-semibold">Share Minutes of Meeting</h2>
            <div className="mt-5 space-y-4">
              <div>
                <label className="flex items-center gap-2 text-sm font-medium"><Mail className="h-4 w-4" /> Email recipients</label>
                <input value={emails} onChange={(e) => setEmails(e.target.value)}
                  placeholder="alice@co.com, bob@co.com"
                  className="mt-1 w-full rounded-lg border bg-background px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-ring" />
              </div>
              <div>
                <label className="flex items-center gap-2 text-sm font-medium"><Slack className="h-4 w-4" /> Slack channel</label>
                <input value={slackChannel} onChange={(e) => setSlackChannel(e.target.value)}
                  placeholder="#meetings"
                  className="mt-1 w-full rounded-lg border bg-background px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-ring" />
              </div>
            </div>
            <div className="mt-6 flex justify-end gap-2">
              <Button variant="ghost" onClick={() => setShowShare(false)}>Cancel</Button>
              <Button onClick={() => shareMutation.mutate()} disabled={shareMutation.isPending}>
                {shareMutation.isPending ? "Sending..." : "Send"}
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
