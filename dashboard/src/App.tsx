import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { Toaster as Sonner } from "@/components/ui/sonner";
import { TooltipProvider } from "@/components/ui/tooltip";
import Layout from "@/components/Layout";
import Dashboard from "@/pages/Dashboard";
import Predictions from "@/pages/Predictions";
import Training from "@/pages/Training";
import Metrics from "@/pages/Metrics";
import NotFound from "@/pages/NotFound";

/**
 * QueryClient configuration
 *
 * - staleTime: 60 s — data is considered fresh for 1 min (matches our API cache TTL)
 * - gcTime: 5 min — unused cache entries are garbage-collected after 5 min
 * - retry: 1 — TanStack Query retries failed requests once before showing an error
 * - refetchOnWindowFocus: false — we manage our own refresh/polling strategy
 */
const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 60_000,
      gcTime: 5 * 60_000,
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

const App = () => (
  <QueryClientProvider client={queryClient}>
    <TooltipProvider>
      <Sonner />
      <BrowserRouter>
        <Routes>
          <Route element={<Layout />}>
            <Route path="/" element={<Dashboard />} />
            <Route path="/predictions" element={<Predictions />} />
            <Route path="/training" element={<Training />} />
            <Route path="/metrics" element={<Metrics />} />
          </Route>
          <Route path="*" element={<NotFound />} />
        </Routes>
      </BrowserRouter>
    </TooltipProvider>
  </QueryClientProvider>
);

export default App;
