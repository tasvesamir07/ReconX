"use client";

import { ToastProvider } from "@/components/ui/toast";
import { BackendWarmer } from "@/components/backend-warmer";
import { ThemeProvider } from "@/components/theme-provider";

export function Providers({ children }: { children: React.ReactNode }) {
  return (
    <ThemeProvider>
      <ToastProvider>
        <BackendWarmer />
        {children}
      </ToastProvider>
    </ThemeProvider>
  );
}
