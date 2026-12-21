"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Search, Check, Plus } from "lucide-react";
import { api } from "@/lib/api";
import { BottomSheet } from "@/components/ui/BottomSheet";
import { Button } from "@/components/primitives/Button";
import type { CollectionCategory } from "@/types/api";

/**
 * «Есть ли у меня это?» — проверка перед покупкой.
 *
 * Вопрос возникает в магазине, а не дома, поэтому ответ должен быть
 * коротким: уже есть — покажем, какие именно; нет — сразу кнопка
 * добавить, с подставленным тем, что набрали. Иначе проверка и
 * добавление были бы двумя разными походами по интерфейсу.
 */

export interface CheckMatch {
  item_id: number;
  title: string;
  subtitle: string | null;
  category_id: number;
  category_name: string;
  image_url: string | null;
}

export interface CheckCard {
  card_id: string;
  name: string;
  set_name: string;
  number: string;
  rarity: string | null;
  image_url_small: string | null;
  owned_count: number;
}

interface CheckResult {
  query: string;
  matches: CheckMatch[];
  cards: CheckCard[];
}

export function CheckPresenceSheet({
  categories,
  initialCategoryId,
  onClose,
  onAdd,
}: {
  categories: CollectionCategory[];
  initialCategoryId?: number;
  onClose: () => void;
  /** Ничего не нашлось — заводим предмет, не теряя набранного. */
  onAdd: (categoryId: number, prefill: { name?: string; card?: CheckCard }) => void;
}) {
  const [categoryId, setCategoryId] = useState<number | "">(initialCategoryId ?? "");
  const [query, setQuery] = useState("");

  const trimmed = query.trim();
  const enabled = trimmed.length >= 2;

  const { data, isFetching } = useQuery<CheckResult>({
    queryKey: ["collection-check", trimmed, categoryId],
    queryFn: () =>
      api.get<CheckResult>(
        `/api/v2/collection/check?q=${encodeURIComponent(trimmed)}` +
          (categoryId ? `&category_id=${categoryId}` : ""),
      ),
    enabled,
  });

  const matches = data?.matches ?? [];
  const cards = data?.cards ?? [];
  // Пустой ответ и «ещё не искали» — разные вещи: во втором случае
  // «такого нет» было бы враньём.
  const answered = enabled && !isFetching && data?.query === trimmed;
  const targetCategory = categoryId || categories[0]?.id;

  return (
    <BottomSheet open title="Есть ли у меня?" onClose={onClose}>
      <div className="space-y-4">
        {categories.length > 1 && (
          <div className="flex gap-1.5 flex-wrap">
            <FolderChip active={categoryId === ""} onClick={() => setCategoryId("")}>
              Везде
            </FolderChip>
            {categories.map((c) => (
              <FolderChip
                key={c.id}
                active={categoryId === c.id}
                onClick={() => setCategoryId(c.id)}
              >
                {c.emoji ? `${c.emoji} ` : ""}{c.name}
              </FolderChip>
            ))}
          </div>
        )}

        <div className="relative">
          <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2" style={{ color: "var(--t-faint)" }} />
          <input
            autoFocus
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Название, номер, серия…"
            className="w-full rounded-xl pl-9 pr-3 h-11 text-[14px] outline-none border focus:border-[var(--app-accent)]"
            style={{ background: "var(--app-card-bg)", borderColor: "var(--app-border)", color: "var(--t-primary)" }}
          />
        </div>

        {!enabled && (
          <p className="text-[12px]" style={{ color: "var(--t-faint)" }}>
            Наберите хотя бы две буквы.
          </p>
        )}

        {answered && matches.length > 0 && (
          <div className="space-y-2">
            <p className="text-[13px] font-semibold" style={{ color: "var(--c-success-ink)" }}>
              Уже есть: {matches.length}
            </p>
            <div className="space-y-1">
              {matches.map((m) => (
                <div
                  key={m.item_id}
                  className="flex items-center gap-2.5 rounded-xl px-3 py-2"
                  style={{ background: "var(--app-card-bg)" }}
                >
                  <Check size={14} className="shrink-0" style={{ color: "var(--c-success-ink)" }} />
                  <div className="min-w-0 flex-1">
                    <p className="text-[13px] truncate" style={{ color: "var(--t-primary)" }}>{m.title}</p>
                    {m.subtitle && (
                      <p className="text-[11px] truncate" style={{ color: "var(--t-faint)" }}>{m.subtitle}</p>
                    )}
                  </div>
                  <span className="text-[11px] shrink-0" style={{ color: "var(--t-faint)" }}>
                    {m.category_name}
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}

        {answered && matches.length === 0 && (
          <div className="rounded-xl px-3 py-3" style={{ background: "var(--app-accent-weak)" }}>
            <p className="text-[13px] font-semibold" style={{ color: "var(--t-primary)" }}>
              Такого нет
            </p>
            <p className="text-[12px] mt-0.5" style={{ color: "var(--t-muted)" }}>
              {categoryId ? "В этой папке ничего похожего." : "Ни в одной папке ничего похожего."}
            </p>
            {targetCategory && (
              <Button
                size="sm"
                className="mt-2.5"
                onClick={() => onAdd(targetCategory, { name: trimmed })}
              >
                <Plus size={14} className="mr-1" />
                Добавить в коллекцию
              </Button>
            )}
          </div>
        )}

        {answered && cards.length > 0 && (
          <div className="space-y-2">
            <p className="text-[11px] font-semibold uppercase tracking-wide" style={{ color: "var(--t-faint)" }}>
              Карточки из каталога
            </p>
            <div className="space-y-1">
              {cards.map((c) => (
                <button
                  key={c.card_id}
                  type="button"
                  onClick={() => targetCategory && onAdd(targetCategory, { card: c })}
                  className="w-full flex items-center gap-2.5 rounded-xl px-3 py-2 text-left transition-colors hover:bg-[var(--app-accent-weak)]"
                  style={{ background: "var(--app-card-bg)" }}
                >
                  {c.image_url_small && (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img src={c.image_url_small} alt="" className="w-7 h-10 object-cover rounded shrink-0" />
                  )}
                  <div className="min-w-0 flex-1">
                    <p className="text-[13px] truncate" style={{ color: "var(--t-primary)" }}>{c.name}</p>
                    <p className="text-[11px] truncate" style={{ color: "var(--t-faint)" }}>
                      {c.set_name} · №{c.number}{c.rarity ? ` · ${c.rarity}` : ""}
                    </p>
                  </div>
                  <span
                    className="text-[11px] font-semibold px-2 py-0.5 rounded-full shrink-0"
                    style={
                      c.owned_count > 0
                        ? { background: "var(--c-success-bg)", color: "var(--c-success-ink)" }
                        : { background: "var(--app-border)", color: "var(--t-muted)" }
                    }
                  >
                    {c.owned_count > 0 ? `есть · ${c.owned_count}` : "нет"}
                  </span>
                </button>
              ))}
            </div>
          </div>
        )}
      </div>
    </BottomSheet>
  );
}

function FolderChip({
  active, onClick, children,
}: { active: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="px-2.5 py-1 rounded-lg text-[12px] font-medium transition-colors"
      style={
        active
          ? { background: "var(--app-accent)", color: "#fff" }
          : { background: "var(--app-card-bg)", color: "var(--t-muted)" }
      }
    >
      {children}
    </button>
  );
}
