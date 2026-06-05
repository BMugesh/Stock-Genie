/**
 * TradingSignal Component
 * Displays buy/sell/hold signals with risk indicators
 */

import React, { useMemo } from "react";
import { AlertCircle, TrendingUp, TrendingDown, Pause } from "lucide-react";

export interface Signal {
  signal: "buy" | "sell" | "hold" | "neutral";
  confidence: number;
  strength: number;
  predicted_return: number;
  reason: string;
}

export interface RiskScore {
  volatility_risk: number;
  prediction_uncertainty: number;
  overall_risk: number;
  risk_level: "very_low" | "low" | "medium" | "high" | "very_high";
}

export interface TradingSignalData {
  symbol: string;
  signal: Signal;
  risk: RiskScore;
  quality: number;
  action: string;
  position_size: number;
  stop_loss_pct: number;
  take_profit_pct: number;
  timestamp: string;
}

export interface TradingSignalProps {
  data: TradingSignalData;
  size?: "sm" | "md" | "lg";
  showDetails?: boolean;
  onActionClick?: (action: string) => void;
}

/**
 * Signal Badge Component
 */
function SignalBadge({ signal, size = "md" }: { signal: string; size?: string }) {
  const baseClasses = "rounded-full font-bold text-white inline-flex items-center gap-2";

  const sizeClasses = {
    sm: "px-2 py-1 text-xs",
    md: "px-3 py-1.5 text-sm",
    lg: "px-4 py-2 text-base",
  }[size];

  const signalColors = {
    buy: "bg-green-500 hover:bg-green-600",
    sell: "bg-red-500 hover:bg-red-600",
    hold: "bg-yellow-500 hover:bg-yellow-600",
    neutral: "bg-gray-500 hover:bg-gray-600",
  };

  const signalIcons = {
    buy: <TrendingUp size={size === "lg" ? 20 : size === "md" ? 16 : 12} />,
    sell: <TrendingDown size={size === "lg" ? 20 : size === "md" ? 16 : 12} />,
    hold: <Pause size={size === "lg" ? 20 : size === "md" ? 16 : 12} />,
    neutral: <AlertCircle size={size === "lg" ? 20 : size === "md" ? 16 : 12} />,
  };

  const label = signal.charAt(0).toUpperCase() + signal.slice(1);

  return (
    <span className={`${baseClasses} ${sizeClasses} ${signalColors[signal as keyof typeof signalColors]}`}>
      {signalIcons[signal as keyof typeof signalIcons]}
      {label}
    </span>
  );
}

/**
 * Risk Indicator Component
 */
function RiskIndicator({ risk }: { risk: RiskScore }) {
  const riskColors = {
    very_low: "bg-gradient-to-r from-green-300 to-green-400",
    low: "bg-gradient-to-r from-green-400 to-blue-400",
    medium: "bg-gradient-to-r from-yellow-400 to-orange-400",
    high: "bg-gradient-to-r from-orange-400 to-red-400",
    very_high: "bg-gradient-to-r from-red-500 to-red-600",
  };

  const riskLabels = {
    very_low: "Very Low",
    low: "Low",
    medium: "Medium",
    high: "High",
    very_high: "Very High",
  };

  return (
    <div className="space-y-2">
      <div className="flex justify-between items-center">
        <span className="text-sm font-semibold text-gray-700">Risk Score</span>
        <span className="text-lg font-bold text-gray-900">{risk.overall_risk.toFixed(0)}%</span>
      </div>

      {/* Risk bar */}
      <div className="w-full h-3 bg-gray-200 rounded-full overflow-hidden">
        <div
          className={`h-full transition-all ${riskColors[risk.risk_level]}`}
          style={{ width: `${risk.overall_risk}%` }}
        />
      </div>

      {/* Risk level label */}
      <div className="flex justify-between items-center text-xs">
        <span className={`font-semibold px-2 py-1 rounded ${
          risk.risk_level === "very_high" ? "bg-red-100 text-red-800" :
          risk.risk_level === "high" ? "bg-orange-100 text-orange-800" :
          risk.risk_level === "medium" ? "bg-yellow-100 text-yellow-800" :
          risk.risk_level === "low" ? "bg-blue-100 text-blue-800" :
          "bg-green-100 text-green-800"
        }`}>
          {riskLabels[risk.risk_level]}
        </span>
        <span className="text-gray-600">
          Vol: {risk.volatility_risk.toFixed(0)}% | Uncert: {risk.prediction_uncertainty.toFixed(0)}%
        </span>
      </div>
    </div>
  );
}

/**
 * Quality Score Component
 */
function QualityScore({ quality }: { quality: number }) {
  const qualityPercent = quality * 100;
  const qualityColor =
    qualityPercent >= 75 ? "from-green-400 to-green-500" :
    qualityPercent >= 50 ? "from-yellow-400 to-yellow-500" :
    qualityPercent >= 25 ? "from-orange-400 to-orange-500" :
    "from-red-400 to-red-500";

  return (
    <div className="space-y-1">
      <div className="flex justify-between items-center">
        <span className="text-sm font-semibold text-gray-700">Signal Quality</span>
        <span className="text-sm font-bold text-gray-900">{qualityPercent.toFixed(0)}%</span>
      </div>
      <div className="w-full h-2 bg-gray-200 rounded-full overflow-hidden">
        <div
          className={`h-full bg-gradient-to-r ${qualityColor} transition-all`}
          style={{ width: `${qualityPercent}%` }}
        />
      </div>
    </div>
  );
}

/**
 * Main TradingSignal Component
 */
export function TradingSignal({
  data,
  size = "md",
  showDetails = true,
  onActionClick,
}: TradingSignalProps) {
  const signalType = data.signal.signal;
  const riskLevel = data.risk.risk_level;
  const returnsPercent = data.signal.predicted_return;
  const confidencePercent = (data.signal.confidence * 100).toFixed(0);

  const containerClasses = {
    sm: "p-3 rounded-lg",
    md: "p-4 rounded-lg",
    lg: "p-6 rounded-lg",
  }[size];

  const titleClasses = {
    sm: "text-sm",
    md: "text-base",
    lg: "text-lg",
  }[size];

  const borderColor = {
    buy: "border-l-4 border-green-500 bg-green-50",
    sell: "border-l-4 border-red-500 bg-red-50",
    hold: "border-l-4 border-yellow-500 bg-yellow-50",
    neutral: "border-l-4 border-gray-500 bg-gray-50",
  }[signalType];

  const confidenceColor = {
    very_low: "text-red-600",
    low: "text-orange-600",
    medium: "text-yellow-600",
    high: "text-blue-600",
    very_high: "text-green-600",
  }[riskLevel];

  return (
    <div className={`${containerClasses} ${borderColor} shadow-sm`}>
      {/* Header */}
      <div className="flex justify-between items-start mb-4">
        <div>
          <div className={`${titleClasses} font-bold text-gray-900 mb-1`}>
            {data.symbol} Trading Signal
          </div>
          <div className="text-xs text-gray-500">
            {new Date(data.timestamp).toLocaleString()}
          </div>
        </div>
        <SignalBadge signal={signalType} size={size} />
      </div>

      {/* Main metrics row */}
      <div className="grid grid-cols-3 gap-3 mb-4">
        {/* Expected Return */}
        <div className="bg-white p-2 rounded">
          <div className="text-xs text-gray-600 font-semibold">Expected Return</div>
          <div className={`text-lg font-bold ${returnsPercent > 0 ? "text-green-600" : "text-red-600"}`}>
            {returnsPercent > 0 ? "+" : ""}{returnsPercent.toFixed(2)}%
          </div>
        </div>

        {/* Confidence */}
        <div className="bg-white p-2 rounded">
          <div className="text-xs text-gray-600 font-semibold">Confidence</div>
          <div className={`text-lg font-bold ${confidenceColor}`}>
            {confidencePercent}%
          </div>
        </div>

        {/* Position Size */}
        <div className="bg-white p-2 rounded">
          <div className="text-xs text-gray-600 font-semibold">Position Size</div>
          <div className="text-lg font-bold text-blue-600">
            {(data.position_size * 100).toFixed(0)}%
          </div>
        </div>
      </div>

      {/* Risk Indicator */}
      <div className="mb-4 bg-white p-3 rounded">
        <RiskIndicator risk={data.risk} />
      </div>

      {/* Quality Score */}
      <div className="mb-4 bg-white p-3 rounded">
        <QualityScore quality={data.quality} />
      </div>

      {/* Details */}
      {showDetails && (
        <div className="bg-white p-3 rounded mb-4 space-y-2 text-sm">
          <div className="border-b pb-2">
            <div className="font-semibold text-gray-700 mb-1">Reasoning</div>
            <div className="text-gray-600">{data.signal.reason}</div>
          </div>

          <div className="grid grid-cols-2 gap-2">
            <div>
              <div className="font-semibold text-gray-700 text-xs">Stop Loss</div>
              <div className="text-red-600 font-bold">{data.stop_loss_pct.toFixed(2)}%</div>
            </div>
            <div>
              <div className="font-semibold text-gray-700 text-xs">Take Profit</div>
              <div className="text-green-600 font-bold">{data.take_profit_pct.toFixed(2)}%</div>
            </div>
          </div>

          <div>
            <div className="font-semibold text-gray-700 text-xs">Recommended Action</div>
            <div className="text-gray-900 font-bold">{data.action}</div>
          </div>
        </div>
      )}

      {/* Action button */}
      {onActionClick && (
        <button
          onClick={() => onActionClick(data.action)}
          className={`w-full py-2 px-4 rounded font-semibold text-white transition-colors ${
            signalType === "buy"
              ? "bg-green-500 hover:bg-green-600"
              : signalType === "sell"
              ? "bg-red-500 hover:bg-red-600"
              : "bg-gray-500 hover:bg-gray-600"
          }`}
        >
          Execute {data.action}
        </button>
      )}
    </div>
  );
}

/**
 * Compact Signal Display (for lists)
 */
export function CompactSignal({ data }: { data: TradingSignalData }) {
  return (
    <div className="flex items-center justify-between p-3 bg-white border rounded-lg hover:shadow-md transition-shadow">
      <div className="flex-1">
        <div className="font-bold text-gray-900">{data.symbol}</div>
        <div className="text-sm text-gray-600">{data.signal.reason}</div>
      </div>

      <div className="flex items-center gap-4">
        <div className="text-right">
          <div className="text-sm font-semibold text-gray-700">
            {data.signal.predicted_return > 0 ? "+" : ""}{data.signal.predicted_return.toFixed(2)}%
          </div>
          <div className="text-xs text-gray-500">{(data.signal.confidence * 100).toFixed(0)}% conf</div>
        </div>

        <div className="w-20">
          <div className="h-2 bg-gray-200 rounded-full overflow-hidden">
            <div
              className={`h-full ${
                data.risk.risk_level === "very_high"
                  ? "bg-red-600"
                  : data.risk.risk_level === "high"
                  ? "bg-red-400"
                  : data.risk.risk_level === "medium"
                  ? "bg-yellow-400"
                  : "bg-green-400"
              }`}
              style={{ width: `${data.risk.overall_risk}%` }}
            />
          </div>
          <div className="text-xs text-gray-600 mt-1 text-center">{data.risk.overall_risk.toFixed(0)}%</div>
        </div>

        <SignalBadge signal={data.signal.signal} size="sm" />
      </div>
    </div>
  );
}

export default TradingSignal;
