import React from 'react';
import { WifiOff } from 'lucide-react';
import { useNetworkState } from '@/hooks/useNetworkState';
import { motion, AnimatePresence } from 'framer-motion';

export const OfflineBanner: React.FC = () => {
  const { isOnline } = useNetworkState();

  return (
    <AnimatePresence>
      {!isOnline && (
        <motion.div
          initial={{ y: -100, opacity: 0 }}
          animate={{ y: 0, opacity: 1 }}
          exit={{ y: -100, opacity: 0 }}
          transition={{ type: "spring", stiffness: 300, damping: 25 }}
          className="fixed top-6 left-1/2 -translate-x-1/2 z-50 px-4 min-w-[300px]"
        >
          <div className="flex items-center gap-3 bg-red-500/10 border border-red-500/20 backdrop-blur-xl px-5 py-3 rounded-full shadow-[0_10px_40px_rgba(239,68,68,0.2)]">
            <div className="bg-red-500/20 p-1.5 rounded-full">
              <WifiOff className="h-4 w-4 text-red-500" />
            </div>
            <p className="text-sm font-medium text-red-100/90 tracking-wide">
              Network disconnected. Working offline.
            </p>
          </div>
        </motion.div>
      )}
    </AnimatePresence>
  );
};
