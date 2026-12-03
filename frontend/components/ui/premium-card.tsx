"use client";

import * as React from "react";
import { cn } from "@/lib/utils";

export interface PremiumCardProps extends React.HTMLAttributes<HTMLDivElement> {
  variant?: "default" | "glass" | "glass-strong" | "elevated" | "interactive";
  elevation?: "none" | "low" | "medium" | "high";
  hover?: boolean;
}

export const PremiumCard = React.forwardRef<HTMLDivElement, PremiumCardProps>(
  ({ className, variant = "default", elevation = "none", hover = true, ...props }, ref) => {
    const elevationClasses = {
      none: "",
      low: "shadow-glass-sm",
      medium: "shadow-glass-md",
      high: "shadow-glass-lg",
    };

    const variantClasses = {
      default: "rounded-xl border border-border bg-surface",
      glass: "rounded-2xl glass-card",
      "glass-strong": "rounded-2xl glass-card-strong",
      elevated: "rounded-xl border border-border bg-surface-elevated shadow-elevation-2",
      interactive: `rounded-xl border border-border bg-surface ${hover ? "hover:border-[#C6F432]/40 hover:shadow-[0_20px_40px_-12px_rgba(0,0,0,0.95),0_0_24px_rgba(198,244,50,0.18)] hover:-translate-y-1 transition-all duration-300 ease-smooth" : ""}`,
    };

    return (
      <div
        ref={ref}
        className={cn(elevationClasses[elevation], variantClasses[variant], className)}
        {...props}
      />
    );
  }
);

PremiumCard.displayName = "PremiumCard";

export function PremiumCardHeader({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("flex flex-col gap-1 px-5 pt-5", className)} {...props} />;
}

export function PremiumCardTitle({ className, ...props }: React.HTMLAttributes<HTMLHeadingElement>) {
  return <h3 className={cn("text-heading-sm font-semibold text-text", className)} {...props} />;
}

export function PremiumCardDescription({ className, ...props }: React.HTMLAttributes<HTMLParagraphElement>) {
  return <p className={cn("text-body-xs leading-relaxed text-text-muted", className)} {...props} />;
}

export function PremiumCardContent({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("px-5 py-4", className)} {...props} />;
}

export function PremiumCardFooter({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn("flex items-center gap-2 border-t border-border/50 px-5 py-3", className)}
      {...props}
    />
  );
}