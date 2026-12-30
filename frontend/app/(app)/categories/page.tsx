"use client";

import { useState, useRef, useMemo } from "react";
import { useTabSwipe } from "@/lib/useTabSwipe";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { usePathname, useRouter } from "next/navigation";
import { PageHeader } from "@/components/primitives/PageHeader";
import { Tabs } from "@/components/primitives/Tabs";
import { api } from "@/lib/api";
import { Select } from "@/components/ui/Select";
import { Pencil, Check, X, Archive, ArchiveRestore, Plus, Lock, Columns2, Repeat } from "lucide-react";
import { clsx } from "clsx";
import { Button } from "@/components/primitives/Button";
import { Input } from "@/components/primitives/Input";
import { Badge } from "@/components/primitives/Badge";
import { Skeleton } from "@/components/primitives/Skeleton";
import { Tooltip } from "@/components/primitives/Tooltip";
import { Popover } from "@/components/primitives/Popover";
import { Switch } from "@/components/primitives/Switch";
import { CATEGORY_PALETTE, getCategoryColor } from "@/lib/categoryColor";
import { ActionSheet } from "@/components/primitives/ActionSheet";
import { EMOJI_CHOICES, getCategoryEmoji } from "@/lib/categoryEmoji";
import type { Schemas } from "@/types/contract";
import { MONEY_TABS, moneyTabFor } from "@/lib/moneyTabs";
import { HALF_RULE_LABEL, type HalfRule } from "@/lib/budgetHalves";

// ── Types ───────────────────────────────────────────────────────────────────

type FinCategory = Schemas["FinCategoryItemFull"];

type TabType = "EXPENSE" | "INCOME";

// ── Hooks ───────────────────────────────────────────────────────────────────

function useCategories(includeArchived: boolean) {
  return useQuery<FinCategory[]>({
    queryKey: ["fin-categories", includeArchived],
    queryFn: () =>
      api.get<FinCategory[]>(
        `/api/v2/fin-categories?include_archived=${includeArchived}`
      ),
    staleTime: 30_000,
  });
}

function useCreateCategory() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: {
      title: string;
      category_type: string;
      parent_id: number | null;
    }) => api.post("/api/v2/fin-categories", body),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["fin-categories"] }),
  });
}

function useRenameCategory() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({
      categoryId,
      title,
    }: {
      categoryId: number;
      title: string;
    }) => api.patch(`/api/v2/fin-categories/${categoryId}`, { title }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["fin-categories"] }),
  });
}

function useArchiveCategory() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (categoryId: number) =>
      api.post(`/api/v2/fin-categories/${categoryId}/archive`, {}),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["fin-categories"] }),
  });
}

function useRestoreCategory() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (categoryId: number) =>
      api.post(`/api/v2/fin-categories/${categoryId}/restore`, {}),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["fin-categories"] }),
  });
}

/** Регулярный платёж: статья попадает в «Регулярные платежи» Статистики. */
function useSetRegular() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ categoryId, value }: { categoryId: number; value: boolean }) =>
      api.post(`/api/v2/fin-categories/${categoryId}/regular`, { value }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["fin-categories"] });
      qc.invalidateQueries({ queryKey: ["stats"] });
    },
  });
}

function useSetMandatory() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ categoryId, value }: { categoryId: number; value: boolean }) =>
      api.post(`/api/v2/fin-categories/${categoryId}/mandatory`, { value }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["fin-categories"] });
      qc.invalidateQueries({ queryKey: ["analytics", "budget-stats"] });
    },
  });
}

function useSetColor() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ categoryId, color }: { categoryId: number; color: string }) =>
      api.patch(`/api/v2/fin-categories/${categoryId}`, { color }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["fin-categories"] });
    },
  });
}

function useSetEmoji() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ categoryId, emoji }: { categoryId: number; emoji: string }) =>
      api.patch(`/api/v2/fin-categories/${categoryId}`, { emoji }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["fin-categories"] });
    },
  });
}

/** Эмодзи категории с поповером-выбором. */
function useSetHalfDefault() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ categoryId, value }: { categoryId: number; value: HalfRule | null }) => {
      const body: Schemas["UpdateFinCategoryRequest"] = { half_default: value };
      return api.patch(`/api/v2/fin-categories/${categoryId}`, body);
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["fin-categories"] });
      qc.invalidateQueries({ queryKey: ["budget-matrix"] });
    },
  });
}

const HALF_OPTIONS: HalfRule[] = ["FIRST", "SECOND", "EQUAL"];

/** Короткая подпись настройки «часть месяца» для кнопки в строке. */
function halfShort(own: HalfRule | null, inherited: HalfRule | null): string {
  if (own) return own === "EQUAL" ? "поровну" : own === "FIRST" ? "1-я" : "2-я";
  if (inherited) return "как группа";
  return "часть?";
}

/**
 * Часть месяца по умолчанию (бюджет «По половинам»): месяц, который не
 * раскидан руками, делится по ней сам. Подстатья без своей — как группа.
 */
function HalfDefaultPick({ cat, inherited }: { cat: FinCategory; inherited: HalfRule | null }) {
  const [open, setOpen] = useState(false);
  const { mutate: setHalf } = useSetHalfDefault();
  const own = cat.half_default ?? null;
  const pick = (value: HalfRule | null) => {
    setHalf({ categoryId: cat.category_id, value });
    setOpen(false);
  };
  const row = (value: HalfRule | null, label: string) => (
    <button
      key={value ?? "none"}
      type="button"
      onClick={() => pick(value)}
      className="w-full flex items-center justify-between gap-3 px-2.5 py-1.5 rounded-lg text-[13px] text-left nav-hover"
      style={{ color: own === value ? "var(--app-accent)" : "var(--t-primary)" }}
    >
      <span>{label}</span>
      {own === value && <Check size={13} strokeWidth={2.5} />}
    </button>
  );
  return (
    <Popover
      open={open}
      onOpenChange={setOpen}
      side="bottom"
      align="end"
      className="min-w-[240px] p-2"
      trigger={
        <button
          type="button"
          className={clsx(
            "flex items-center gap-1 py-1 px-2 rounded-lg border text-[11px] transition-all",
            own
              ? "border-[var(--app-accent)]/40"
              : "border-slate-200 dark:border-white/[0.07] hover:bg-slate-100 dark:hover:bg-white/[0.06]"
          )}
          style={own
            ? { background: "var(--app-accent-weak)", color: "var(--app-accent)" }
            : { color: "var(--t-faint)" }}
          title="Часть месяца по умолчанию — для бюджета «По половинам»"
        >
          <Columns2 size={11} />
          <span>{halfShort(own, inherited)}</span>
        </button>
      }
    >
      <p className="px-2.5 pt-1 pb-1.5 text-[12px] font-semibold" style={{ color: "var(--t-primary)" }}>
        Часть месяца по умолчанию
      </p>
      {HALF_OPTIONS.map((o) => row(o, HALF_RULE_LABEL[o]))}
      {row(null, inherited ? `Как у группы · ${HALF_RULE_LABEL[inherited].toLowerCase()}` : "Не задано")}
      <p className="px-2.5 pt-1.5 text-[11px] leading-snug" style={{ color: "var(--t-faint)" }}>
        Бюджет «По половинам»: месяц, который не раскидан руками, делится сам.
      </p>
    </Popover>
  );
}

function EmojiPick({ cat, editable }: { cat: FinCategory; editable: boolean }) {
  const [open, setOpen] = useState(false);
  const { mutate: setEmoji } = useSetEmoji();
  const current = getCategoryEmoji(cat.title, cat.emoji);

  return (
    <span className="relative inline-flex items-center">
      <span
        className={clsx("text-[15px] leading-none w-5 text-center select-none", editable && "cursor-pointer")}
        onClick={editable ? (e) => { e.stopPropagation(); setOpen((v) => !v); } : undefined}
        role={editable ? "button" : undefined}
        aria-label="Эмодзи категории"
      >
        {current ?? "·"}
      </span>
      {open && (
        <>
          <span className="fixed inset-0 z-40" onClick={(e) => { e.stopPropagation(); setOpen(false); }} />
          <span
            className="absolute left-0 top-6 z-50 grid grid-cols-6 gap-1 p-2.5 rounded-xl shadow-xl"
            style={{ background: "var(--app-sheet-bg, var(--app-card-bg))", border: "1px solid var(--app-border)", width: 208 }}
            onClick={(e) => e.stopPropagation()}
          >
            {EMOJI_CHOICES.map((e) => (
              <button
                key={e}
                type="button"
                className="w-7 h-7 rounded-lg text-[16px] leading-none transition-transform hover:scale-110 hover:bg-[var(--app-accent-weak)]"
                onClick={() => { setEmoji({ categoryId: cat.category_id, emoji: e }); setOpen(false); }}
              >
                {e}
              </button>
            ))}
            <button
              type="button"
              className="col-span-6 mt-1 text-[11px] py-1 rounded-lg hover:bg-[var(--app-accent-weak)]"
              style={{ color: "var(--t-faint)" }}
              onClick={() => { setEmoji({ categoryId: cat.category_id, emoji: "" }); setOpen(false); }}
            >
              Сбросить (авто)
            </button>
          </span>
        </>
      )}
    </span>
  );
}

/** Точка-цвет категории с поповером-палитрой. */
function ColorDot({ cat, editable }: { cat: FinCategory; editable: boolean }) {
  const [open, setOpen] = useState(false);
  const { mutate: setColor } = useSetColor();
  const current = getCategoryColor(cat.category_id, cat.color);

  const dot = (
    <span
      className={clsx("inline-block w-2.5 h-2.5 rounded-full shrink-0", editable && "cursor-pointer")}
      style={{ background: current, boxShadow: `0 0 0 3px color-mix(in srgb, ${current} 18%, transparent)` }}
      onClick={editable ? (e) => { e.stopPropagation(); setOpen((v) => !v); } : undefined}
      role={editable ? "button" : undefined}
      aria-label="Цвет категории"
    />
  );

  if (!editable) return dot;
  return (
    <span className="relative inline-flex items-center">
      {dot}
      {open && (
        <>
          <span className="fixed inset-0 z-40" onClick={(e) => { e.stopPropagation(); setOpen(false); }} />
          <span
            className="absolute left-0 top-5 z-50 grid grid-cols-6 gap-1.5 p-2.5 rounded-xl shadow-xl"
            style={{ background: "var(--app-sheet-bg)", border: "1px solid var(--app-border)", width: 168 }}
            onClick={(e) => e.stopPropagation()}
          >
            {CATEGORY_PALETTE.map((c) => (
              <button
                key={c}
                type="button"
                className="w-5 h-5 rounded-full transition-transform hover:scale-110"
                style={{
                  background: c,
                  outline: c.toLowerCase() === current.toLowerCase() ? "2px solid var(--t-primary)" : "none",
                  outlineOffset: 1,
                }}
                onClick={() => { setColor({ categoryId: cat.category_id, color: c }); setOpen(false); }}
              />
            ))}
          </span>
        </>
      )}
    </span>
  );
}

// ── CategoryRow ─────────────────────────────────────────────────────────────

function CategoryRow({
  cat,
  isChild,
  monthFact = 0,
  inheritedHalf = null,
}: {
  cat: FinCategory;
  isChild: boolean;
  /** Факт за текущий месяц по категории, ₽. */
  monthFact?: number;
  /** Часть месяца группы — подстатья без своей берёт её. */
  inheritedHalf?: HalfRule | null;
}) {
  const [editing, setEditing] = useState(false);
  const [title, setTitle] = useState(cat.title);
  const [archivePopoverOpen, setArchivePopoverOpen] = useState(false);
  const [sheetOpen, setSheetOpen] = useState(false);
  const [halfSheetOpen, setHalfSheetOpen] = useState(false);
  const { mutate: setHalf } = useSetHalfDefault();
  const ownHalf = cat.half_default ?? null;
  const inputRef = useRef<HTMLInputElement>(null);

  const { mutate: rename, isPending: renaming } = useRenameCategory();
  const { mutate: archive } = useArchiveCategory();
  const { mutate: restore } = useRestoreCategory();
  const { mutate: setMandatory } = useSetMandatory();
  const { mutate: setRegular } = useSetRegular();

  function startEdit() {
    setTitle(cat.title);
    setEditing(true);
    setTimeout(() => inputRef.current?.select(), 30);
  }

  function saveTitle() {
    const t = title.trim();
    if (t && t !== cat.title) rename({ categoryId: cat.category_id, title: t });
    else setTitle(cat.title);
    setEditing(false);
  }

  function cancelEdit() {
    setTitle(cat.title);
    setEditing(false);
  }

  return (
    <div
      className={clsx(
        "flex items-center justify-between border-b border-slate-200 dark:border-white/[0.05] transition-colors",
        isChild ? "px-4 py-2 pl-10" : "px-4 py-2.5",
        cat.is_archived ? "opacity-50" : "hover:bg-slate-50 dark:hover:bg-white/[0.02]"
      )}
      onClick={() => {
        // Мобила: действия по тапу (кнопки в строке скрыты)
        if (typeof window !== "undefined" && window.innerWidth < 768 && !cat.is_system && !editing) {
          setSheetOpen(true);
        }
      }}
    >
      {/* Title */}
      <div className="flex-1 min-w-0">
        {editing ? (
          <div className="flex items-center gap-1.5">
            <Input
              ref={inputRef}
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") {
                  e.preventDefault();
                  saveTitle();
                }
                if (e.key === "Escape") cancelEdit();
              }}
              size="sm"
              className="w-52"
              autoFocus
            />
            <Button
              onClick={saveTitle}
              disabled={renaming}
              variant="primary"
              size="xs"
              iconOnly
            >
              <Check size={11} strokeWidth={2.5} />
            </Button>
            <Button
              onClick={cancelEdit}
              variant="ghost"
              size="xs"
              iconOnly
            >
              <X size={11} />
            </Button>
          </div>
        ) : (
          <div className="flex items-center gap-2 group/title">
            {isChild && (
              <span className="text-[11px] mr-0.5" style={{ color: "var(--t-faint)" }}>
                └
              </span>
            )}
            <ColorDot cat={cat} editable={!cat.is_archived} />
            <EmojiPick cat={cat} editable={!cat.is_archived} />
            <span
              className={clsx(
                "truncate",
                isChild ? "text-[13px]" : "text-[14px] font-semibold"
              )}
              style={{ color: isChild ? "var(--t-secondary)" : "var(--t-primary)" }}
            >
              {cat.title}
            </span>
            {cat.is_system && <Badge variant="neutral" size="sm">система</Badge>}
            {!cat.is_system && !cat.is_archived && (
              <Tooltip content="Переименовать">
                <button
                  onClick={startEdit}
                  className="opacity-0 group-hover/title:opacity-100 w-5 h-5 flex items-center justify-center rounded-md hover:bg-slate-100 dark:hover:bg-white/[0.08] transition-all"
                  style={{ color: "var(--t-faint)" }}
                >
                  <Pencil size={10} />
                </button>
              </Tooltip>
            )}
          </div>
        )}
      </div>

      {/* Сумма за текущий месяц */}
      {monthFact > 0 && (
        <span className="text-[12px] font-semibold tabular-nums ml-2 shrink-0" style={{ color: "var(--t-muted)" }}>
          {Math.round(monthFact).toLocaleString("ru-RU")} ₽
        </span>
      )}

      {/* Мобила: шит действий по тапу. Нажатия из портала всплывают по
          дереву React — не пускаем их до строки, иначе тап по фону снова
          откроет меню. */}
      {!cat.is_system && (
        <span className="contents" onClick={(e) => e.stopPropagation()}>
          <ActionSheet
            open={sheetOpen}
            onClose={() => setSheetOpen(false)}
            title={cat.title}
            actions={[
              ...(cat.category_type === "EXPENSE" && !cat.is_archived
                ? [{
                    label: cat.is_mandatory ? "Убрать «обязательная»" : "Пометить обязательной",
                    onClick: () => setMandatory({ categoryId: cat.category_id, value: !cat.is_mandatory }),
                  }, {
                    label: cat.is_regular ? "Убрать «регулярный платёж»" : "Пометить регулярным платежом",
                    onClick: () => setRegular({ categoryId: cat.category_id, value: !cat.is_regular }),
                  }]
                : []),
              ...(!cat.is_archived
                ? [
                    {
                      label: `Часть месяца: ${ownHalf ? HALF_RULE_LABEL[ownHalf].toLowerCase() : inheritedHalf ? "как группа" : "не задана"}`,
                      onClick: () => setHalfSheetOpen(true),
                    },
                    { label: "Переименовать", onClick: () => startEdit() },
                  ]
                : []),
              cat.is_archived
                ? { label: "Восстановить из архива", onClick: () => restore(cat.category_id) }
                : { label: "В архив", onClick: () => archive(cat.category_id), destructive: true },
            ]}
          />
          <ActionSheet
            open={halfSheetOpen}
            onClose={() => setHalfSheetOpen(false)}
            title="Часть месяца по умолчанию — месяц, не раскиданный руками, делится сам"
            actions={[
              ...HALF_OPTIONS.map((o) => ({
                label: (ownHalf === o ? "✓ " : "") + HALF_RULE_LABEL[o],
                onClick: () => setHalf({ categoryId: cat.category_id, value: o }),
              })),
              {
                label: (ownHalf === null ? "✓ " : "")
                  + (inheritedHalf ? `Как у группы · ${HALF_RULE_LABEL[inheritedHalf].toLowerCase()}` : "Не задано"),
                onClick: () => setHalf({ categoryId: cat.category_id, value: null }),
              },
            ]}
          />
        </span>
      )}

      {/* Actions (десктоп) */}
      {!cat.is_system && !editing && (
        <div className="hidden md:flex items-center gap-1 ml-2 shrink-0">
          {!cat.is_archived && <HalfDefaultPick cat={cat} inherited={inheritedHalf} />}
          {cat.category_type === "EXPENSE" && !cat.is_archived && (
            <Tooltip content={cat.is_mandatory ? "Обязательный расход — нажми, чтобы снять" : "Пометить как обязательный расход"}>
              <button
                onClick={() => setMandatory({ categoryId: cat.category_id, value: !cat.is_mandatory })}
                className={clsx(
                  "flex items-center gap-1 py-1 px-2 rounded-lg border text-[11px] transition-all",
                  cat.is_mandatory
                    ? "border-amber-400/40 bg-amber-500/10 text-amber-600 dark:text-amber-400"
                    : "border-slate-200 dark:border-white/[0.07] hover:bg-amber-500/10 hover:border-amber-500/20 hover:text-amber-600 dark:hover:text-amber-400"
                )}
                style={cat.is_mandatory ? undefined : { color: "var(--t-faint)" }}
              >
                <Lock size={11} />
                <span>{cat.is_mandatory ? "Обязательная" : "Обяз.?"}</span>
              </button>
            </Tooltip>
          )}
          {cat.category_type === "EXPENSE" && !cat.is_archived && (
            <Tooltip content={cat.is_regular ? "Регулярный платёж — нажми, чтобы снять" : "Пометить как регулярный платёж (для Статистики)"}>
              <button
                onClick={() => setRegular({ categoryId: cat.category_id, value: !cat.is_regular })}
                className={clsx(
                  "flex items-center gap-1 py-1 px-2 rounded-lg border text-[11px] transition-all",
                  cat.is_regular
                    ? "border-sky-400/40 bg-sky-500/10 text-sky-600 dark:text-sky-400"
                    : "border-slate-200 dark:border-white/[0.07] hover:bg-sky-500/10 hover:border-sky-500/20 hover:text-sky-600 dark:hover:text-sky-400"
                )}
                style={cat.is_regular ? undefined : { color: "var(--t-faint)" }}
              >
                <Repeat size={11} />
                <span>{cat.is_regular ? "Регулярный" : "Рег.?"}</span>
              </button>
            </Tooltip>
          )}
          {cat.is_archived ? (
            <button
              onClick={() => restore(cat.category_id)}
              className="flex items-center gap-1 py-1 px-2 rounded-lg border border-slate-200 dark:border-white/[0.07] text-[11px] hover:bg-emerald-500/10 hover:border-emerald-500/20 hover:text-emerald-600 dark:hover:text-emerald-400 transition-all"
              style={{ color: "var(--t-faint)" }}
              title="Восстановить"
            >
              <ArchiveRestore size={11} />
              <span>Восстановить</span>
            </button>
          ) : (
            <Popover
              open={archivePopoverOpen}
              onOpenChange={setArchivePopoverOpen}
              side="bottom"
              align="end"
              className="min-w-[240px] p-3"
              trigger={
                <button
                  className="flex items-center gap-1 py-1 px-2 rounded-lg border border-slate-200 dark:border-white/[0.07] text-[11px] hover:bg-red-500/10 hover:border-red-500/20 hover:text-red-600 dark:hover:text-red-400 transition-all"
                  style={{ color: "var(--t-faint)" }}
                  title="В архив"
                >
                  <Archive size={11} />
                  <span>В архив</span>
                </button>
              }
            >
              <p className="text-[13px] font-medium mb-3" style={{ color: "var(--t-primary)" }}>
                Архивировать «{cat.title}»?
              </p>
              <div className="flex justify-end gap-2">
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => setArchivePopoverOpen(false)}
                >
                  Отмена
                </Button>
                <Button
                  size="sm"
                  variant="destructive"
                  onClick={() => {
                    archive(cat.category_id);
                    setArchivePopoverOpen(false);
                  }}
                >
                  Архивировать
                </Button>
              </div>
            </Popover>
          )}
        </div>
      )}
    </div>
  );
}

// ── AddCategoryForm ──────────────────────────────────────────────────────────

function AddCategoryForm({
  activeTab,
  parents,
  onDone,
}: {
  activeTab: TabType;
  parents: FinCategory[];
  onDone: () => void;
}) {
  const [title, setTitle] = useState("");
  const [parentId, setParentId] = useState<number | null>(null);

  const { mutate: create, isPending } = useCreateCategory();

  function submit(e: React.FormEvent) {
    e.preventDefault();
    const t = title.trim();
    if (!t) return;
    create(
      { title: t, category_type: activeTab, parent_id: parentId },
      {
        onSuccess: () => {
          setTitle("");
          setParentId(null);
          onDone();
        },
      }
    );
  }

  return (
    <form
      onSubmit={submit}
      className="flex flex-col gap-2 px-4 py-3 bg-slate-50 dark:bg-white/[0.03] border-t border-slate-200 dark:border-white/[0.06]"
    >
      <div className="flex items-center gap-2">
        <Input
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder="Название категории"
          size="sm"
          className="flex-1"
          autoFocus
        />
        <Button
          type="submit"
          disabled={isPending || !title.trim()}
          variant="primary"
          size="sm"
          loading={isPending}
        >
          Добавить
        </Button>
        <Button
          type="button"
          onClick={onDone}
          variant="ghost"
          size="sm"
          iconOnly
        >
          <X size={13} />
        </Button>
      </div>

      {parents.length > 0 && (
        <div className="flex items-center gap-2">
          <span className="text-[11px] shrink-0" style={{ color: "var(--t-faint)" }}>
            Родительская:
          </span>
          <Select
            value={parentId ?? ""}
            onChange={(v) => setParentId(v ? Number(v) : null)}
            placeholder="— нет (корневая) —"
            options={[
              { value: "", label: "— нет (корневая) —" },
              ...parents.map((p) => ({ value: String(p.category_id), label: p.title })),
            ]}
          />
        </div>
      )}
    </form>
  );
}

// ── Page ─────────────────────────────────────────────────────────────────────


export default function CategoriesPage() {
  useTabSwipe(["/money", "/wallets", "/categories", "/goals", "/savings"], "/categories");
  const pathname = usePathname();
  const router = useRouter();
  const [activeTab, setActiveTab] = useState<TabType>("EXPENSE");
  const [includeArchived, setIncludeArchived] = useState(false);
  const [showAddForm, setShowAddForm] = useState(false);

  const { data, isLoading, isError } = useCategories(includeArchived);

  // Факт текущего месяца по категориям — полезная цифра справа в строке
  const now = new Date();
  // Поля — income_rows/expense_rows: сайт читал income_lines, которых сервер
  // не присылает, и цифра справа не показывалась никогда.
  const { data: budgetMonthData } = useQuery<Pick<Schemas["MonthBudgetOut"], "income_rows" | "expense_rows">>({
    queryKey: ["budget", now.getFullYear(), now.getMonth() + 1],
    queryFn: () => api.get(`/api/v2/budget?year=${now.getFullYear()}&month=${now.getMonth() + 1}`),
    staleTime: 60_000,
  });
  const monthFactMap = useMemo(() => {
    const m: Record<number, number> = {};
    for (const rows of [budgetMonthData?.income_rows, budgetMonthData?.expense_rows]) {
      for (const r of rows ?? []) {
        if (r.category_id != null) m[r.category_id] = Number(r.fact) || 0;
      }
    }
    return m;
  }, [budgetMonthData]);
  const allCats = data ?? [];

  const tabCats = allCats.filter((c) => c.category_type === activeTab);

  // Build hierarchy
  const parents = tabCats.filter((c) => c.parent_id === null);
  const childrenMap = new Map<number, FinCategory[]>();
  for (const c of tabCats) {
    if (c.parent_id !== null) {
      if (!childrenMap.has(c.parent_id)) childrenMap.set(c.parent_id, []);
      childrenMap.get(c.parent_id)!.push(c);
    }
  }

  // Orphaned children (parent not in current view)
  const parentIds = new Set(parents.map((p) => p.category_id));
  const orphans = tabCats.filter(
    (c) => c.parent_id !== null && !parentIds.has(c.parent_id) &&
      (includeArchived ? c.is_archived : !c.is_archived)
  );

  const activeParents = parents.filter((p) =>
    includeArchived ? p.is_archived : !p.is_archived
  );

  const expenseCount = allCats.filter(
    (c) => c.category_type === "EXPENSE" && !c.is_archived
  ).length;
  const incomeCount = allCats.filter(
    (c) => c.category_type === "INCOME" && !c.is_archived
  ).length;

  return (
    <>
      <PageHeader
        title="Деньги"
        tabs={
          <Tabs
            items={MONEY_TABS}
            active={moneyTabFor(pathname)}
            onChange={(id) => router.push(id)}
          />
        }
      />

      <main className="flex-1 p-3 md:p-6 w-full">

        {/* Tabs */}
        <div className="flex items-center gap-2 mb-4">
          <button
            onClick={() => { setActiveTab("EXPENSE"); setShowAddForm(false); }}
            className={clsx(
              "px-4 py-1.5 rounded-xl text-[13px] font-semibold border transition-all",
              activeTab === "EXPENSE"
                ? "bg-red-500/15 border-red-500/30 text-red-600 dark:text-red-400"
                : "bg-white dark:bg-white/[0.03] border-slate-200 dark:border-white/[0.07] hover:bg-slate-50 dark:hover:bg-white/[0.06]"
            )}
            style={{ color: activeTab !== "EXPENSE" ? "var(--t-secondary)" : undefined }}
          >
            Расходы
            <span className="ml-1.5 text-[11px] opacity-70">({expenseCount})</span>
          </button>
          <button
            onClick={() => { setActiveTab("INCOME"); setShowAddForm(false); }}
            className={clsx(
              "px-4 py-1.5 rounded-xl text-[13px] font-semibold border transition-all",
              activeTab === "INCOME"
                ? "bg-emerald-500/15 border-emerald-500/30 text-emerald-600 dark:text-emerald-400"
                : "bg-white dark:bg-white/[0.03] border-slate-200 dark:border-white/[0.07] hover:bg-slate-50 dark:hover:bg-white/[0.06]"
            )}
            style={{ color: activeTab !== "INCOME" ? "var(--t-secondary)" : undefined }}
          >
            Доходы
            <span className="ml-1.5 text-[11px] opacity-70">({incomeCount})</span>
          </button>

          <div className="ml-auto">
            <Switch
              checked={includeArchived}
              onChange={setIncludeArchived}
              label="Архивные"
              size="sm"
            />
          </div>
        </div>

        {/* List */}
        {isLoading && (
          <div className="space-y-px">
            {[...Array(6)].map((_, i) => (
              <Skeleton key={i} variant="rect" height={40} className="rounded mb-px" />
            ))}
          </div>
        )}

        {isError && (
          <p className="text-red-600/80 dark:text-red-400/70 text-sm text-center py-12">
            Не удалось загрузить категории
          </p>
        )}

        {/* Без overflow-hidden: меню в строках (часть месяца, «В архив») — не
            в портале, карточка обрезала бы их у нижних строк. Скругление
            подсветки — у крайних строк. */}
        {!isLoading && !isError && (
          <div className="bg-[var(--dash-card-bg)] border border-[var(--dash-card-border)] shadow-[var(--dash-card-shadow)] rounded-2xl [&>div:first-child>div:first-child]:rounded-t-2xl [&>:last-child]:rounded-b-2xl [&>div:last-child>div:last-child]:rounded-b-2xl">
            {activeParents.length === 0 && orphans.length === 0 ? (
              <div className="py-12 text-center text-sm" style={{ color: "var(--t-muted)" }}>
                Нет категорий
              </div>
            ) : (
              <>
                {activeParents.map((parent) => {
                  const children = childrenMap.get(parent.category_id) ?? [];
                  return (
                    <div key={parent.category_id}>
                      <CategoryRow cat={parent} isChild={false} monthFact={monthFactMap[parent.category_id]} />
                      {children.map((child) => (
                        <CategoryRow
                          key={child.category_id}
                          cat={child}
                          isChild={true}
                          monthFact={monthFactMap[child.category_id]}
                          inheritedHalf={parent.half_default ?? null}
                        />
                      ))}
                    </div>
                  );
                })}

                {orphans.map((c) => (
                  <CategoryRow key={c.category_id} cat={c} isChild={true} monthFact={monthFactMap[c.category_id]} />
                ))}
              </>
            )}

            {/* Add form or button — only when not viewing archived */}
            {!includeArchived && (
              showAddForm ? (
                <AddCategoryForm
                  activeTab={activeTab}
                  parents={parents.filter((p) => !p.is_archived)}
                  onDone={() => setShowAddForm(false)}
                />
              ) : (
                <button
                  onClick={() => setShowAddForm(true)}
                  className="w-full flex items-center gap-2 px-4 py-2.5 text-[13px] hover:bg-slate-50 dark:hover:bg-white/[0.03] transition-colors border-t border-slate-200 dark:border-white/[0.05]"
                  style={{ color: "var(--t-faint)" }}
                >
                  <Plus size={13} />
                  Добавить категорию
                </button>
              )
            )}
          </div>
        )}
      </main>
    </>
  );
}
