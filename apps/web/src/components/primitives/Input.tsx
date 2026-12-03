import React from "react";

const FIELD_BASE =
  "w-full min-h-[44px] px-3.5 rounded-md bg-surface-2 border border-border text-14 text-text placeholder:text-muted/80 transition-[border-color,box-shadow,background-color] duration-140 hover:border-muted/60 focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/25";

export function Input({
  className = "",
  ...props
}: React.InputHTMLAttributes<HTMLInputElement>) {
  return <input className={`${FIELD_BASE} ${className}`} {...props} />;
}

export function Select({
  className = "",
  children,
  ...props
}: React.SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <select className={`${FIELD_BASE} ${className}`} {...props}>
      {children}
    </select>
  );
}

export function Textarea({
  className = "",
  ...props
}: React.TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return (
    <textarea
      className={`w-full p-3.5 rounded-md bg-surface-2 border border-border text-14 text-text placeholder:text-muted/80 transition-[border-color,box-shadow] duration-140 hover:border-muted/60 focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/25 ${className}`}
      {...props}
    />
  );
}
