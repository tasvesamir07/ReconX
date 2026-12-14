"use client";

import { useEffect, useRef, useState } from "react";
import { API_BASE_URL } from "./api-client";
import type { ScanEvent } from "@/types";

export type ScanStreamStatus = "connecting" | "live" | "fallback";

interface UseScanEventStreamOptions {
  enabled: boolean;
  onEvent: (event: ScanEvent) => void;
  onDone?: () => void;
}

/**
 * Subscribes to the backend SSE telemetry stream for a scan.
 *
 * Returns `fallback` when EventSource is unavailable or repeatedly fails, so
 * callers can degrade to interval polling without losing live updates.
 */
export function useScanEventStream(
  scanId: string,
  { enabled, onEvent, onDone }: UseScanEventStreamOptions
): ScanStreamStatus {
  const onEventRef = useRef(onEvent);
  const onDoneRef = useRef(onDone);
  onEventRef.current = onEvent;
  onDoneRef.current = onDone;

  const [status, setStatus] = useState<ScanStreamStatus>("connecting");

  useEffect(() => {
    if (!enabled || typeof window === "undefined" || typeof EventSource === "undefined") {
      setStatus("fallback");
      return;
    }

    let closed = false;
    let failures = 0;
    let source: EventSource | null = null;
    let retryTimer: ReturnType<typeof setTimeout> | null = null;

    const connect = () => {
      if (closed) return;
      setStatus("connecting");
      source = new EventSource(`${API_BASE_URL}/scans/${scanId}/events/stream`, {
        withCredentials: true,
      });

      source.onopen = () => {
        failures = 0;
        setStatus("live");
      };

      source.onmessage = (message) => {
        try {
          onEventRef.current(JSON.parse(message.data) as ScanEvent);
        } catch {
          // Ignore malformed frames; the next poll/refetch reconciles state.
        }
      };

      source.addEventListener("done", () => {
        closed = true;
        source?.close();
        onDoneRef.current?.();
      });

      source.onerror = () => {
        source?.close();
        if (closed) return;
        failures += 1;
        if (failures >= 3) {
          setStatus("fallback");
          return;
        }
        retryTimer = setTimeout(connect, 1500);
      };
    };

    connect();

    return () => {
      closed = true;
      if (retryTimer) clearTimeout(retryTimer);
      source?.close();
    };
  }, [scanId, enabled]);

  return status;
}
