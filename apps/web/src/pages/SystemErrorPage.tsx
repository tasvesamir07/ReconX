import { Link } from "react-router-dom";
import { AlertTriangle } from "lucide-react";
import { SignalLineCard } from "@/components/primitives/SignalLineCard";

export function SystemErrorPage({
  code,
  title,
  message,
}: {
  code: "403" | "404" | "500";
  title: string;
  message: string;
}) {
  return (
    <main
      id="main-content"
      tabIndex={-1}
      className="min-h-screen bg-bg text-text flex items-center justify-center p-6 focus:outline-none"
    >
      <SignalLineCard className="max-w-md w-full p-8 text-center space-y-4">
        <AlertTriangle className="w-8 h-8 text-sev-medium mx-auto" aria-hidden="true" />
        <div className="font-mono text-13 text-muted">HTTP {code}</div>
        <h1 className="font-heading text-24 font-semibold">{title}</h1>
        <p className="text-14 text-muted">{message}</p>
        <Link
          to="/"
          className="inline-flex min-h-[44px] px-4 rounded-md bg-accent text-accent-ink text-14 font-medium items-center justify-center"
        >
          Return Home
        </Link>
      </SignalLineCard>
    </main>
  );
}
