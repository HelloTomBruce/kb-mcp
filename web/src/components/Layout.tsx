import React, { useState, useEffect } from 'react';
import { Outlet, NavLink, useNavigate, useLocation } from 'react-router-dom';
import { Select, SelectItem, Button } from '@heroui/react';
import { motion, useReducedMotion } from 'framer-motion';
import { useTranslation } from 'react-i18next';
import {
  LayoutDashboard,
  FileText,
  Tag,
  Search,
  Link2,
  Network,
  FolderInput,
  GitBranch,
  Clock,
  Activity,
  Settings,
  Database,
  Sun,
  Moon,
  Plus,
} from 'lucide-react';
import { api } from '../api/client';
import { toast } from 'sonner';

export const Layout: React.FC = () => {
  const { t, i18n } = useTranslation();
  const [isDark, setIsDark] = useState<boolean>(() => {
    const saved = localStorage.getItem('kb_theme');
    if (saved === 'dark') return true;
    if (saved === 'light') return false;
    return window.matchMedia('(prefers-color-scheme: dark)').matches;
  });

  const [currentVault, setCurrentVault] = useState<string>('default');
  const [vaultList, setVaultList] = useState<string[]>([]);
  const navigate = useNavigate();
  const location = useLocation();
  const reduceMotion = useReducedMotion();
  const mainRef = React.useRef<HTMLElement>(null);

  // Explicit scroll-to-top on route change (the keyed remount below resets
  // content; this keeps the behavior intentional and covers hash-only jumps).
  useEffect(() => {
    mainRef.current?.scrollTo({ top: 0 });
  }, [location.pathname]);

  useEffect(() => {
    if (isDark) {
      document.documentElement.classList.add('dark');
      document.documentElement.classList.remove('light');
      localStorage.setItem('kb_theme', 'dark');
    } else {
      document.documentElement.classList.remove('dark');
      document.documentElement.classList.add('light');
      localStorage.setItem('kb_theme', 'light');
    }
  }, [isDark]);

  const toggleLanguage = () => {
    const currentLang = i18n.language || 'zh-CN';
    const nextLang = currentLang.startsWith('zh') ? 'en-US' : 'zh-CN';
    i18n.changeLanguage(nextLang);
    localStorage.setItem('kb_locale', nextLang);
  };

  const loadVaults = async () => {
    try {
      const data = await api.getVaults();
      if (data) {
        setCurrentVault(data.current_vault || 'default');
        setVaultList(data.vaults || []);
      }
    } catch {
      // fallback
    }
  };

  useEffect(() => {
    loadVaults();
  }, [location.pathname]);

  const handleSwitchVault = async (vaultName: string) => {
    if (vaultName === currentVault) return;
    try {
      await api.switchVault(vaultName);
      setCurrentVault(vaultName);
      window.location.reload();
    } catch (err: any) {
      toast.error(`Failed to switch vault: ${err.message}`);
    }
  };

  const navItems = [
    { to: '/', label: t('nav.overview'), icon: LayoutDashboard },
    { to: '/docs', label: t('nav.documents'), icon: FileText },
    { to: '/types', label: t('nav.types'), icon: Tag },
    { to: '/search', label: t('nav.search'), icon: Search },
    { to: '/links', label: t('nav.links'), icon: Link2 },
    { to: '/graph', label: t('nav.graph'), icon: Network },
    { to: '/imports', label: t('nav.imports'), icon: FolderInput },
    { to: '/git', label: t('nav.git'), icon: GitBranch },
    { to: '/scheduler', label: t('nav.scheduler'), icon: Clock },
    { to: '/health', label: t('nav.health'), icon: Activity },
    { to: '/settings', label: t('nav.settings'), icon: Settings },
  ];

  return (
    <div className="flex h-screen bg-[#fcfcfd] dark:bg-[#09090b] text-ink overflow-hidden font-sans selection:bg-zinc-200 dark:selection:bg-zinc-800 selection:text-black dark:selection:text-white">
      {/* Sleek Sidebar */}
      <aside className="w-64 flex flex-col bg-white dark:bg-[#050507] border-r border-zinc-200 dark:border-white/[0.07] shrink-0">
        {/* Logo / Header */}
        <div className="h-16 flex items-center justify-between px-5 border-b border-zinc-200 dark:border-white/[0.07]">
          <div className="flex items-center gap-2.5">
            <div className="w-7 h-7 rounded-lg bg-black dark:bg-white text-white dark:text-black flex items-center justify-center font-bold text-sm tracking-wider shadow-xs">
              ◈
            </div>
            <div>
              <div className="font-bold text-zinc-900 dark:text-white text-sm tracking-tight">
                <span>kb-mcp</span>
              </div>
            </div>
          </div>

          <div className="flex items-center gap-1">
            {/* Language Switcher Pill */}
            <Button
              isIconOnly
              size="sm"
              variant="light"
              onPress={toggleLanguage}
              className="text-zinc-500 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-white hover:bg-zinc-100 dark:hover:bg-white/5 rounded-full w-8 h-8 font-mono text-[11px] font-semibold"
              title={t('nav.language')}
            >
              {i18n.language?.startsWith('zh') ? 'EN' : '中'}
            </Button>

            {/* Theme Switcher Button */}
            <Button
              isIconOnly
              size="sm"
              variant="light"
              onPress={() => setIsDark(!isDark)}
              className="text-zinc-500 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-white hover:bg-zinc-100 dark:hover:bg-white/5 rounded-full w-8 h-8"
              title={t('nav.toggleTheme')}
            >
              {isDark ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4 text-zinc-700" />}
            </Button>
          </div>
        </div>

        {/* Vault Switcher */}
        <div className="px-3.5 py-3 border-b border-zinc-200 dark:border-white/[0.07] bg-zinc-50/50 dark:bg-white/[0.01]">
          <div className="text-[10px] font-semibold text-faint uppercase tracking-wider mb-1 px-1">
            {t('nav.switchVault')}
          </div>
          <Select
            size="sm"
            selectedKeys={currentVault ? [currentVault] : []}
            onChange={(e) => handleSwitchVault(e.target.value)}
            variant="bordered"
            startContent={<Database className="w-3.5 h-3.5 text-zinc-400" />}
            className="w-full text-xs"
            classNames={{
              trigger: 'bg-white dark:bg-zinc-900/60 border-zinc-200 dark:border-white/[0.08] hover:border-zinc-300 dark:hover:border-white/20 text-xs rounded-xl min-h-9 shadow-2xs',
              value: 'text-xs text-zinc-800 dark:text-zinc-200 font-medium',
            }}
          >
            {vaultList.map((v) => (
              <SelectItem key={v} textValue={v} className="text-xs">
                {v} {v === currentVault ? '(active)' : ''}
              </SelectItem>
            ))}
          </Select>
        </div>

        {/* Navigation */}
        <nav className="flex-1 px-2.5 py-3 space-y-0.5 overflow-y-auto">
          {navItems.map((item) => {
            const Icon = item.icon;
            const isActive =
              location.pathname === item.to ||
              (item.to !== '/' && location.pathname.startsWith(item.to));
            return (
              <NavLink
                key={item.to}
                to={item.to}
                className={`relative flex items-center gap-3 px-3 py-2 rounded-xl text-xs font-medium transition-colors ${
                  isActive
                    ? 'text-ink font-semibold'
                    : 'text-muted hover:text-zinc-900 dark:hover:text-zinc-100'
                }`}
              >
                {isActive &&
                  (reduceMotion ? (
                    <span
                      aria-hidden
                      className="absolute inset-0 rounded-xl bg-zinc-100 dark:bg-white/[0.08] border border-zinc-200 dark:border-white/[0.1] shadow-2xs"
                    />
                  ) : (
                    <motion.span
                      aria-hidden
                      layoutId="kb-nav-active"
                      transition={{ type: 'spring', stiffness: 380, damping: 32 }}
                      className="absolute inset-0 rounded-xl bg-zinc-100 dark:bg-white/[0.08] border border-zinc-200 dark:border-white/[0.1] shadow-2xs"
                    />
                  ))}
                <Icon className={`relative z-10 w-4 h-4 ${isActive ? 'text-zinc-900 dark:text-white' : 'text-faint'}`} />
                <span className="relative z-10">{item.label}</span>
              </NavLink>
            );
          })}
        </nav>

        {/* Quick Action & Status Footer */}
        <div className="p-3.5 border-t border-zinc-200 dark:border-white/[0.07] space-y-2">
          <Button
            size="sm"
            onPress={() => navigate('/docs')}
            startContent={<Plus className="w-3.5 h-3.5" />}
            className="w-full bg-black dark:bg-white text-white dark:text-black font-semibold text-xs hover:bg-zinc-800 dark:hover:bg-zinc-200 rounded-full h-9 shadow-sm"
          >
            {t('nav.newDoc')}
          </Button>
        </div>
      </aside>

      {/* Main Content Area */}
      <main
        ref={mainRef}
        className="flex-1 flex flex-col min-w-0 bg-[#fcfcfd] dark:bg-[#09090b] overflow-y-auto"
      >
        <div key={location.pathname} className="kb-page-enter p-6 md:p-8 max-w-7xl w-full mx-auto">
          <Outlet />
        </div>
      </main>
    </div>
  );
};
