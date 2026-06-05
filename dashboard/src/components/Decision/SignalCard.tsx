import React from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { TrendingUp, TrendingDown, Minus, ShieldAlert, Zap } from 'lucide-react';
import type { PredictionData } from '@/services/api';

interface Props {
  data: PredictionData | null;
  isLoading?: boolean;
}

export const SignalCard: React.FC<Props> = ({ data, isLoading }) => {
  if (isLoading) {
    return (
      <div className="bg-white/5 border border-white/5 rounded-xl p-5 w-full relative overflow-hidden backdrop-blur-md">
        <div className="absolute inset-0 -translate-x-full animate-[shimmer_2s_infinite] bg-gradient-to-r from-transparent via-white/5 to-transparent skew-x-12" />
        <div className="h-6 w-32 bg-white/10 rounded my-2" />
        <div className="h-4 w-48 bg-white/10 rounded mt-4" />
      </div>
    );
  }

  if (!data || !data.signal) return null;

  const { signal } = data;
  
  const iconMap = {
    BUY: <TrendingUp className="h-5 w-5 text-gain drop-shadow-[0_0_8px_rgba(16,185,129,0.5)]" />,
    SELL: <TrendingDown className="h-5 w-5 text-loss drop-shadow-[0_0_8px_rgba(239,68,68,0.5)]" />,
    HOLD: <Minus className="h-5 w-5 text-info drop-shadow-[0_0_8px_rgba(59,130,246,0.5)]" />
  };

  const bgMap = {
    gain: "bg-gain/10 border-gain/20 shadow-[0_4px_30px_rgba(16,185,129,0.15)]",
    loss: "bg-loss/10 border-loss/20 shadow-[0_4px_30px_rgba(239,68,68,0.15)]",
    info: "bg-info/10 border-info/20 shadow-[0_4px_30px_rgba(59,130,246,0.15)]",
  };

  const textMap = {
    gain: "text-gain",
    loss: "text-loss",
    info: "text-info",
  };

  const currentThemeBg = bgMap[signal.color_theme as keyof typeof bgMap] || bgMap.info;
  const currentThemeText = textMap[signal.color_theme as keyof typeof textMap] || textMap.info;

  return (
    <motion.div 
      initial={{ opacity: 0, scale: 0.95 }}
      animate={{ opacity: 1, scale: 1 }}
      className={`relative overflow-hidden rounded-xl border backdrop-blur-xl p-5 flex flex-col gap-3 transition-colors duration-500 ${currentThemeBg}`}
    >
      <div className="absolute -top-10 -right-10 w-32 h-32 bg-white/5 rounded-full blur-3xl" />
      
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Zap className="h-4 w-4 text-white/50" />
          <h3 className="text-xs font-semibold tracking-wider text-white/50 uppercase">
            AI Trading Signal
          </h3>
        </div>
        
        <div className="flex items-center gap-1.5 bg-white/5 px-2.5 py-1 rounded-full border border-white/10">
          <ShieldAlert className="h-3 w-3 text-white/60" />
          <span className="text-[10px] font-medium text-white/60 uppercase">Heuristic Model</span>
        </div>
      </div>

      <div className="flex items-center gap-4 mt-2">
        <div className="bg-white/10 p-3 rounded-full border border-white/5 shadow-inner">
          {iconMap[signal.action as keyof typeof iconMap] || iconMap.HOLD}
        </div>
        <div>
          <h2 className={`text-2xl font-bold tracking-tight ${currentThemeText}`}>
            {signal.action}
          </h2>
          <p className="text-sm font-medium text-white/70 leading-relaxed max-w-[280px]">
            {signal.reason}
          </p>
        </div>
      </div>
    </motion.div>
  );
};
