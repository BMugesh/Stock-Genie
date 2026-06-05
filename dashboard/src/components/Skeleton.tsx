import React from 'react';

export const CardSkeleton: React.FC = () => (
  <div className="bg-white/5 border border-white/5 rounded-xl p-5 space-y-4 shadow-lg backdrop-blur-md relative overflow-hidden">
    <div className="absolute inset-0 -translate-x-full animate-[shimmer_2s_infinite] bg-gradient-to-r from-transparent via-white/5 to-transparent skew-x-12" />
    <div className="h-4 w-24 bg-white/10 rounded-full animate-pulse" />
    <div className="h-8 w-32 bg-white/10 rounded-full animate-pulse" />
    <div className="h-3 w-16 bg-white/10 rounded-full animate-pulse" />
  </div>
);

export const ChartSkeleton: React.FC = () => (
  <div className="bg-white/5 border border-white/5 rounded-xl p-4 h-[400px] flex items-center justify-center relative overflow-hidden backdrop-blur-md">
    <div className="absolute inset-0 -translate-x-full animate-[shimmer_2.5s_infinite] bg-gradient-to-r from-transparent via-white/5 to-transparent skew-x-12" />
    <div className="w-full h-full bg-white/5 rounded-lg border border-white/5 animate-pulse" />
  </div>
);

export const TableSkeleton: React.FC = () => (
  <div className="bg-white/5 border border-white/5 rounded-xl p-5 space-y-3 relative overflow-hidden backdrop-blur-md">
    <div className="absolute inset-0 -translate-x-full animate-[shimmer_2s_infinite] bg-gradient-to-r from-transparent via-white/5 to-transparent skew-x-12" />
    {Array.from({ length: 5 }).map((_, i) => (
      <div key={i} className="h-12 w-full bg-white/10 rounded-lg animate-pulse" />
    ))}
  </div>
);
