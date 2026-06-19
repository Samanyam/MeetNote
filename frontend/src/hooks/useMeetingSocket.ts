import { useEffect, useRef, useState, useCallback } from "react";
import type { TranscriptEntry } from "@/types";

const WS_URL = process.env.NEXT_PUBLIC_WS_URL || "ws://localhost:8000";

export function useMeetingSocket(meetingId: string | null) {
  const [transcript, setTranscript] = useState<TranscriptEntry[]>([]);
  const [summary, setSummary] = useState<any>(null);
  const [connected, setConnected] = useState(false);
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectRef = useRef<NodeJS.Timeout | null>(null);

  const connect = useCallback(() => {
    if (!meetingId) return;
    const ws = new WebSocket(`${WS_URL}/ws/meeting/${meetingId}`);
    wsRef.current = ws;

    ws.onopen = () => setConnected(true);
    ws.onclose = () => {
      setConnected(false);
      // auto-reconnect after 3s
      reconnectRef.current = setTimeout(connect, 3000);
    };
    ws.onmessage = (event) => {
      const msg = JSON.parse(event.data);
      if (msg.type === "transcript") {
        setTranscript((prev) => [...prev, msg.data]);
      } else if (msg.type === "summary_update") {
        setSummary(msg.data);
      }
    };
  }, [meetingId]);

  useEffect(() => {
    connect();
    return () => {
      if (reconnectRef.current) clearTimeout(reconnectRef.current);
      wsRef.current?.close();
    };
  }, [connect]);

  return { transcript, summary, connected, setTranscript };
}
