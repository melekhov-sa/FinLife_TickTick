"use client";

import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { clsx } from "clsx";
import { BottomSheet } from "@/components/ui/BottomSheet";
import { api } from "@/lib/api";
import { errorMessage } from "@/lib/formErrors";
import { parseAmount } from "@/lib/stats";
import { HALF_RULE_LABEL, halfOf, otherPart, partForSave, ruleFirst, type HalfRule } from "@/lib/budgetHalves";
import type { Schemas } from "@/types/contract";
import { fmt, type HalvesSplitTarget } from "./matrixShared";

/**
 * Разбивка плана статьи на 1-ю и 2-ю части месяца (бюджет по половинам).
 *
 * Сумма месяца не меняется: вводишь одну часть — вторая получает остаток.
 * План месяца можно поправить тут же — иначе ради новой суммы пришлось бы
 * выключать «По половинам». Дат у частей нет: что платить из какой
 * зарплаты, решает человек.
 *
 * У статьи может быть настройка «часть месяца» (1-я, 2-я, поровну) — своя
 * или группы. Пока части не трогали руками, они идут по ней. Разбивку руками
 * сохраняем, только если она отличается от настройки: совпала — месяц живёт
 * по настройке и сам пересчитается, когда поменяют план.
 */

const inputCls = "w-full rounded-lg px-3 py-2 text-[14px] tabular-nums";
const inputStyle = {
  background: "var(--app-card-bg)",
  border: "1px solid var(--app-border)",
  color: "var(--t-primary)",
};

/** Число для поля ввода: без пробелов, копейки — только если есть. */
const str = (n: number) => String(Math.round(n * 100) / 100);

export function HalvesSplitSheet({
  target,
  onClose,
}: {
  target: HalvesSplitTarget | null;
  onClose: () => void;
}) {
  const qc = useQueryClient();
  const key = target ? `${target.categoryId}:${target.kind}:${target.year}:${target.month}` : null;

  const [formFor, setFormFor] = useState<string | null>(null);
  const [total, setTotal] = useState("");
  const [part1, setPart1] = useState("");
  const [part2, setPart2] = useState("");
  const [undivided, setUndivided] = useState(false);
  /** Своя настройка статьи, как её выбрали в окне. */
  const [rule, setRule] = useState<HalfRule | null>(null);
  /** Части правили руками — настройка статьи их больше не двигает. */
  const [touched, setTouched] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  // Новое окно — поля заново (в рендере, без эффекта). Не разбитую статью
  // открывают, чтобы разбить, — сразу предлагаем поровну.
  if (key !== formFor) {
    setFormFor(key);
    if (target) {
      const t = target.plan;
      const eff = target.halfOwn ?? target.halfInherited;
      const first = target.part1 != null
        ? Math.min(Math.max(target.part1, 0), t)
        : eff ? ruleFirst(t, eff) : halfOf(t);
      setTotal(str(t));
      setPart1(str(first));
      setPart2(str(otherPart(t, first)));
      setUndivided(false);
      setRule(target.halfOwn);
      setTouched(target.part1 != null && !target.auto);
      setError(null);
    }
  }

  const totalNum = parseAmount(total);
  /** Действующая настройка: своя, иначе группы. */
  const effective = rule ?? target?.halfInherited ?? null;

  function showParts(t: number, first: number) {
    const a = Math.min(Math.max(first, 0), t);
    setPart1(str(a));
    setPart2(str(otherPart(t, a)));
  }

  function setFirst(first: number) {
    if (totalNum == null || totalNum < 0) return;
    showParts(totalNum, first);
    setUndivided(false);
    setTouched(true);
  }

  /** «Как в статье»: части снова по настройке. */
  function followRule() {
    if (!effective || totalNum == null || totalNum < 0) return;
    showParts(totalNum, ruleFirst(totalNum, effective));
    setUndivided(false);
    setTouched(false);
  }

  function pickRule(r: HalfRule | null) {
    setRule(r);
    const eff = r ?? target?.halfInherited ?? null;
    if (!eff) {
      // Настройку сняли, а месяц шёл по ней — он снова не разбит.
      if (!touched && target?.auto) setUndivided(true);
      return;
    }
    // «Не делить» у статьи с настройкой нет — месяц идёт по ней.
    setUndivided(false);
    if (!touched && totalNum != null && totalNum >= 0) showParts(totalNum, ruleFirst(totalNum, eff));
  }

  function onTotal(v: string) {
    setTotal(v);
    const t = parseAmount(v);
    if (t == null || t < 0) return;
    // Части по настройке — пересчитываем по ней. Раскиданы руками — 1-я
    // часть остаётся, разница уходит во 2-ю.
    if (!touched && effective) showParts(t, ruleFirst(t, effective));
    else showParts(t, parseAmount(part1) ?? 0);
  }

  function onPart1(v: string) {
    setPart1(v);
    setUndivided(false);
    setTouched(true);
    const a = parseAmount(v);
    if (a != null && totalNum != null) setPart2(str(otherPart(totalNum, a)));
  }

  function onPart2(v: string) {
    setPart2(v);
    setUndivided(false);
    setTouched(true);
    const b = parseAmount(v);
    if (b != null && totalNum != null) setPart1(str(otherPart(totalNum, b)));
  }

  async function save() {
    if (!target) return;
    const t = parseAmount(total);
    if (t == null || t < 0) {
      setError("План месяца — число не меньше нуля");
      return;
    }
    const a = parseAmount(part1);
    if (!undivided && (a == null || a < 0 || a > t)) {
      setError("1-я часть — от нуля до плана месяца");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      if (Math.abs(t - target.plan) >= 0.005) {
        // Вписанное руками = весь план − плановые операции (их правят отдельно).
        const manual = Math.round((t - target.planPlanned) * 100) / 100;
        if (manual < 0) {
          setError(`План месяца не может быть меньше плановых операций (${fmt(target.planPlanned)} ₽)`);
          return;
        }
        await api.post("/api/v2/budget/plan", {
          year: target.year,
          month: target.month,
          lines: [{
            category_id: target.categoryId,
            kind: target.kind,
            plan_amount: String(manual),
            note: target.note || null,
          }],
        });
      }
      const ruleChanged = rule !== target.halfOwn;
      if (ruleChanged) {
        const patch: Schemas["UpdateFinCategoryRequest"] = { half_default: rule };
        await api.patch(`/api/v2/fin-categories/${target.categoryId}`, patch);
      }
      const next = undivided || a == null ? null : partForSave(t, a, effective);
      // Ручной разбивки не было и не будет — писать нечего.
      const hadManual = target.part1 != null && !target.auto;
      if (next !== null || hadManual) {
        const body: Schemas["BudgetPlanSplitIn"] = {
          year: target.year,
          month: target.month,
          category_id: target.categoryId,
          kind: target.kind,
          plan_part1: next,
        };
        await api.post("/api/v2/budget/plan-split", body);
      }
      await qc.invalidateQueries({ queryKey: ["budget-matrix"] });
      if (ruleChanged) await qc.invalidateQueries({ queryKey: ["fin-categories"] });
      onClose();
    } catch (err) {
      setError(errorMessage(err, "Не удалось сохранить"));
    } finally {
      setSaving(false);
    }
  }

  function submit(e: React.FormEvent) {
    e.preventDefault();
    if (saving) return;
    void save();
  }

  const quick = [
    { label: "Поровну", on: () => totalNum != null && setFirst(halfOf(totalNum)) },
    { label: "Всё в 1-ю", on: () => totalNum != null && setFirst(totalNum) },
    { label: "Всё во 2-ю", on: () => setFirst(0) },
  ];

  const inherited = target?.halfInherited ?? null;
  const ruleOptions: { value: HalfRule | null; label: string }[] = [
    { value: null, label: inherited ? `Как у группы · ${HALF_RULE_LABEL[inherited].toLowerCase()}` : "Не задано" },
    { value: "FIRST", label: "1-я" },
    { value: "SECOND", label: "2-я" },
    { value: "EQUAL", label: "Поровну" },
  ];

  const chipStyle = (on: boolean) => on
    ? { border: "1px solid var(--app-accent)", background: "var(--app-accent-weak)", color: "var(--app-accent)" }
    : { border: "1px solid var(--app-border)", color: "var(--t-secondary)" };

  const hint = undivided
    ? "Статья останется одной суммой на весь месяц и не войдёт в «Свободно» по частям."
    : effective && !touched
      ? "Части — по настройке статьи: поменяешь план, и они пересчитаются сами."
      : effective
        ? "Раскидано руками — для этого месяца это важнее настройки статьи. «Как в статье» вернёт её."
        : "Вводишь одну часть — вторая получает остаток месяца. Потраченное сначала идёт из 1-й части, сверх неё — из 2-й.";

  return (
    <BottomSheet
      open={target !== null}
      onClose={onClose}
      title="По половинам"
      detent="half"
      onSubmit={submit}
      footer={
        <button
          type="submit"
          disabled={saving}
          className="w-full rounded-lg py-2.5 text-[14px] font-semibold text-white disabled:opacity-50"
          style={{ background: "var(--app-accent)" }}
        >
          {saving ? "Сохраняю…" : "Сохранить"}
        </button>
      }
    >
      {target && (
        <div className="space-y-4">
          <div>
            <p className="text-[15px] font-semibold" style={{ color: "var(--t-primary)" }}>
              {target.title}
            </p>
            <p className="text-[12px] mt-0.5" style={{ color: "var(--t-muted)" }}>
              {target.periodLabel}
            </p>
          </div>

          <label className="block">
            <span className="block text-[12px] mb-1" style={{ color: "var(--t-muted)" }}>
              План месяца
            </span>
            <input
              value={total}
              onChange={(e) => onTotal(e.target.value)}
              inputMode="decimal"
              className={inputCls + " font-semibold"}
              style={inputStyle}
            />
            {target.planPlanned > 0 && (
              <span className="block text-[11px] mt-1" style={{ color: "var(--t-faint)" }}>
                из них плановые операции — {fmt(target.planPlanned)} ₽
              </span>
            )}
          </label>

          <div className={clsx("grid grid-cols-2 gap-3 transition-opacity", undivided && "opacity-40")}>
            <label className="block">
              <span className="block text-[12px] mb-1" style={{ color: "var(--t-muted)" }}>1-я часть</span>
              <input
                value={part1}
                onChange={(e) => onPart1(e.target.value)}
                inputMode="decimal"
                className={inputCls}
                style={inputStyle}
              />
            </label>
            <label className="block">
              <span className="block text-[12px] mb-1" style={{ color: "var(--t-muted)" }}>2-я часть</span>
              <input
                value={part2}
                onChange={(e) => onPart2(e.target.value)}
                inputMode="decimal"
                className={inputCls}
                style={inputStyle}
              />
            </label>
          </div>

          <div className="flex flex-wrap gap-2">
            {quick.map((q) => (
              <button
                key={q.label}
                type="button"
                onClick={q.on}
                className="rounded-lg px-3 py-1.5 text-[12.5px] font-medium"
                style={{ border: "1px solid var(--app-border)", color: "var(--t-secondary)" }}
              >
                {q.label}
              </button>
            ))}
            {effective ? (
              <button
                type="button"
                onClick={followRule}
                aria-pressed={!touched}
                className="rounded-lg px-3 py-1.5 text-[12.5px] font-medium"
                style={chipStyle(!touched)}
              >
                Как в статье
              </button>
            ) : (
              <button
                type="button"
                onClick={() => setUndivided(true)}
                aria-pressed={undivided}
                className="rounded-lg px-3 py-1.5 text-[12.5px] font-medium"
                style={chipStyle(undivided)}
              >
                Не делить
              </button>
            )}
          </div>

          <p className="text-[11.5px] leading-snug" style={{ color: "var(--t-faint)" }}>
            {hint}
          </p>

          <div className="pt-3" style={{ borderTop: "1px solid var(--app-border)" }}>
            <span className="block text-[12px] mb-1.5" style={{ color: "var(--t-muted)" }}>
              По умолчанию для статьи
            </span>
            <div className="flex flex-wrap gap-2">
              {ruleOptions.map((o) => (
                <button
                  key={o.value ?? "none"}
                  type="button"
                  onClick={() => pickRule(o.value)}
                  aria-pressed={rule === o.value}
                  className="rounded-lg px-3 py-1.5 text-[12.5px] font-medium"
                  style={chipStyle(rule === o.value)}
                >
                  {o.label}
                </button>
              ))}
            </div>
            <p className="text-[11.5px] leading-snug mt-1.5" style={{ color: "var(--t-faint)" }}>
              Месяцы, которые не раскиданы руками, делятся по ней сами — и этот, и следующие.
            </p>
          </div>

          {error && (
            <p className="text-[12.5px]" style={{ color: "var(--c-danger-ink)" }}>{error}</p>
          )}
        </div>
      )}
    </BottomSheet>
  );
}
