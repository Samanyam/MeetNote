"use client";
import { motion } from "framer-motion";
import { Lightbulb, CheckSquare, ListTodo } from "lucide-react";
import { Badge } from "@/components/ui/badge";

export function LiveSummary({ summary }: { summary: any }) {
  if (!summary) {
    return (
      <div className="flex h-full items-center justify-center text-center text-sm text-muted-foreground">
        AI summary will appear as the meeting progresses...
      </div>
    );
  }
  return (
    <div className="scrollbar-thin h-full space-y-5 overflow-y-auto pr-2">
      {summary.summary && (
        <div>
          <h4 className="mb-2 flex items-center gap-2 text-sm font-semibold">
            <Lightbulb className="h-4 w-4 text-amber-500" /> Discussion
          </h4>
          <p className="text-sm leading-relaxed text-muted-foreground">{summary.summary}</p>
        </div>
      )}
      {summary.decisions_made?.length > 0 && (
        <div>
          <h4 className="mb-2 flex items-center gap-2 text-sm font-semibold">
            <CheckSquare className="h-4 w-4 text-emerald-500" /> Decisions
          </h4>
          <ul className="space-y-1.5">
            {summary.decisions_made.map((d: string, i: number) => (
              <motion.li key={i} initial={{ opacity: 0 }} animate={{ opacity: 1 }}
                className="text-sm text-muted-foreground">• {d}</motion.li>
            ))}
          </ul>
        </div>
      )}
      {summary.action_items?.length > 0 && (
        <div>
          <h4 className="mb-2 flex items-center gap-2 text-sm font-semibold">
            <ListTodo className="h-4 w-4 text-blue-500" /> Action Items
          </h4>
          <div className="space-y-2">
            {summary.action_items.map((a: any, i: number) => (
              <motion.div key={i} initial={{ opacity: 0, y: 4 }} animate={{ opacity: 1, y: 0 }}
                className="rounded-lg border bg-muted/40 p-2.5">
                <p className="text-sm font-medium">{a.task}</p>
                <div className="mt-1 flex items-center gap-2 text-xs text-muted-foreground">
                  <Badge variant="outline">{a.owner || "TBD"}</Badge>
                  <span>{a.deadline || "TBD"}</span>
                </div>
              </motion.div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
