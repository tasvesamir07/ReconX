import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "system-ui", "sans-serif"],
        heading: ["'Inter Tight'", "Inter", "system-ui", "sans-serif"],
        mono: ["'JetBrains Mono'", "ui-monospace", "monospace"],
      },
      fontSize: {
        "12": ["12px", { lineHeight: "1.45" }],
        "13": ["13px", { lineHeight: "1.5" }],
        "14": ["14px", { lineHeight: "1.5" }],
        "16": ["16px", { lineHeight: "1.55" }],
        "20": ["20px", { lineHeight: "1.35" }],
        "24": ["24px", { lineHeight: "1.28" }],
        "32": ["32px", { lineHeight: "1.18" }],
        "44": ["44px", { lineHeight: "1.1" }],
      },
      borderRadius: {
        sm: "6px",
        md: "10px",
        lg: "16px",
        pill: "999px",
      },
      maxWidth: {
        shell: "1280px",
      },
      colors: {
        bg: "var(--rx-bg)",
        surface: "var(--rx-surface)",
        "surface-2": "var(--rx-surface-2)",
        border: "var(--rx-border)",
        text: "var(--rx-text)",
        muted: "var(--rx-muted)",
        accent: "var(--rx-accent)",
        "accent-ink": "var(--rx-accent-ink)",
        focus: "var(--rx-focus)",
        sev: {
          critical: "var(--rx-sev-critical)",
          high: "var(--rx-sev-high)",
          medium: "var(--rx-sev-medium)",
          low: "var(--rx-sev-low)",
          info: "var(--rx-sev-info)",
          uncertain: "var(--rx-sev-uncertain)",
        },
      },
      transitionTimingFunction: {
        "rx-out": "cubic-bezier(.2, .8, .2, 1)",
      },
      transitionDuration: {
        "80": "80ms",
        "140": "140ms",
        "240": "240ms",
        "420": "420ms",
      },
    },
  },
  plugins: [],
};

export default config;
