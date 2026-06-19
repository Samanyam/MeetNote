"use client";
import { useEffect, useRef } from "react";
import { motion, AnimatePresence } from "framer-motion";
import type { TranscriptEntry } from "@/types";

const speakerColors = ["text-blue-500", "text-violet-500", "text-emerald-500", "text-amber-500", "text-rose-500"];

function colorFor(id: string) {
  let hash = 0;
  for (let i = 0; i < id.length; i++) hash = id.charCodeAt(i) + ((hash << 5) - hash);
  return speakerColors[Math.abs(hash) % speakerColors.length];
}

export function TranscriptPanel({ transcript }: { transcript: TranscriptEntry[] }) {
  const endRef = useRef<HTMLDivElement>(null);
  useEffect(() => { endRef.current?.scrollIntoView({ behavior: "smooth" }); }, [transcript]);

  return (
    <div className="flex h-full flex-col">
      <div className="scrollbar-thin flex-1 space-y-4 overflow-y-auto pr-2">
        <AnimatePresence initial={false}>
          {transcript.map((entry, i) => (
            <motion.div key={i} initial={{ opacity: 0, x: -8 }} animate={{ opacity: 1, x: 0 }}
              className="flex gap-3">
              <div className="flex-shrink-0 pt-0.5">
                <div className={`text-sm font-semibold ${colorFor(entry.speaker_id)}`}>
                  {(entry.speaker_name || entry.speaker_id || "S").slice(0, 2).toUpperCase()}
                </div>
              </div>
              <div className="flex-1">
                <div className="flex items-baseline gap-2">
                  <span className={`text-sm font-medium ${colorFor(entry.speaker_id)}`}>
                    {entry.speaker_name || entry.speaker_id}
                  </span>
                  <span className="text-xs text-muted-foreground">
                    {Math.floor(entry.start_time / 60)}:{String(Math.floor(entry.start_time % 60)).padStart(2, "0")}
                  </span>
                </div>
                <p className="mt-0.5 text-sm leading-relaxed">{entry.text}</p>
              </div>
            </motion.div>
          ))}
        </AnimatePresence>
        {transcript.length === 0 && (
          <div className="flex h-full items-center justify-center text-sm text-muted-foreground">
            Waiting for speech...
          </div>
        )}
        <div ref={endRef} />
      </div>
    </div>
  );
}
