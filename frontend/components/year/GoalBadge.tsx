/**
 * Золотая плашка «★ Цель года · Название»: задача ведёт к цели года
 * (раздел «Год»). В окне новой задачи из цели и в окне задачи.
 */
export function GoalBadge({ title }: { title?: string | null }) {
  return (
    <div
      className="flex items-center gap-1.5 rounded-xl px-3 py-2 text-[13px] font-semibold"
      style={{ background: "var(--goal-gold-weak)", color: "var(--goal-gold-ink)" }}
    >
      <span aria-hidden>★</span>
      <span className="min-w-0 truncate">Цель года{title ? ` · ${title}` : ""}</span>
    </div>
  );
}
