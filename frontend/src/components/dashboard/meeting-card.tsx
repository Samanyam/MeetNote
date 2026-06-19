"use client";
import Link from "next/link";
import { motion } from "framer-motion";
import { Clock, Users, ArrowRight } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { StatusBadge } from "./status-badge";
import { PlatformIcon, platformLabels } from "./platform-icon";
import { formatDate } from "@/lib/utils";
import type { Meeting } from "@/types";

export function MeetingCard({ meeting, index }: { meeting: Meeting; index: number }) {
  const href = meeting.status === "completed" ? `/mom/${meeting.id}` : `/meeting/${meeting.id}`;
  return (
    <motion.div
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: index * 0.05, duration: 0.3 }}
    >
      <Link href={href}>
        <Card className="group cursor-pointer transition-all hover:border-primary/50 hover:shadow-md">
          <CardContent className="p-5">
            <div className="flex items-start justify-between">
              <div className="flex items-center gap-3">
                <PlatformIcon platform={meeting.platform} />
                <div>
                  <h3 className="font-semibold leading-tight line-clamp-1">{meeting.title}</h3>
                  <p className="text-xs text-muted-foreground">{platformLabels[meeting.platform]}</p>
                </div>
              </div>
              <StatusBadge status={meeting.status} />
            </div>
            <div className="mt-4 flex items-center gap-4 text-sm text-muted-foreground">
              <span className="flex items-center gap-1.5">
                <Clock className="h-3.5 w-3.5" />
                {formatDate(meeting.started_at || meeting.scheduled_at || meeting.created_at)}
              </span>
              <span className="flex items-center gap-1.5">
                <Users className="h-3.5 w-3.5" />
                {meeting.participants?.length || 0}
              </span>
            </div>
            <div className="mt-3 flex items-center gap-1 text-sm font-medium text-primary opacity-0 transition-opacity group-hover:opacity-100">
              {meeting.status === "completed" ? "View MoM" : "Open meeting"}
              <ArrowRight className="h-3.5 w-3.5" />
            </div>
          </CardContent>
        </Card>
      </Link>
    </motion.div>
  );
}
