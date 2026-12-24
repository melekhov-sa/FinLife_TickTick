"use client";

import { useState, useMemo } from "react";
import { useQuery, useQueryClient, useMutation } from "@tanstack/react-query";
import type { WalletItem, FinCategoryItem } from "@/types/api";
import { BottomSheet } from "@/components/ui/BottomSheet";
import { FormRow } from "@/components/ui/FormRow";
import { Select } from "@/components/ui/Select";
import type { SelectOption } from "@/components/ui/Select";
import { Button } from "@/components/primitives/Button";
import { Input } from "@/components/primitives/Input";
import { DateInput } from "@/components/primitives/DateInput";
import { X } from "lucide-react";
import { addChange, amountOnDate, resolveChangeAmount, type AmountChange } from "@/lib/amountSchedule";
import { api } from "@/lib/api";
import { sortWalletsByUsage } from "@/lib/walletOrder";
import { todayISO } from "@/lib/utils";

interface GoalOption {
  goal_id: number;
  title: string;
}

export interface PlannedOpTemplate {
  template_id: number;
  title: string;
  kind: string;
  amount: string | null;
  wallet_id: number | null;
  destination_wallet_id: number | null;
  category_id: number | null;
  from_goal_id: number | null;
  to_goal_id: number | null;
  active_until: string | null;
  /** График сумм: «с 1 января — 105 ₽». */
  amount_changes?: AmountChange[];
}

// После сохранения шаблона меняются суммы в плане, бюджете и на главной.
const AFFECTED = [
  "planned-ops", "planned-ops-upcoming", "plan", "plan-calendar", "dashboard",
  "budget-matrix", "budget", "budget-planned-ops", "stats", "budget-insights",
];

const fmtMoney = (n: number) => new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 2 }).format(n);
const longDateYear = (iso: string) =>
  new Date(`${iso}T00:00:00`).toLocaleDateString("ru-RU", { day: "numeric", month: "long", year: "numeric" });

/** Первое число следующего месяца — частая дата повышения цены. */
function firstOfNextMonth(): string {
  const [y, m] = todayISO().split("-").map(Number);
  return m === 12 ? `${y + 1}-01-01` : `${y}-${String(m + 1).padStart(2, "0")}-01`;
}

interface Props {
  /** null = create mode */
  template: PlannedOpTemplate | null;
  onClose: () => void;
}

type KindType = "INCOME" | "EXPENSE" | "TRANSFER";

const KIND_OPTIONS: SelectOption[] = [
  { value: "INCOME",   label: "Доход" },
  { value: "EXPENSE",  label: "Расход" },
  { value: "TRANSFER", label: "Перемещение" },
];

const FREQ_OPTIONS: SelectOption[] = [
  { value: "DAILY",   label: "Ежедневно" },
  { value: "WEEKLY",  label: "Еженедельно" },
  { value: "MONTHLY", label: "Ежемесячно" },
  { value: "YEARLY",  label: "Ежегодно" },
];

/** «Каждые 6 месяцев», «Каждые 2 недели» — подсказка под полем. */
function intervalHint(freq: string, n: number): string {
  const forms: Record<string, [string, string, string]> = {
    DAILY:   ["день", "дня", "дней"],
    WEEKLY:  ["неделю", "недели", "недель"],
    MONTHLY: ["месяц", "месяца", "месяцев"],
    YEARLY:  ["год", "года", "лет"],
  };
  const f = forms[freq] ?? forms.MONTHLY;
  if (n === 1) return `Каждый ${f[0]}`.replace("Каждый неделю", "Каждую неделю");
  const mod10 = n % 10;
  const mod100 = n % 100;
  const word = mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14) ? f[1] : f[2];
  return `Каждые ${n} ${word}`;
}

function fmtBalance(balance: string, currency: string): string {
  const n = parseFloat(balance);
  if (isNaN(n)) return balance;
  return new Intl.NumberFormat("ru-RU", { minimumFractionDigits: 0, maximumFractionDigits: 2 }).format(n) + " " + currency;
}

export function PlannedOpEditModal({ template, onClose }: Props) {
  const qc = useQueryClient();
  const isCreate = template === null;
  const [error, setError] = useState<string | null>(null);

  const [kind, setKind] = useState<KindType>((template?.kind as KindType) ?? "EXPENSE");
  const [title, setTitle] = useState(template?.title ?? "");
  const [amount, setAmount] = useState(template?.amount ?? "");
  const [freq, setFreq] = useState("MONTHLY");
  // Каждые N периодов: freq — единица, interval — сколько их.
  // «Каждые 6 месяцев» это MONTHLY + 6.
  const [repeatEvery, setRepeatEvery] = useState("1");
  const [activeFrom, setActiveFrom] = useState(() => todayISO());
  const [walletId, setWalletId] = useState<number | "">(template?.wallet_id ?? "");
  const [destWalletId, setDestWalletId] = useState<number | "">(template?.destination_wallet_id ?? "");
  const [categoryId, setCategoryId] = useState<number | "">(template?.category_id ?? "");
  const [fromGoalId, setFromGoalId] = useState<number | "">(template?.from_goal_id ?? "");
  const [toGoalId, setToGoalId] = useState<number | "">(template?.to_goal_id ?? "");
  const [activeUntil, setActiveUntil] = useState(template?.active_until ?? "");
  // График сумм правится здесь и уходит вместе с остальными полями по «Сохранить».
  const [changes, setChanges] = useState<AmountChange[]>(template?.amount_changes ?? []);
  const [newChangeDate, setNewChangeDate] = useState(firstOfNextMonth);
  const [newChangeAmount, setNewChangeAmount] = useState("");
  const [changeError, setChangeError] = useState<string | null>(null);
  const newChange = newChangeAmount.trim() && newChangeDate
    ? resolveChangeAmount(newChangeAmount, amount || null, changes, newChangeDate)
    : null;

  function addAmountChange() {
    if (!newChangeDate) { setChangeError("Выберите дату"); return; }
    const res = resolveChangeAmount(newChangeAmount, amount || null, changes, newChangeDate);
    if (res.error || res.amount === undefined) { setChangeError(res.error ?? "Проверьте сумму"); return; }
    setChanges(addChange(changes, { effective_from: newChangeDate, amount: String(res.amount) }));
    setNewChangeAmount("");
    setChangeError(null);
  }

  const isTransfer = kind === "TRANSFER";

  const { data: wallets } = useQuery<WalletItem[]>({
    queryKey: ["wallets"],
    queryFn: () => api.get<WalletItem[]>("/api/v2/wallets"),
    staleTime: 60_000,
  });

  const { data: finCats } = useQuery<FinCategoryItem[]>({
    queryKey: ["fin-categories"],
    queryFn: () => api.get<FinCategoryItem[]>("/api/v2/fin-categories"),
    staleTime: 5 * 60_000,
    enabled: !isTransfer,
  });

  const { data: goals } = useQuery<GoalOption[]>({
    queryKey: ["goals"],
    queryFn: () => api.get<GoalOption[]>("/api/v2/goals"),
    staleTime: 5 * 60_000,
    enabled: isTransfer,
  });

  const selectedFromWallet = (wallets ?? []).find((w) => w.wallet_id === walletId);
  const selectedToWallet = (wallets ?? []).find((w) => w.wallet_id === destWalletId);
  const showFromGoal = isTransfer && selectedFromWallet?.wallet_type === "SAVINGS";
  const showToGoal = isTransfer && selectedToWallet?.wallet_type === "SAVINGS";

  // Частые кошельки наверх — иначе нужный приходится искать в длинном списке.
  const rankedWallets = useMemo(() => sortWalletsByUsage(wallets ?? []), [wallets]);

  const allWalletOptions: SelectOption[] = useMemo(() => [
    { value: "", label: "— кошелёк —" },
    ...rankedWallets.map((w) => ({ value: String(w.wallet_id), label: `${w.title} · ${fmtBalance(w.balance, w.currency)}` })),
  ], [rankedWallets]);

  const expenseWalletOptions: SelectOption[] = useMemo(() => [
    { value: "", label: "— кошелёк —" },
    ...rankedWallets.filter((w) => w.wallet_type !== "SAVINGS").map((w) => ({
      value: String(w.wallet_id),
      label: `${w.title} · ${fmtBalance(w.balance, w.currency)}`,
    })),
  ], [rankedWallets]);

  const categoryOptions: SelectOption[] = useMemo(() => {
    const opts: SelectOption[] = [{ value: "", label: "— без категории —" }];
    const forType = (finCats ?? []).filter((c) => c.category_type === kind);
    forType.sort((a, b) => a.title.localeCompare(b.title, "ru"));
    forType.forEach((c) => opts.push({ value: String(c.category_id), label: c.title }));
    return opts;
  }, [finCats, kind]);

  const goalOptions: SelectOption[] = useMemo(() => [
    { value: "", label: "— без цели —" },
    ...(goals ?? []).map((g) => ({ value: String(g.goal_id), label: g.title })),
  ], [goals]);

  function extractErrorMessage(err: unknown): string {
    const msg = err instanceof Error ? err.message : "";
    const match = msg.match(/API error \d+: ([\s\S]*)/);
    if (match) {
      try { return JSON.parse(match[1])?.detail ?? match[1]; } catch { return match[1]; }
    }
    return msg || "Не удалось сохранить шаблон";
  }

  const { mutate: saveEdit, isPending: pendingEdit } = useMutation({
    mutationFn: (body: Record<string, unknown>) =>
      api.patch(`/api/v2/planned-ops/${template?.template_id}`, body),
    onSuccess: () => {
      for (const key of AFFECTED) qc.invalidateQueries({ queryKey: [key] });
      onClose();
    },
    onError: (err) => setError(extractErrorMessage(err)),
  });

  const { mutate: saveCreate, isPending: pendingCreate } = useMutation({
    mutationFn: (body: Record<string, unknown>) =>
      api.post("/api/v2/planned-ops", body),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["planned-ops"] });
      qc.invalidateQueries({ queryKey: ["planned-ops-upcoming"] });
      onClose();
    },
    onError: (err) => setError(extractErrorMessage(err)),
  });

  const isPending = pendingEdit || pendingCreate;

  function handleSave() {
    if (!title.trim()) return;

    if (isCreate) {
      const body: Record<string, unknown> = {
        kind,
        title: title.trim(),
        amount: amount || null,
        freq,
        interval: Math.max(1, Number(repeatEvery) || 1),
        active_from: activeFrom || undefined,
        active_until: activeUntil || null,
        category_id: categoryId || null,
      };
      if (isTransfer) {
        body.wallet_id = walletId || null;
        body.destination_wallet_id = destWalletId || null;
        body.from_goal_id = fromGoalId || null;
        body.to_goal_id = toGoalId || null;
      } else {
        body.wallet_id = walletId || null;
      }
      saveCreate(body);
    } else {
      const body: Record<string, unknown> = {
        title: title.trim(),
        amount: amount || null,
        active_until: activeUntil || null,
        category_id: categoryId || null,
        amount_changes: changes,
      };
      if (isTransfer) {
        body.wallet_id = walletId || null;
        body.destination_wallet_id = destWalletId || null;
        body.from_goal_id = fromGoalId || null;
        body.to_goal_id = toGoalId || null;
      } else {
        body.wallet_id = walletId || null;
      }
      saveEdit(body);
    }
  }

  const footer = (
    <div className="flex gap-2.5">
      <Button variant="primary" size="md" fullWidth loading={isPending} onClick={handleSave}>
        {isCreate ? "Создать" : "Сохранить"}
      </Button>
      <Button variant="secondary" size="md" onClick={onClose} className="hidden md:inline-flex">
        Отмена
      </Button>
    </div>
  );

  return (
    <BottomSheet
      open
      onClose={onClose}
      title={isCreate ? "Новый шаблон" : "Редактировать шаблон"}
      footer={footer}
    >
      <div className="space-y-3 md:space-y-4">
        {error && (
          <p className="text-sm text-red-500 dark:text-red-400 bg-red-50 dark:bg-red-500/10 border border-red-200 dark:border-red-500/20 rounded-xl px-3 py-2.5">
            {error}
          </p>
        )}

        {/* Kind — create mode only */}
        {isCreate && (
          <FormRow label="Тип" required>
            <Select
              value={kind}
              onChange={(v) => {
                setKind(v as KindType);
                setWalletId("");
                setDestWalletId("");
                setCategoryId("");
                setFromGoalId("");
                setToGoalId("");
              }}
              options={KIND_OPTIONS}
            />
          </FormRow>
        )}

        <FormRow label="Название" required>
          <Input
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Название операции"
            autoFocus={isCreate}
          />
        </FormRow>

        <FormRow
          label="Сумма"
          hint={
            isCreate || changes.length === 0
              ? (isCreate ? "Необязательно — можно указать позже" : "Меняет сумму всех платежей. Чтобы с даты — «Изменения суммы» ниже.")
              : "До первого изменения суммы — ниже."
          }
        >
          <Input
            type="number"
            step="0.01"
            min="0"
            value={amount}
            onChange={(e) => { setAmount(e.target.value); setError(null); }}
            placeholder="не указана"
            tabular
          />
        </FormRow>

        {!isCreate && (
          <FormRow
            label="Изменения суммы"
            error={changeError}
            hint="С даты — новая сумма для всех платежей с этой даты; раньше всё как было. Можно прибавкой: +5."
          >
            {changes.length > 0 && (
              <ul className="mb-2 rounded-xl overflow-hidden" style={{ border: "1px solid var(--app-border)" }}>
                {changes.map((c, i) => {
                  const before = amountOnDate(amount || null, changes.slice(0, i), c.effective_from);
                  const delta = before !== null ? Number(c.amount) - before : null;
                  return (
                    <li key={c.effective_from} className="flex items-center gap-2 px-3 py-2 border-t first:border-t-0" style={{ borderColor: "var(--app-border)" }}>
                      <span className="flex-1 text-[13px]" style={{ color: "var(--t-primary)" }}>
                        с {longDateYear(c.effective_from)} — <b className="tabular-nums">{fmtMoney(Number(c.amount))} ₽</b>
                        {delta !== null && delta !== 0 && (
                          <span className="ml-1 text-[12px] tabular-nums" style={{ color: "var(--t-faint)" }}>
                            ({delta > 0 ? "+" : "−"}{fmtMoney(Math.abs(delta))})
                          </span>
                        )}
                      </span>
                      <button
                        type="button"
                        onClick={() => setChanges(changes.filter((x) => x.effective_from !== c.effective_from))}
                        className="w-6 h-6 flex items-center justify-center rounded-md hover:bg-slate-100 dark:hover:bg-white/[0.08]"
                        style={{ color: "var(--t-faint)" }}
                        aria-label={`Убрать изменение с ${longDateYear(c.effective_from)}`}
                      >
                        <X size={13} />
                      </button>
                    </li>
                  );
                })}
              </ul>
            )}
            <div className="grid grid-cols-[1fr_auto] gap-2 items-start">
              <div className="col-span-2">
                <DateInput value={newChangeDate} onChange={(v) => { setNewChangeDate(v); setChangeError(null); }} />
              </div>
              <Input
                value={newChangeAmount}
                onChange={(e) => { setNewChangeAmount(e.target.value); setChangeError(null); }}
                onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); addAmountChange(); } }}
                inputMode="decimal"
                placeholder="+5 или 120"
                className="min-w-0"
                tabular
                aria-label="Новая сумма или прибавка"
              />
              <Button type="button" variant="secondary" size="md" onClick={addAmountChange}>
                Добавить
              </Button>
            </div>
            {newChange?.amount !== undefined && /^[+\-\u2212]/.test(newChangeAmount.trim()) && (
              <p className="text-[11px] mt-1 tabular-nums" style={{ color: "var(--t-faint)" }}>
                Станет {fmtMoney(newChange.amount)} ₽
              </p>
            )}
          </FormRow>
        )}

        {/* Freq — create mode only */}
        {isCreate && (
          <FormRow label="Периодичность" required>
            <div className="flex gap-2">
              <Select
                value={freq}
                onChange={(v) => setFreq(v as string)}
                options={FREQ_OPTIONS}
                className="flex-1"
              />
              <Input
                type="number"
                min={1}
                value={repeatEvery}
                onChange={(e) => setRepeatEvery(e.target.value)}
                className="w-20 text-center"
                aria-label="Каждые N периодов"
              />
            </div>
            <p className="text-[11px] mt-1" style={{ color: "var(--t-faint)" }}>
              {intervalHint(freq, Math.max(1, Number(repeatEvery) || 1))}
            </p>
          </FormRow>
        )}

        {isTransfer ? (
          <>
            <FormRow label="Откуда">
              <Select
                value={walletId}
                onChange={(v) => { setWalletId(v ? Number(v) : ""); setFromGoalId(""); }}
                options={allWalletOptions}
                placeholder="— кошелёк —"
              />
            </FormRow>
            {showFromGoal && (
              <FormRow label="Цель (откуда)">
                <Select
                  value={fromGoalId}
                  onChange={(v) => setFromGoalId(v ? Number(v) : "")}
                  options={goalOptions}
                  placeholder="— без цели —"
                />
              </FormRow>
            )}
            <FormRow label="Куда">
              <Select
                value={destWalletId}
                onChange={(v) => { setDestWalletId(v ? Number(v) : ""); setToGoalId(""); }}
                options={allWalletOptions}
                placeholder="— кошелёк —"
              />
            </FormRow>
            {showToGoal && (
              <FormRow label="Цель (куда)">
                <Select
                  value={toGoalId}
                  onChange={(v) => setToGoalId(v ? Number(v) : "")}
                  options={goalOptions}
                  placeholder="— без цели —"
                />
              </FormRow>
            )}
          </>
        ) : (
          <>
            <FormRow label="Кошелёк">
              <Select
                value={walletId}
                onChange={(v) => setWalletId(v ? Number(v) : "")}
                options={kind === "EXPENSE" ? expenseWalletOptions : allWalletOptions}
                placeholder="— кошелёк —"
              />
            </FormRow>
            <FormRow label="Категория">
              <Select
                value={categoryId}
                onChange={(v) => setCategoryId(v ? Number(v) : "")}
                options={categoryOptions}
                placeholder="— без категории —"
                searchable
              />
            </FormRow>
          </>
        )}

        {/* Active from — create mode only */}
        {isCreate && (
          <FormRow label="Начало">
            <Input
              type="date"
              value={activeFrom}
              onChange={(e) => setActiveFrom(e.target.value)}
            />
          </FormRow>
        )}

        <FormRow label="Действует до">
          <Input
            type="date"
            value={activeUntil}
            onChange={(e) => setActiveUntil(e.target.value)}
          />
        </FormRow>

      </div>
    </BottomSheet>
  );
}
