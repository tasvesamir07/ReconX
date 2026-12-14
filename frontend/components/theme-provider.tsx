"use client";

import { createContext, useContext, useEffect, useState } from "react";

export type ThemeMode = "dark" | "light";

interface ThemeContextValue {
  theme: ThemeMode;
  setTheme: (next: ThemeMode) => void;
  toggleTheme: () => void;
}

const ThemeContext = createContext<ThemeContextValue>({
  theme: "dark",
  setTheme: () => {},
  toggleTheme: () => {},
});

const STORAGE_KEY = "reconx_theme";

function applyThemeToDocument(mode: ThemeMode) {
  if (typeof document === "undefined") return;
  const root = document.documentElement;
  root.classList.remove("dark", "light");
  root.classList.add(mode);
  root.style.colorScheme = mode;
}

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  const [theme, setThemeState] = useState<ThemeMode>("dark");

  useEffect(() => {
    try {
      const saved = window.localStorage.getItem(STORAGE_KEY);
      const initial: ThemeMode = saved === "light" ? "light" : "dark";
      setThemeState(initial);
      applyThemeToDocument(initial);
    } catch {
      applyThemeToDocument("dark");
    }
    document.documentElement.dataset.themeReady = "true";
  }, []);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const host = window.location.hostname;
    if (host === "localhost" || host === "127.0.0.1") return;
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 4000);
    fetch("/api/v1/health", {
      method: "GET",
      keepalive: true,
      signal: controller.signal,
    })
      .catch(() => {})
      .finally(() => clearTimeout(timer));
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, []);

  const setTheme = (next: ThemeMode) => {
    try {
      window.localStorage.setItem(STORAGE_KEY, next);
    } catch {
      // Ignore storage failures in restricted contexts
    }

    if (typeof document !== "undefined") {
      const docAny = document as Document & {
        startViewTransition?: (cb: () => void) => { finished: Promise<void> };
      };
      const prefersReducedMotion =
        typeof window !== "undefined" &&
        window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches;

      if (typeof docAny.startViewTransition === "function" && !prefersReducedMotion) {
        docAny.startViewTransition(() => {
          setThemeState(next);
          applyThemeToDocument(next);
        });
        return;
      }

      document.documentElement.classList.add("theme-transitioning");
      window.setTimeout(() => {
        document.documentElement.classList.remove("theme-transitioning");
      }, 360);
    }

    setThemeState(next);
    applyThemeToDocument(next);
  };

  const toggleTheme = () => {
    setTheme(theme === "dark" ? "light" : "dark");
  };

  return (
    <ThemeContext.Provider value={{ theme, setTheme, toggleTheme }}>
      {children}
    </ThemeContext.Provider>
  );
}

export function useTheme() {
  return useContext(ThemeContext);
}

export function ThemeToggleButton({ className = "" }: { className?: string }) {
  const { theme, toggleTheme } = useTheme();
  const isLight = theme === "light";
  const [pulling, setPulling] = useState(false);

  const handlePull = () => {
    setPulling(true);
    toggleTheme();
    window.setTimeout(() => setPulling(false), 260);
  };

  return (
    <button
      type="button"
      onClick={handlePull}
      aria-label={isLight ? "Pull cord to switch to dark mode" : "Pull cord to switch to light mode"}
      title={isLight ? "Pull cord: Turn lights off (Dark mode)" : "Pull cord: Turn lights on (Light mode)"}
      className={`group relative inline-flex items-center justify-center w-[50px] h-[44px] rounded-xl border transition-all duration-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#C6F432] overflow-hidden ${
        isLight
          ? "border-lime-600/30 bg-lime-50 hover:bg-lime-100/80 text-slate-800 shadow-sm"
          : "border-white/15 bg-[#181A20] hover:bg-[#22252E] text-zinc-200 hover:text-white"
      } ${className}`}
    >
      {/* Warm lamp glow behind bulb when light mode is ON */}
      {isLight && (
        <span
          aria-hidden="true"
          className="absolute inset-0 bg-[radial-gradient(circle_at_45%_55%,rgba(198,244,50,0.42),transparent_70%)] pointer-events-none"
        />
      )}

      <svg
        viewBox="0 0 40 36"
        className="relative w-[34px] h-[30px] overflow-visible"
        aria-hidden="true"
      >
        {/* Ceiling wire */}
        <line x1="16" y1="0" x2="16" y2="6" stroke="currentColor" strokeWidth="1.8" strokeOpacity="0.65" />

        {/* Lamp shade */}
        <path
          d="M9 16 L12 6 L20 6 L23 16 Z"
          fill={isLight ? "#65A30D" : "#3F3F46"}
          stroke={isLight ? "#365314" : "#71717A"}
          strokeWidth="1.4"
          strokeLinejoin="round"
        />

        {/* Lamp bulb */}
        <circle
          cx="16"
          cy="18.5"
          r="3.2"
          fill={isLight ? "#C6F432" : "#27272A"}
          stroke={isLight ? "#4D7C0F" : "#52525B"}
          strokeWidth="1.2"
        />

        {/* Light rays when ON */}
        {isLight && (
          <g stroke="#65A30D" strokeWidth="1.3" strokeLinecap="round" opacity="0.85">
            <line x1="16" y1="24.5" x2="16" y2="27.5" />
            <line x1="10.5" y1="22.5" x2="8.5" y2="25" />
            <line x1="21.5" y1="22.5" x2="23.5" y2="25" />
          </g>
        )}

        {/* Pull cord / wire + handle bead */}
        <g
          className={`transition-transform duration-200 ease-out ${
            pulling ? "translate-y-[5px]" : "group-hover:translate-y-[2px]"
          }`}
        >
          <line
            x1="28"
            y1="8"
            x2="28"
            y2="25"
            stroke={isLight ? "#4D7C0F" : "#A1A1AA"}
            strokeWidth="1.6"
            strokeLinecap="round"
          />
          <circle
            cx="28"
            cy="26.5"
            r="2.8"
            fill={isLight ? "#65A30D" : "#C6F432"}
          />
        </g>
      </svg>
    </button>
  );
}
