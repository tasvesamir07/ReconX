export default function DashboardLoading() {
  return (
    <div
      className="space-y-6 animate-pulse p-2"
      role="status"
      aria-label="Loading dashboard view"
    >
      <div className="h-8 w-56 rounded-lg bg-white/5 border border-white/10" />
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {[0, 1, 2, 3].map((idx) => (
          <div
            key={idx}
            className="h-28 rounded-2xl bg-[#121214] border border-white/10"
          />
        ))}
      </div>
      <div className="h-72 rounded-2xl bg-[#121214] border border-white/10" />
    </div>
  );
}
