"use client";
import { motion } from "framer-motion";
import { Calendar, Users, ListChecks, CheckCircle2, MessageSquare, Target } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { formatDate } from "@/lib/utils";
import type { MoM } from "@/types";

const priorityVariant: Record<string, any> = { high: "destructive", medium: "warning", low: "secondary" };

function Section({ icon: Icon, title, children, delay }: any) {
  return (
    <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay }}>
      <Card>
        <CardContent className="p-6">
          <h3 className="mb-4 flex items-center gap-2 text-base font-semibold">
            <Icon className="h-5 w-5 text-primary" /> {title}
          </h3>
          {children}
        </CardContent>
      </Card>
    </motion.div>
  );
}

export function MoMViewer({ mom }: { mom: MoM }) {
  return (
    <div className="space-y-6">
      <motion.div initial={{ opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }}>
        <Card className="bg-gradient-to-br from-primary/5 to-primary/10 border-primary/20">
          <CardContent className="p-6">
            <h1 className="text-2xl font-bold">{mom.title}</h1>
            <div className="mt-3 flex flex-wrap items-center gap-4 text-sm text-muted-foreground">
              <span className="flex items-center gap-1.5"><Calendar className="h-4 w-4" /> {formatDate(mom.date)}</span>
              <span className="flex items-center gap-1.5"><Users className="h-4 w-4" /> {mom.participants?.length || 0} participants</span>
            </div>
            {mom.participants?.length > 0 && (
              <div className="mt-3 flex flex-wrap gap-2">
                {mom.participants.map((p, i) => <Badge key={i} variant="secondary">{p}</Badge>)}
              </div>
            )}
          </CardContent>
        </Card>
      </motion.div>

      {mom.summary && (
        <Section icon={MessageSquare} title="Executive Summary" delay={0.05}>
          <p className="text-sm leading-relaxed text-muted-foreground">{mom.summary}</p>
        </Section>
      )}

      {mom.agenda?.length > 0 && (
        <Section icon={Target} title="Agenda" delay={0.1}>
          <ul className="space-y-2">
            {mom.agenda.map((a, i) => <li key={i} className="flex gap-2 text-sm"><span className="text-primary">{i + 1}.</span> {a}</li>)}
          </ul>
        </Section>
      )}

      {mom.key_discussion_points?.length > 0 && (
        <Section icon={MessageSquare} title="Key Discussion Points" delay={0.15}>
          <div className="space-y-4">
            {mom.key_discussion_points.map((p, i) => (
              <div key={i} className="border-l-2 border-primary/30 pl-4">
                <h4 className="text-sm font-semibold">{p.topic}</h4>
                <p className="mt-1 text-sm text-muted-foreground">{p.details}</p>
              </div>
            ))}
          </div>
        </Section>
      )}

      {mom.decisions_made?.length > 0 && (
        <Section icon={CheckCircle2} title="Decisions Made" delay={0.2}>
          <ul className="space-y-2">
            {mom.decisions_made.map((d, i) => (
              <li key={i} className="flex gap-2 text-sm">
                <CheckCircle2 className="mt-0.5 h-4 w-4 flex-shrink-0 text-emerald-500" /> {d}
              </li>
            ))}
          </ul>
        </Section>
      )}

      {mom.action_items?.length > 0 && (
        <Section icon={ListChecks} title="Action Items" delay={0.25}>
          <div className="overflow-hidden rounded-lg border">
            <table className="w-full text-sm">
              <thead className="bg-muted/50">
                <tr className="text-left">
                  <th className="px-4 py-2.5 font-medium">Task</th>
                  <th className="px-4 py-2.5 font-medium">Owner</th>
                  <th className="px-4 py-2.5 font-medium">Deadline</th>
                  <th className="px-4 py-2.5 font-medium">Priority</th>
                </tr>
              </thead>
              <tbody>
                {mom.action_items.map((a, i) => (
                  <tr key={i} className="border-t">
                    <td className="px-4 py-2.5">{a.task}</td>
                    <td className="px-4 py-2.5">{a.owner || "TBD"}</td>
                    <td className="px-4 py-2.5 text-muted-foreground">{a.deadline || "TBD"}</td>
                    <td className="px-4 py-2.5">
                      <Badge variant={priorityVariant[a.priority] || "secondary"}>{a.priority || "medium"}</Badge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Section>
      )}
    </div>
  );
}
