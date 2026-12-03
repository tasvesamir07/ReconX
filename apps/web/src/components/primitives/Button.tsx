import React, { useEffect, useRef, useState } from "react";
import { Check, Loader2 } from "lucide-react";

type ButtonVariant = "primary" | "secondary" | "ghost" | "danger";
type ButtonSize = "sm" | "md" | "lg";

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  loading?: boolean;
  success?: boolean;
}

const VARIANT_CLASSES: Record<ButtonVariant, string> = {
  primary:
    "bg-accent text-accent-ink hover:shadow-[0_0_20px_-4px_var(--rx-accent)] border border-transparent",
  secondary:
    "bg-surface-2 text-text border border-border hover:border-accent/50 hover:bg-surface",
  ghost:
    "bg-transparent text-muted hover:text-text hover:bg-surface-2 border border-transparent",
  danger:
    "bg-sev-critical/15 text-sev-critical border border-sev-critical/40 hover:bg-sev-critical/25",
};

const SIZE_CLASSES: Record<ButtonSize, string> = {
  sm: "min-h-[36px] px-3 text-13 gap-1.5",
  md: "min-h-[44px] px-4 text-14 gap-2",
  lg: "min-h-[48px] px-5 text-16 gap-2.5",
};

export function Button({
  variant = "primary",
  size = "md",
  loading = false,
  success = false,
  disabled,
  className = "",
  children,
  onClick,
  ...rest
}: ButtonProps) {
  const [ripple, setRipple] = useState<{ x: number; y: number; key: number } | null>(null);
  const [lockedWidth, setLockedWidth] = useState<number | undefined>(undefined);
  const btnRef = useRef<HTMLButtonElement | null>(null);

  useEffect(() => {
    if (loading && btnRef.current) {
      setLockedWidth(btnRef.current.getBoundingClientRect().width);
    } else if (!loading) {
      setLockedWidth(undefined);
    }
  }, [loading]);

  const handleClick = (e: React.MouseEvent<HTMLButtonElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    setRipple({
      x: e.clientX ? e.clientX - rect.left : rect.width / 2,
      y: e.clientY ? e.clientY - rect.top : rect.height / 2,
      key: Date.now(),
    });
    onClick?.(e);
  };

  return (
    <button
      ref={btnRef}
      type={rest.type ?? "button"}
      disabled={disabled || loading}
      onClick={handleClick}
      style={lockedWidth ? { width: `${lockedWidth}px`, ...rest.style } : rest.style}
      className={`relative overflow-hidden inline-flex items-center justify-center rounded-md font-medium transition-[transform,box-shadow,background-color,border-color,color] duration-140 ease-rx-out hover:-translate-y-px active:scale-[0.97] disabled:opacity-50 disabled:hover:translate-y-0 disabled:active:scale-100 ${VARIANT_CLASSES[variant]} ${SIZE_CLASSES[size]} ${className}`}
      {...rest}
    >
      {ripple && (
        <span
          key={ripple.key}
          className="rx-ripple-span"
          style={{ left: ripple.x, top: ripple.y }}
          aria-hidden="true"
          onAnimationEnd={() => setRipple(null)}
        />
      )}
      {loading ? (
        <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />
      ) : success ? (
        <Check className="w-4 h-4" aria-hidden="true" />
      ) : null}
      <span className={loading ? "sr-only" : "inline-flex items-center gap-2"}>
        {children}
      </span>
    </button>
  );
}

export interface HoldButtonProps {
  label: string;
  holdingLabel?: string;
  holdDurationMs?: number;
  onConfirm: () => void;
  disabled?: boolean;
  className?: string;
}

/** Press-and-hold 800ms destructive action button (cancel scan, revoke domain). */
export function HoldButton({
  label,
  holdingLabel = "Hold to confirm…",
  holdDurationMs = 800,
  onConfirm,
  disabled = false,
  className = "",
}: HoldButtonProps) {
  const [progress, setProgress] = useState(0);
  const [holding, setHolding] = useState(false);
  const rafRef = useRef<number | null>(null);
  const startRef = useRef<number>(0);

  const cancelHold = () => {
    setHolding(false);
    setProgress(0);
    if (rafRef.current !== null) {
      cancelAnimationFrame(rafRef.current);
      rafRef.current = null;
    }
  };

  const startHold = () => {
    if (disabled) return;
    setHolding(true);
    startRef.current = Date.now();

    const tick = () => {
      const pct = Math.min(100, ((Date.now() - startRef.current) / holdDurationMs) * 100);
      setProgress(pct);
      if (pct >= 100) {
        cancelHold();
        onConfirm();
        return;
      }
      rafRef.current = requestAnimationFrame(tick);
    };
    rafRef.current = requestAnimationFrame(tick);
  };

  useEffect(() => () => cancelHold(), []);

  return (
    <button
      type="button"
      disabled={disabled}
      onPointerDown={startHold}
      onPointerUp={cancelHold}
      onPointerLeave={cancelHold}
      onPointerCancel={cancelHold}
      onKeyDown={(e) => {
        if ((e.key === "Enter" || e.key === " ") && !holding) {
          e.preventDefault();
          startHold();
        }
      }}
      onKeyUp={(e) => {
        if (e.key === "Enter" || e.key === " ") {
          cancelHold();
        }
      }}
      aria-label={`${label} (press and hold for ${holdDurationMs}ms)`}
      className={`relative overflow-hidden min-h-[44px] px-4 rounded-md border border-sev-critical/50 bg-sev-critical/10 text-sev-critical text-14 font-medium inline-flex items-center justify-center transition-transform duration-80 active:scale-[0.97] disabled:opacity-50 ${className}`}
    >
      <span
        className="absolute inset-y-0 left-0 bg-sev-critical/25 transition-none pointer-events-none"
        style={{ width: `${progress}%` }}
        aria-hidden="true"
      />
      <span className="relative z-10">{holding ? holdingLabel : label}</span>
    </button>
  );
}
