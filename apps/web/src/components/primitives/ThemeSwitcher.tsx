import { Monitor, Moon, Sun } from "lucide-react";
import { ThemePreference, useTheme } from "@/theme/ThemeProvider";

const OPTIONS: { id: ThemePreference; label: string; Icon: typeof Sun }[] = [
  { id: "system", label: "System", Icon: Monitor },
  { id: "light", label: "Light", Icon: Sun },
  { id: "dark", label: "Dark", Icon: Moon },
];

export function ThemeSwitcher() {
  const { preference, setPreference } = useTheme();

  return (
    <div
      role="group"
      aria-label="Theme preference"
      className="inline-flex items-center rounded-md border border-border bg-surface-2 p-1 gap-0.5"
    >
      {OPTIONS.map(({ id, label, Icon }) => {
        const active = preference === id;
        return (
          <button
            key={id}
            type="button"
            aria-pressed={active}
            aria-label={`${label} theme`}
            onClick={(e) =>
              setPreference(id, {
                x: e.clientX || window.innerWidth - 40,
                y: e.clientY || 24,
              })
            }
            className={`min-h-[36px] px-2.5 rounded-sm inline-flex items-center gap-1.5 text-12 font-medium transition-[background-color,color,transform] duration-140 ${
              active
                ? "bg-surface text-text shadow-sm"
                : "text-muted hover:text-text"
            }`}
          >
            <Icon
              className={`w-3.5 h-3.5 transition-transform duration-240 ${
                active ? "scale-105 text-accent" : ""
              }`}
              aria-hidden="true"
            />
            <span className="hidden sm:inline">{label}</span>
          </button>
        );
      })}
    </div>
  );
}
