/**
 * useTrainingStatus (SSE)
 *
 * Connects to GET /training_stream?symbol=<activeTrainingSymbol> via EventSource
 * while training is active. Automatically recovers state across browser reloads.
 */

import { useEffect, useCallback } from "react";
import { useStore } from "@/store/useStore";
import { stockApi, normaliseTrainingStatus } from "@/services/api";
import { toast } from "sonner";

const API_BASE_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

export function useTrainingStatus() {
  const {
    activeTrainingSymbol,
    setActiveTrainingSymbol,
    trainingStatus,
    setTrainingStatus,
  } = useStore();

  const handleStatusUpdate = useCallback((symbol: string, rawStatus: { 
    status: string; 
    message: string;
    current_epoch?: number;
    total_epochs?: number;
    loss?: number;
  }) => {
    const status = normaliseTrainingStatus(rawStatus);
    setTrainingStatus(status);
    
    if (status.status === "completed") {
      toast.success(`Training completed for ${symbol}`);
      setActiveTrainingSymbol(null);
    } else if (status.status === "error") {
      toast.error(`Training error: ${status.message}`);
      setActiveTrainingSymbol(null);
    } else if (status.status === "idle" && rawStatus.status !== "Not started") {
      setActiveTrainingSymbol(null);
    }
  }, [setTrainingStatus, setActiveTrainingSymbol]);

  useEffect(() => {
    if (!activeTrainingSymbol) return;

    const sseUrl = `${API_BASE_URL}/training_stream?symbol=${activeTrainingSymbol}`;
    const eventSource = new EventSource(sseUrl);

    eventSource.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        // Pass the full structured object so normaliseTrainingStatus can read
        // current_epoch, total_epochs, loss from the new JSON backend format
        handleStatusUpdate(activeTrainingSymbol, {
          status: data.status,
          message: data.message || data.status,
          current_epoch: data.current_epoch,
          total_epochs: data.total_epochs,
          loss: data.loss,
        });

        // Disconnect on terminal state (new structured status values)
        if (data.status === "completed" || data.status === "failed") {
          eventSource.close();
        }
      } catch (err) {
        console.error("Failed to parse SSE event:", err);
      }
    };

    eventSource.onerror = (err) => {
      console.error("SSE connection error", err);
      // Wait a moment and then assume connection dropped
      toast.error("Lost connection to training stream");
      eventSource.close();
      
      // Let it try to restablish state manually via check later, or we can just drop it
      // if it truly failed. For now keep the state loading so they don't lose the bar,
      // but they can refresh.
    };

    return () => {
      eventSource.close();
    };
  }, [activeTrainingSymbol, handleStatusUpdate]);

  const startTraining = async (symbol: string) => {
    try {
      setActiveTrainingSymbol(symbol);
      setTrainingStatus({ status: "training", progress: 0, message: "Starting stream..." });
      // Call the endpoint to start training natively
      await stockApi.trainModel(symbol);
    } catch (e) {
      toast.error("Failed to start training");
      setActiveTrainingSymbol(null);
      setTrainingStatus({ status: "error", progress: 0, message: String(e) });
    }
  };

  return { trainingStatus, activeTrainingSymbol, startTraining };
}
