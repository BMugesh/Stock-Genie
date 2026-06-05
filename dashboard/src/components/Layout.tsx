import React from 'react';
import { NavLink, Outlet } from 'react-router-dom';
import { BarChart3, Brain, GraduationCap, LayoutDashboard, Sparkles } from 'lucide-react';
import { OfflineBanner } from '@/components/ui/OfflineBanner';
import { DisclaimerBanner } from '@/components/ui/DisclaimerBanner';

const navItems = [
  { to: '/', icon: LayoutDashboard, label: 'Dashboard' },
  { to: '/predictions', icon: Sparkles, label: 'Predictions' },
  { to: '/training', icon: GraduationCap, label: 'Training' },
  { to: '/metrics', icon: BarChart3, label: 'Metrics' },
];

const Layout: React.FC = () => {
  return (
    <div className="min-h-screen flex flex-col">
      <OfflineBanner />
      <DisclaimerBanner />
      {/* Header */}
      <header className="border-b border-border bg-card/80 backdrop-blur-sm sticky top-0 z-50">
        <div className="container flex items-center justify-between h-14 px-4">
          <div className="flex items-center gap-2">
            <Brain className="h-6 w-6 text-primary" />
            <span className="font-semibold text-lg tracking-tight">StockGenie</span>
          </div>
          <nav className="flex items-center gap-1">
            {navItems.map(({ to, icon: Icon, label }) => (
              <NavLink
                key={to}
                to={to}
                end={to === '/'}
                className={({ isActive }) =>
                  `flex items-center gap-2 px-3 py-1.5 rounded-md text-sm font-medium transition-colors ${
                    isActive
                      ? 'bg-primary/10 text-primary'
                      : 'text-muted-foreground hover:text-foreground hover:bg-secondary'
                  }`
                }
              >
                <Icon className="h-4 w-4" />
                <span className="hidden sm:inline">{label}</span>
              </NavLink>
            ))}
          </nav>
        </div>
      </header>

      {/* Content */}
      <main className="flex-1 container px-4 py-6">
        <Outlet />
      </main>
    </div>
  );
};

export default React.memo(Layout);
