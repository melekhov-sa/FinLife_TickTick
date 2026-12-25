"use client";

import { useState, useEffect } from "react";
import { X, Search, Star } from "lucide-react";
import { useCreateMedia, useUpdateMedia, useLookupMedia, type MediaEntry, type LookupResult } from "@/hooks/useMedia";
import { api } from "@/lib/api";
import { useKeyboardInset } from "@/lib/useKeyboardInset";
import { todayISO } from "@/lib/utils";
import { useSyncOnChange } from "@/hooks/useSyncOnChange";

type MediaType = "movie" | "series";
type Status = "want" | "in_progress" | "done";

const TYPE_LABELS: Record<MediaType, string> = {
  movie: "Фильм", series: "Сериал",
};

const STATUS_LABELS: Record<Status, string> = {
  want: "Хочу", in_progress: "В процессе", done: "Завершено",
};

interface Props {
  entry?: MediaEntry;
  defaultType?: MediaType;
  onClose: () => void;
}

function StarRating({ value, onChange }: { value: number; onChange: (v: number) => void }) {
  const [hovered, setHovered] = useState(0);
  return (
    <div className="flex gap-0.5">
      {[1, 2, 3, 4, 5].map((n) => (
        <button
          key={n}
          type="button"
          onMouseEnter={() => setHovered(n)}
          onMouseLeave={() => setHovered(0)}
          onClick={() => onChange(value === n ? 0 : n)}
          className="transition-colors"
        >
          <Star
            size={20}
            className={(hovered || value) >= n ? "text-amber-400 fill-amber-400" : "text-slate-300 dark:text-white/20"}
          />
        </button>
      ))}
    </div>
  );
}

export function MediaModal({ entry, defaultType = "movie", onClose }: Props) {
  const { inset: kbInset } = useKeyboardInset();
  const isEdit = !!entry;
  const [type, setType] = useState<MediaType>((entry?.media_type as MediaType) ?? defaultType);
  const [query, setQuery] = useState(entry?.title ?? "");
  const [selected, setSelected] = useState<{ title: string; author: string | null; cover_url: string | null; kp_id?: number | null } | null>(
    entry ? { title: entry.title, author: entry.author, cover_url: entry.cover_url, kp_id: entry.kp_id } : null,
  );
  const [status, setStatus] = useState<Status>((entry?.status as Status) ?? "want");
  const [rating, setRating] = useState(entry?.rating ?? 0);
  const [note, setNote] = useState(entry?.note ?? "");
  const [releaseDate, setReleaseDate] = useState(entry?.release_date ?? "");
  // Сколько серий и как часто. Из этого раскладываются события: по
  // одному на серию, и каждое ждёт, пока его отметят.
  const [episodesTotal, setEpisodesTotal] = useState(
    entry?.episodes_total ? String(entry.episodes_total) : "",
  );
  const [episodesEvery, setEpisodesEvery] = useState<"week" | "day">(
    (entry?.episodes_every as "week" | "day") ?? "week",
  );
  const [releaseDateSource, setReleaseDateSource] = useState<string | null>(entry?.release_date_source ?? null);
  // Дата премьеры догружается с Кинопоиска при открытии (эффект ниже) —
  // индикатор загрузки включён с первого кадра.
  const [kpLoading, setKpLoading] = useState(
    () => !!isEdit && !!entry?.kp_id && !entry.release_date && ["movie", "series"].includes(type),
  );

  const { data: suggestions, isFetching } = useLookupMedia(type, query);
  const { mutate: create, isPending: isCreating } = useCreateMedia();
  const { mutate: update, isPending: isUpdating } = useUpdateMedia();
  const isPending = isCreating || isUpdating;

  useSyncOnChange([type, isEdit], () => {
    if (!isEdit) { setSelected(null); setReleaseDate(""); setReleaseDateSource(null); }
  });

  // When editing an existing entry that has kp_id but no release date, fetch on mount
  useEffect(() => {
    if (!isEdit || !entry?.kp_id || entry.release_date || !["movie","series"].includes(type)) return;
    api.get<{ premiere_ru: string | null; premiere_world: string | null }>(
      `/api/v2/media/kp-premiere?kp_id=${entry.kp_id}`
    ).then((d) => {
      if (d.premiere_ru) { setReleaseDate(d.premiere_ru); setReleaseDateSource("ru"); }
      else if (d.premiere_world) { setReleaseDate(d.premiere_world); setReleaseDateSource("world"); }
    }).catch(() => {}).finally(() => setKpLoading(false));
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function handleSelect(s: LookupResult) {
    setSelected({ title: s.title, author: s.author, cover_url: s.cover_url, kp_id: s.kp_id });
    setQuery(s.title);

    if (s.kp_id && (type === "movie" || type === "series")) {
      setKpLoading(true);
      try {
        const d = await api.get<{ premiere_ru: string | null; premiere_world: string | null }>(
          `/api/v2/media/kp-premiere?kp_id=${s.kp_id}`
        );
        if (d.premiere_ru) { setReleaseDate(d.premiere_ru); setReleaseDateSource("ru"); }
        else if (d.premiere_world) { setReleaseDate(d.premiere_world); setReleaseDateSource("world"); }
      } catch {}
      setKpLoading(false);
    }
  }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const title = selected?.title || query.trim();
    if (!title) return;

    // Автор, обложка и привязка к Кинопоиску — от фильма из подсказок. Ввод
    // названия руками выбор сбрасывает; при правке (исправить опечатку) это
    // не должно стирать обложку и kp_id — тогда их просто не шлём.
    const picked = selected || !isEdit
      ? { author: selected?.author ?? null, cover_url: selected?.cover_url ?? null, kp_id: selected?.kp_id ?? null }
      : {};
    const payload = {
      media_type: type,
      title,
      ...picked,
      status,
      rating: rating || null,
      note: note.trim() || null,
      release_date: releaseDate || null,
      release_date_source: releaseDate ? releaseDateSource : null,
      episodes_total: type === "series" ? Number(episodesTotal) || 1 : 1,
      episodes_every: type === "series" ? episodesEvery : null,
      finished_at: status === "done" ? todayISO() : null,
    };

    if (isEdit) {
      update({ id: entry.id, ...payload }, { onSuccess: onClose });
    } else {
      create(payload, { onSuccess: onClose });
    }
  }

  const showSuggestions = !selected && query.length >= 2 && suggestions && suggestions.length > 0;

  const inputCls = "w-full rounded-xl border px-3 py-2 text-[14px] outline-none focus:border-[var(--app-accent)]";
  const inputStyle = { borderColor: "color-mix(in srgb, var(--app-accent) 25%, transparent)", background: "var(--t-input-bg, transparent)", color: "var(--t-primary)" };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4" style={{ paddingBottom: kbInset }}>
      <div className="absolute inset-0 bg-black/40 backdrop-blur-sm" onClick={onClose} />
      <div className="relative w-full max-w-md rounded-2xl shadow-2xl p-5 max-h-[calc(100dvh-48px)] overflow-y-auto overscroll-contain" style={{ background: "var(--app-sheet-bg)" }}>
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-[17px] font-bold" style={{ color: "var(--t-primary)" }}>
            {isEdit ? "Редактировать" : "Добавить"}
          </h2>
          <button onClick={onClose} className="w-7 h-7 flex items-center justify-center rounded-lg hover:bg-slate-100 dark:hover:bg-white/[0.08]">
            <X size={16} style={{ color: "var(--t-faint)" }} />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-3">
          {!isEdit && (
            <div className="grid grid-cols-4 gap-1.5">
              {(["movie", "series"] as MediaType[]).map((t) => (
                <button
                  key={t}
                  type="button"
                  onClick={() => setType(t)}
                  className={`py-1.5 rounded-xl text-[12px] font-medium border transition-colors ${
                    type === t ? "bg-[var(--app-accent)] border-[var(--app-accent)] text-white" : "border-slate-200 dark:border-white/[0.12]"
                  }`}
                  style={type !== t ? { color: "var(--t-muted)" } : undefined}
                >
                  {TYPE_LABELS[t]}
                </button>
              ))}
            </div>
          )}

          <div className="relative">
            <label className="block text-[12px] font-medium mb-1" style={{ color: "var(--t-muted)" }}>
              Название *
            </label>
            <div className="relative">
              <input
                value={query}
                onChange={(e) => { setQuery(e.target.value); setSelected(null); }}
                placeholder={`Поиск ${TYPE_LABELS[type].toLowerCase()}…`}
                className={inputCls + " pr-8"}
                style={inputStyle}
                required={!selected}
              />
              {isFetching && (
                <div className="absolute right-2.5 top-1/2 -translate-y-1/2 w-3.5 h-3.5 border-2 border-[var(--app-accent)] border-t-transparent rounded-full animate-spin" />
              )}
              {!isFetching && <Search size={13} className="absolute right-2.5 top-1/2 -translate-y-1/2" style={{ color: "var(--t-faint)" }} />}
            </div>

            {showSuggestions && (
              <div
                className="absolute top-full mt-1 left-0 right-0 z-10 rounded-xl border shadow-lg overflow-hidden"
                style={{ background: "var(--app-sheet-bg)", borderColor: "var(--app-border)" }}
              >
                {suggestions.map((s, i) => (
                  <button
                    key={i}
                    type="button"
                    onClick={() => handleSelect(s)}
                    className="w-full flex items-center gap-2.5 px-3 py-2 text-left hover:bg-slate-50 dark:hover:bg-white/[0.06] transition-colors"
                  >
                    {s.cover_url ? (
                      <img src={s.cover_url} alt="" className="w-8 h-10 object-cover rounded flex-shrink-0" />
                    ) : (
                      <div className="w-8 h-10 rounded flex-shrink-0 bg-slate-100 dark:bg-white/[0.08]" />
                    )}
                    <div className="min-w-0">
                      <p className="text-[13px] font-medium truncate" style={{ color: "var(--t-primary)" }}>{s.title}</p>
                      {s.author && <p className="text-[11px] truncate" style={{ color: "var(--t-faint)" }}>{s.author}</p>}
                    </div>
                  </button>
                ))}
              </div>
            )}
          </div>

          {selected?.cover_url && (
            <div className="flex items-center gap-3">
              <img src={selected.cover_url} alt="" className="w-12 h-16 object-cover rounded-lg flex-shrink-0" />
              <div className="min-w-0">
                <p className="text-[13px] font-semibold truncate" style={{ color: "var(--t-primary)" }}>{selected.title}</p>
                {selected.author && <p className="text-[12px]" style={{ color: "var(--t-faint)" }}>{selected.author}</p>}
              </div>
              <button type="button" onClick={() => { setSelected(null); setQuery(""); }} className="ml-auto shrink-0">
                <X size={13} style={{ color: "var(--t-faint)" }} />
              </button>
            </div>
          )}

          <div>
            <label className="block text-[12px] font-medium mb-1" style={{ color: "var(--t-muted)" }}>Статус</label>
            <div className="flex gap-1.5">
              {(["want", "in_progress", "done"] as Status[]).map((s) => (
                <button
                  key={s}
                  type="button"
                  onClick={() => setStatus(s)}
                  className={`flex-1 py-1.5 rounded-xl text-[12px] font-medium border transition-colors ${
                    status === s ? "bg-[var(--app-accent)] border-[var(--app-accent)] text-white" : "border-slate-200 dark:border-white/[0.12]"
                  }`}
                  style={status !== s ? { color: "var(--t-muted)" } : undefined}
                >
                  {STATUS_LABELS[s]}
                </button>
              ))}
            </div>
          </div>

          {(type === "movie" || type === "series") && (
            <div>
              <label className="block text-[12px] font-medium mb-1" style={{ color: "var(--t-muted)" }}>
                Дата выхода
                {kpLoading && selected?.kp_id && (
                  <span className="ml-1.5 text-[var(--app-accent)]">загружаем с КП…</span>
                )}
                {!kpLoading && releaseDate && releaseDateSource === "ru" && (
                  <span className="ml-1.5 text-[var(--app-accent)]">РФ · с Кинопоиска</span>
                )}
                {!kpLoading && releaseDate && releaseDateSource === "world" && (
                  <span className="ml-1.5 text-amber-400">мировой прокат · даты в РФ пока нет</span>
                )}
              </label>
              <input
                type="date"
                value={releaseDate}
                onChange={(e) => { setReleaseDate(e.target.value); setReleaseDateSource(null); }}
                className={inputCls}
                style={inputStyle}
              />
              {kpLoading && selected?.kp_id && !releaseDate && (
                <p className="text-[11px] mt-1" style={{ color: "var(--t-faint)" }}>
                  Дата будет подтянута автоматически — можно сохранять
                </p>
              )}
              <p className="text-[11px] mt-1" style={{ color: "var(--t-faint)" }}>
                {type === "series"
                  ? "Дата первой серии. По ней разложатся остальные."
                  : "В день премьеры появится событие в календаре."}
              </p>
            </div>
          )}

          {type === "series" && (
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block text-[12px] font-medium mb-1" style={{ color: "var(--t-muted)" }}>
                  Сколько серий
                </label>
                <input
                  type="number"
                  min={1}
                  max={200}
                  inputMode="numeric"
                  value={episodesTotal}
                  onChange={(e) => setEpisodesTotal(e.target.value)}
                  placeholder="10"
                  className={inputCls}
                  style={inputStyle}
                />
              </div>
              <div>
                <label className="block text-[12px] font-medium mb-1" style={{ color: "var(--t-muted)" }}>
                  Как часто
                </label>
                <div className="flex gap-1.5">
                  {([["week", "Раз в неделю"], ["day", "Каждый день"]] as const).map(([v, label]) => (
                    <button
                      key={v}
                      type="button"
                      onClick={() => setEpisodesEvery(v)}
                      className={`flex-1 py-2 rounded-xl border text-[12px] font-medium transition-colors ${
                        episodesEvery === v
                          ? "bg-[var(--app-accent)] border-[var(--app-accent)] text-white"
                          : "border-slate-200 dark:border-white/[0.12]"
                      }`}
                      style={episodesEvery !== v ? { color: "var(--t-muted)" } : undefined}
                    >
                      {label}
                    </button>
                  ))}
                </div>
              </div>
              {/* Расписание пересобирается целиком: иначе сдвиг первой
                  серии оставил бы остальные на прежних датах. */}
              {isEdit && (
                <p className="col-span-2 text-[11px]" style={{ color: "var(--t-faint)" }}>
                  Если поменять дату, число серий или частоту, события будут
                  созданы заново — отметки о просмотренных сериях слетят.
                </p>
              )}
            </div>
          )}

          <div>
            <label className="block text-[12px] font-medium mb-1.5" style={{ color: "var(--t-muted)" }}>Оценка</label>
            <StarRating value={rating} onChange={setRating} />
          </div>

          <div>
            <label className="block text-[12px] font-medium mb-1" style={{ color: "var(--t-muted)" }}>Заметка</label>
            <textarea
              value={note}
              onChange={(e) => setNote(e.target.value)}
              rows={2}
              placeholder="Впечатления, цитата…"
              className="w-full rounded-xl border px-3 py-2 text-[14px] outline-none focus:border-[var(--app-accent)] resize-none"
              style={inputStyle}
            />
          </div>

          <div className="flex gap-2 pt-1">
            <button
              type="button" onClick={onClose}
              className="flex-1 py-2 rounded-xl border text-[14px] font-medium"
              style={{ borderColor: "color-mix(in srgb, var(--app-accent) 20%, transparent)", color: "var(--t-muted)" }}
            >
              Отмена
            </button>
            <button
              type="submit"
              disabled={isPending || (!selected && !query.trim())}
              className="flex-1 py-2 rounded-xl bg-[var(--app-accent)] hover:bg-[var(--app-accent)] text-white text-[14px] font-medium disabled:opacity-50"
            >
              {isPending ? "Сохранение…" : isEdit ? "Сохранить" : "Добавить"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
