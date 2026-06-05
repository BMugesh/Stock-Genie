import React from "react";
import { Database, ShieldCheck } from "lucide-react";

export const DataSourceBadge: React.FC = () => {
  return (
    <div className="group relative inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-white/5 border border-white/10 backdrop-blur-md overflow-hidden hover:bg-white/10 transition-all duration-300">
      {/* Glow effect */}
      <div className="absolute inset-0 bg-gradient-to-r from-emerald-500/0 via-emerald-500/10 to-emerald-500/0 opacity-0 group-hover:opacity-100 transition-opacity duration-500" />
      
      <Database className="h-4 w-4 text-emerald-400 drop-shadow-[0_0_8px_rgba(52,211,153,0.5)]" />
      <span className="text-xs font-semibold tracking-wide text-zinc-300">
        Data verified via <span className="text-white drop-shadow-[0_0_5px_rgba(255,255,255,0.3)]">Yahoo Finance</span>
      </span>
      <ShieldCheck className="h-3.5 w-3.5 text-emerald-500/50 group-hover:text-emerald-400 transition-colors" />
    </div>
  );
};
