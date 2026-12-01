"use client";

import { useEffect, useRef, useState } from "react";
import { useAuthStore } from "@/stores/auth-store";

export interface WsEventPayload {
  event_id: string;
  event_type: string;
  sequence?: number;
  payload: Record<string, unknown>;
}

function resolveWsBaseUrl(): string {
  const configured = process.env.NEXT_PUBLIC_WS_URL?.replace(/\/$/, "");
  if (configured && (configured.startsWith("ws://") || configured.startsWith("wss://"))) {
    return configured;
  }
  if (typeof window !== "undefined") {
    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    const path = configured?.startsWith("/") ? configured : "/ws/v1";
    return `${proto}//${window.location.host}${path}`;
  }
  return "ws://localhost:8000/ws/v1";
}

export function useErpWebSocket(
  channel: "kds" | "pos",
  outletId: number | null,
  onEvent: (evt: WsEventPayload) => void,
): { connected: boolean } {
  const accessToken = useAuthStore((s) => s.accessToken);
  const [connected, setConnected] = useState(false);
  const seenEventIds = useRef<Set<string>>(new Set());
  const onEventRef = useRef(onEvent);
  onEventRef.current = onEvent;

  useEffect(() => {
    if (!accessToken || !outletId) return;

    let active = true;
    let ws: WebSocket | null = null;
    let retryMs = 1000;
    let timer: ReturnType<typeof setTimeout> | null = null;
    const wsBase = resolveWsBaseUrl();

    const connect = () => {
      if (!active) return;
      const url = `${wsBase}/${channel}?token=${encodeURIComponent(accessToken)}&outlet_id=${outletId}`;
      ws = new WebSocket(url);

      ws.onopen = () => {
        retryMs = 1000;
        setConnected(true);
      };

      ws.onmessage = (msg) => {
        try {
          const data = JSON.parse(msg.data) as WsEventPayload;
          if (!data?.event_id) return;
          if (seenEventIds.current.has(data.event_id)) return;
          seenEventIds.current.add(data.event_id);
          if (seenEventIds.current.size > 500) {
            const first = seenEventIds.current.values().next().value;
            if (first) seenEventIds.current.delete(first);
          }
          onEventRef.current(data);
        } catch {
          // Ignore heartbeat / malformed frames
        }
      };

      ws.onclose = () => {
        setConnected(false);
        if (active) {
          timer = setTimeout(connect, retryMs);
          retryMs = Math.min(retryMs * 2, 15000);
        }
      };

      ws.onerror = () => {
        ws?.close();
      };
    };

    connect();

    return () => {
      active = false;
      if (timer) clearTimeout(timer);
      ws?.close();
      setConnected(false);
    };
  }, [accessToken, channel, outletId]);

  return { connected };
}
