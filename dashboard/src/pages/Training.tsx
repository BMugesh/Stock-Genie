import React, { useState } from "react";
import { Link } from "react-router-dom";
import { motion, AnimatePresence } from "framer-motion";
import { useQuery } from "@tanstack/react-query";
import {
  GraduationCap,
  Play,
  Loader2,
  CheckCircle2,
  XCircle,
  RefreshCw,
  AlertCircle,
  Sparkles,
  BarChart3,
  TrendingUp,
  TrendingDown,
  FlaskConical,
  ArrowRight,
} from "lucide-react";
import StockSelector from "@/components/StockSelector";
import { useStore } from "@/store/useStore";
import { useTrainingStatus } from "@/hooks/useTrainingStatus";
import { stockApi } from "@/services/api";

const Training: React.FC = () => {
  const { selectedSymbol, setError, errors } = useStore();
  const { trainingStatus: status, startTraining, activeTrainingSymbol } = useTrainingStatus();
  const [starting, setStarting] = useState(false);
  
  const isTrainingThisSymbol = status.status === "training" && activeTrainingSymbol === selectedSymbol;
  const isTrainingAnySymbol = status.status === "training" || activeTrainingSymbol !== null;
  const isCompleted = status.status === "completed";

  const error = errors["training"];

  const handleTrain = async () => {
    setStarting(true);
    setError("training", null);
    await startTraining(selectedSymbol);
    setStarting(false);
  };

  // Fetch metrics and backtest results once training completes
  const { data: metricsData } = useQuery({
    queryKey: ["metrics", selectedSymbol, status.status],
    queryFn: () => stockApi.getMetrics(selectedSymbol),
    enabled: isCompleted,
    staleTime: 0,
  });

  const { data: backtestData } = useQuery({
    queryKey: ["backtest-post-train", selectedSymbol, status.status],
    queryFn: () => stockApi.getBacktest(selectedSymbol, 180),
    enabled: isCompleted,
    staleTime: 0,
    retry: 1,
  });

  const statusConfig = {
    idle: {
      icon: <div className="h-3 w-3 rounded-full bg-muted-foreground" />,
      label: "Ready",
      sub: "Select a symbol and click Start Training",
      color: "text-muted-foreground",
    },
    training: {
      icon: <Loader2 className="h-4 w-4 text-primary animate-spin" />,
      label: "Training",
      sub: status.message ?? `Epoch ${status.epoch ?? "…"}/${status.total_epochs ?? "…"}`,
      color: "text-primary",
    },
    completed: {
      icon: <CheckCircle2 className="h-5 w-5 text-gain" />,
      label: "Completed",
      sub: `${selectedSymbol} model is ready for predictions`,
      color: "text-gain",
    },
    error: {
      icon: <XCircle className="h-5 w-5 text-loss" />,
      label: "Error",
      sub: status.message ?? "Training failed",
      color: "text-loss",
    },
  };

  const cfg = statusConfig[status.status];

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <GraduationCap className="h-6 w-6 text-primary" />
          <h1 className="text-2xl font-bold tracking-tight">Model Training</h1>
        </div>
        <StockSelector />
      </div>

      {/* Status Card */}
      <div className="bg-card border border-border rounded-lg p-6 space-y-5">
        {/* Status Row */}
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            {cfg.icon}
            <div>
              <p className={`font-semibold ${cfg.color}`}>{cfg.label}</p>
              <p className="text-xs text-muted-foreground mt-0.5">{cfg.sub}</p>
            </div>
          </div>

          <button
            id="start-training-btn"
            onClick={handleTrain}
            disabled={isTrainingAnySymbol || starting}
            className="flex items-center gap-2 px-4 py-2 rounded-md bg-primary text-primary-foreground font-medium text-sm hover:bg-primary/90 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {starting || isTrainingThisSymbol ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : status.status === "completed" && activeTrainingSymbol === selectedSymbol ? (
              <RefreshCw className="h-4 w-4" />
            ) : (
              <Play className="h-4 w-4" />
            )}
            {isTrainingThisSymbol
              ? "Training…"
              : isTrainingAnySymbol
              ? `Training ${activeTrainingSymbol}`
              : status.status === "completed" && activeTrainingSymbol === selectedSymbol
              ? "Retrain"
              : "Start Training"}
          </button>
        </div>

        {/* Progress Bar */}
        <AnimatePresence>
          {isTrainingThisSymbol && (
            <motion.div
              key="progress"
              initial={{ opacity: 0, height: 0 }}
              animate={{ opacity: 1, height: "auto" }}
              exit={{ opacity: 0, height: 0 }}
              className="space-y-2 overflow-hidden"
            >
              <div className="flex justify-between text-xs text-muted-foreground">
                <span>
                  {status.epoch && status.total_epochs
                    ? `Epoch ${status.epoch} / ${status.total_epochs}`
                    : status.message ?? "Preparing…"}
                </span>
                <span>{Math.round(status.progress)}%</span>
              </div>
              <div className="w-full h-2 bg-secondary rounded-full overflow-hidden">
                <motion.div
                  className="h-full bg-primary rounded-full"
                  initial={{ width: 0 }}
                  animate={{ width: `${status.progress}%` }}
                  transition={{ duration: 0.4, ease: "easeOut" }}
                />
              </div>
              {status.loss !== undefined && status.loss > 0 && (
                <p className="text-xs text-muted-foreground">
                  Current loss: <span className="font-mono text-primary">{status.loss.toFixed(6)}</span>
                </p>
              )}
            </motion.div>
          )}
        </AnimatePresence>

        {/* Inline API error */}
        {error && (
          <div className="flex items-start gap-2 p-3 rounded-md bg-loss/10 border border-loss/30">
            <AlertCircle className="h-4 w-4 text-loss mt-0.5 flex-shrink-0" />
            <p className="text-sm text-loss">{error}</p>
          </div>
        )}
      </div>

      {/* ── POST-TRAINING RESULTS ──────────────────────────────────────────── */}
      <AnimatePresence>
        {isCompleted && (
          <motion.div
            key="results"
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.4 }}
            className="space-y-4"
          >
            <h2 className="text-sm font-semibold text-muted-foreground uppercase tracking-wider">
              Training Results — {selectedSymbol}
            </h2>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {/* Metrics Card */}
              {metricsData && (
                <>
                  <div className="bg-card border border-border rounded-lg p-4 space-y-1">
                    <p className="text-xs text-muted-foreground">RMSE</p>
                    <p className="text-2xl font-mono font-bold">{metricsData.rmse.toFixed(4)}</p>
                    <p className="text-xs text-muted-foreground">Lower = more accurate</p>
                  </div>
                  <div className="bg-card border border-border rounded-lg p-4 space-y-1">
                    <p className="text-xs text-muted-foreground">MAE</p>
                    <p className="text-2xl font-mono font-bold">{metricsData.mae.toFixed(4)}</p>
                    <p className="text-xs text-muted-foreground">Avg absolute prediction error</p>
                  </div>
                  <div className="bg-card border border-border rounded-lg p-4 space-y-1">
                    <p className="text-xs text-muted-foreground">Directional Accuracy</p>
                    <p className={`text-2xl font-mono font-bold ${metricsData.directional_accuracy >= 0.55 ? "text-gain" : "text-loss"}`}>
                      {(metricsData.directional_accuracy * 100).toFixed(1)}%
                    </p>
                    <p className="text-xs text-muted-foreground">
                      {metricsData.directional_accuracy >= 0.5 ? "Above random baseline (50%)" : "Below baseline — retrain?"}
                    </p>
                  </div>
                </>
              )}
            </div>

            {/* Backtest result */}
            {backtestData && (
              <div className="bg-card border border-border rounded-lg p-5 space-y-3">
                <div className="flex items-center gap-2">
                  <FlaskConical className="h-4 w-4 text-primary" />
                  <h3 className="text-sm font-semibold">6-Month Paper Backtest</h3>
                  <span className="ml-auto text-xs text-muted-foreground italic">Simulated — not real returns</span>
                </div>
                <div className="grid grid-cols-3 gap-4">
                  <div>
                    <p className="text-xs text-muted-foreground mb-1">Simulated Return</p>
                    <div className="flex items-center gap-1">
                      {backtestData.cumulative_return >= 0
                        ? <TrendingUp className="h-4 w-4 text-gain" />
                        : <TrendingDown className="h-4 w-4 text-loss" />
                      }
                      <span className={`text-xl font-mono font-bold ${backtestData.cumulative_return >= 0 ? "text-gain" : "text-loss"}`}>
                        {backtestData.cumulative_return >= 0 ? "+" : ""}{(backtestData.cumulative_return * 100).toFixed(1)}%
                      </span>
                    </div>
                  </div>
                  <div>
                    <p className="text-xs text-muted-foreground mb-1">Win Rate</p>
                    <p className="text-xl font-mono font-bold">
                      {(backtestData.directional_accuracy * 100).toFixed(0)}%
                    </p>
                  </div>
                  <div>
                    <p className="text-xs text-muted-foreground mb-1">Days Tested</p>
                    <p className="text-xl font-mono font-bold">{backtestData.days_tested}</p>
                  </div>
                </div>
              </div>
            )}

            {/* Next Steps */}
            <div className="bg-card border border-border rounded-lg p-5 space-y-3">
              <h3 className="text-sm font-semibold">What's Next?</h3>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <Link
                  to="/predictions"
                  className="flex items-center gap-3 p-3 rounded-md border border-border hover:bg-secondary transition-colors group"
                >
                  <Sparkles className="h-5 w-5 text-primary" />
                  <div className="flex-1 min-w-0">
                    <p className="text-sm font-medium">View Predictions</p>
                    <p className="text-xs text-muted-foreground">See 7-day price forecast for {selectedSymbol}</p>
                  </div>
                  <ArrowRight className="h-4 w-4 text-muted-foreground group-hover:text-foreground transition-colors" />
                </Link>
                <Link
                  to="/metrics"
                  className="flex items-center gap-3 p-3 rounded-md border border-border hover:bg-secondary transition-colors group"
                >
                  <BarChart3 className="h-5 w-5 text-primary" />
                  <div className="flex-1 min-w-0">
                    <p className="text-sm font-medium">Model Metrics</p>
                    <p className="text-xs text-muted-foreground">Full performance breakdown for {selectedSymbol}</p>
                  </div>
                  <ArrowRight className="h-4 w-4 text-muted-foreground group-hover:text-foreground transition-colors" />
                </Link>
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* What happens during training — informational */}
      <div className="bg-card border border-border rounded-lg p-5 space-y-3">
        <h2 className="text-sm font-medium text-muted-foreground">
          Training Pipeline
        </h2>
        <ol className="space-y-2 text-sm text-muted-foreground list-none">
          {[
            ["1", "Fetch & cache historical OHLCV data (5 years)"],
            ["2", "Add technical indicators (SMA, EMA, RSI, MACD, BB…)"],
            ["3", "Build sliding-window sequences (window = 30 days)"],
            ["4", "Train Hybrid CNN-LSTM model with early stopping"],
            ["5", "Evaluate on held-out test set (RMSE, MAE, Dir. Acc.)"],
            ["6", "Save best checkpoint → available for predictions"],
          ].map(([step, desc]) => (
            <li key={step} className="flex items-start gap-3">
              <span className="mt-0.5 flex-shrink-0 w-5 h-5 rounded-full bg-primary/10 text-primary text-xs flex items-center justify-center font-semibold">
                {step}
              </span>
              <span>{desc}</span>
            </li>
          ))}
        </ol>
      </div>

      {/* Training Logs */}
      {status.logs && status.logs.length > 0 && (
        <div className="bg-card border border-border rounded-lg overflow-hidden">
          <div className="px-4 py-3 border-b border-border">
            <h2 className="text-sm font-medium text-muted-foreground">
              Training Logs
            </h2>
          </div>
          <div className="max-h-72 overflow-y-auto p-2 font-mono text-xs">
            {status.logs.map((log, i) => (
              <div
                key={i}
                className="flex items-center gap-4 px-2 py-1 hover:bg-secondary/50 rounded"
              >
                <span className="text-muted-foreground w-20">
                  Epoch {log.epoch}
                </span>
                <span className="text-foreground">
                  Loss:{" "}
                  <span className="text-primary">{log.loss.toFixed(6)}</span>
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};

export default Training;
