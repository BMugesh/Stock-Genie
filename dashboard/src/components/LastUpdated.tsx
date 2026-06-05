import React, { useEffect, useState } from 'react';
import { Clock } from 'lucide-react';
import { timeAgo } from '@/utils/format';

interface Props {
  timestamp?: number;
  source?: string;
}

const LastUpdated: React.FC<Props> = ({ timestamp, source }) => {
  const [agoStr, setAgoStr] = useState("");

  useEffect(() => {
    if (!timestamp) return;
    const updateTime = () => setAgoStr(timeAgo(timestamp));
    updateTime();
    // Refresh every minute
    const interval = setInterval(updateTime, 60000);
    return () => clearInterval(interval);
  }, [timestamp]);

  if (!timestamp) return null;

  return (
    <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-white/5 border border-white/5 backdrop-blur-sm text-xs font-medium text-zinc-400 group hover:border-white/10 hover:text-zinc-300 hover:bg-white/10 transition-all duration-300">
      <Clock className="h-3.5 w-3.5 text-indigo-400/70 group-hover:text-indigo-400 transition-colors" />
      <span>Updated {agoStr}</span>
      {source && (
        <>
          <span className="opacity-50 mx-0.5">•</span>
          <span className="text-zinc-500 group-hover:text-zinc-400 transition-colors">{source}</span>
        </>
      )}
    </div>
  );
};

export default React.memo(LastUpdated);
