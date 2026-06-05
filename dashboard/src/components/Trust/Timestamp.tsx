import React, { useEffect, useState } from 'react';
import { Clock } from 'lucide-react';
import { formatDistanceToNow } from 'date-fns';

interface TimestampProps {
  date: string | number | Date;
  label?: string;
}

export const Timestamp: React.FC<TimestampProps> = ({ date, label = "Last updated" }) => {
  const [timeAgo, setTimeAgo] = useState("");

  useEffect(() => {
    const updateTime = () => {
      try {
        const d = new Date(date);
        setTimeAgo(formatDistanceToNow(d, { addSuffix: true }));
      } catch (e) {
        setTimeAgo("just now");
      }
    };

    updateTime();
    // Refresh every minute to keep the "x mins ago" accurate
    const interval = setInterval(updateTime, 60000);
    return () => clearInterval(interval);
  }, [date]);

  return (
    <div className="flex items-center gap-1.5 text-xs text-zinc-500 font-medium">
      <Clock className="h-3.5 w-3.5 text-zinc-400" />
      <span>{label} {timeAgo}</span>
    </div>
  );
};
