/**
 * Сторож запуска: что делать, если код приложения так и не стартовал.
 *
 * 29.12 (и, по словам пользователя, после каждой выкладки) телефон 20–30
 * минут показывал чёрный экран — тёмный фон темы до старта React, — а
 * журнал ошибок молчал: сообщать о поломке было некому, ловушки ошибок
 * живут в том же бандле, что не запустился. На компьютере в то же время
 * всё открывалось. 23.12 было то же самое, и его списали на копию
 * страницы в service worker — симптом вернулся.
 *
 * Причина (воспроизведено на WebKit): если хоть один стартовый файл
 * сборки не загрузился (после выкладки телефон качает ~20 новых файлов,
 * сбой одного — обычное дело для мобильной сети или минуты перезапуска
 * контейнера), WebKit при перезагрузке и любом переходе в той же вкладке
 * не запрашивает его снова, а подставляет из памяти тот же сбой — хотя
 * ответ был no-store. Вкладка «отравлена», пока iOS не выгрузит её
 * процесс: у PWA это и есть 20–30 минут. Chrome перезапрашивает, новая
 * вкладка (инкогнито) — тоже, поэтому там всё открывалось. Лечит
 * перекачка самого файла с cache: "reload" перед перезагрузкой.
 *
 * Сторож — встроенный скрипт в <head> (app/layout.tsx), без бандла:
 *  - стартовый файл сборки не загрузился — перекачивает его мимо кэша
 *    (повторяя, пока сервер не начнёт отдавать) и перезагружает
 *    страницу; не чаще раза в RELOAD_COOLDOWN_MS (общая отметка с
 *    lib/chunkError.ts), чтобы не уйти в петлю;
 *  - за BOOT_TIMEOUT_MS оболочка так и не отметилась (markBooted из
 *    components/BootMark.tsx) — экран «Приложение не запустилось» с
 *    кнопками «Перезагрузить» (тоже с перекачкой) и «Сбросить кэш и
 *    перезагрузить»;
 *  - в обоих случаях сохраняет подробности в localStorage. Первый удачный
 *    запуск отправляет их в журнал ошибок (Настройки → «Ошибки»): версия
 *    страницы, service worker, что загрузилось, что упало, что ждало,
 *    через сколько минут приложение ожило, помогли ли перекачка или сброс.
 */
import { RELOAD_AT_KEY, RELOAD_COOLDOWN_MS } from "@/lib/chunkError";
import { QUERY_CACHE_KEY } from "@/lib/queryPersist";

export const BOOT_TIMEOUT_MS = 12_000;
export const BOOT_FAIL_KEY = "finlife_boot_fail";
export const BOOT_OVERLAY_ID = "fl-boot-fail";

/** Что сторож сохранил о незапуске (пишет встроенный скрипт). */
export type BootFailRecord = {
  id: number;                 // Date.now() в момент срабатывания
  v: string;                  // версия, зашитая в страницу
  path: string;
  waitedMs: number;
  ready: string;              // document.readyState
  online: boolean;
  standalone: boolean;        // установленное приложение (PWA)
  sw: boolean;                // страницей управляет service worker
  swState: string | null;
  nav: { type: string; viaSw: boolean; ttfbMs: number; doneMs: number; bytes: number };
  scripts: {
    total: number;
    loaded: number;
    failed: string[];
    pending: string[];
    slowestMs: number;
    bytes: number;
  };
  css: { total: number; failed: string[] };
  errors: string[];
  reset: boolean;             // нажали «Сбросить кэш и перезагрузить»
  auto: number;               // >0 — сторож сам перекачал файл и перезагрузил (с какой попытки)
  ua: string;
};

export type BootReport = { message: string; stack: string; url: string; version: string };

/**
 * Встроенный скрипт сторожа. Строка, а не функция: он должен работать до
 * загрузки бандла, на любом движке, и не зависеть от сборщика.
 */
export function bootWatchdogScript(version: string): string {
  const V = JSON.stringify(version);
  const KEY = JSON.stringify(BOOT_FAIL_KEY);
  const ID = JSON.stringify(BOOT_OVERLAY_ID);
  const QKEY = JSON.stringify(QUERY_CACHE_KEY);
  const RKEY = JSON.stringify(RELOAD_AT_KEY);
  return `(function(){try{
var w=window,d=document,failed=[],css=[],errs=[],assets=[],recovering=false;
function short(u){u=String(u||"");var q=u.indexOf("?");if(q>=0)u=u.slice(0,q);return u.slice(u.lastIndexOf("/")+1)}
function isAsset(u){return String(u).indexOf(w.location.origin+"/_next/static/")===0}
w.addEventListener("error",function(e){var t=e&&e.target;
if(t&&t!==w&&t.tagName){var u=t.src||t.href,tag=t.tagName;if(!u||(tag!=="SCRIPT"&&tag!=="LINK"))return;
(tag==="LINK"?css:failed).push(short(u));
if(isAsset(u)&&(tag==="LINK"||!w.__flBooted)&&assets.indexOf(u)<0){assets.push(u);auto()}return}
if(e&&e.message&&errs.length<5)errs.push(String(e.message).slice(0,300))},true);
w.addEventListener("unhandledrejection",function(e){var r=e&&e.reason;if(errs.length<5)errs.push(String(r&&r.message||r).slice(0,300))});
function save(rec){try{w.localStorage.setItem(${KEY},JSON.stringify(rec))}catch(e){}}
function refetch(){return Promise.all(assets.map(function(u){return w.fetch(u,{cache:"reload",credentials:"same-origin"}).then(function(r){return !!(r&&r.ok)},function(){return false})})).then(function(oks){for(var i=0;i<oks.length;i++)if(!oks[i])return false;return true})}
function fresh(){function go(){w.location.reload()}refetch().then(go,go)}
function auto(){if(recovering)return;var last=0;try{last=+w.sessionStorage.getItem(${RKEY})||0}catch(e){}
if(Date.now()-last<${RELOAD_COOLDOWN_MS})return;recovering=true;var tries=0;
function attempt(){var css1=false;for(var i=0;i<assets.length;i++)if(assets[i].slice(-4)===".css")css1=true;
if(w.__flBooted&&!css1)return;tries++;
refetch().then(function(ok){if(ok){try{w.sessionStorage.setItem(${RKEY},String(Date.now()))}catch(e){}
var rec=collect();rec.auto=tries;save(rec);w.location.reload()}else if(tries<6)w.setTimeout(attempt,2000)})}
w.setTimeout(attempt,1000)}
function reset(){var p=[refetch()],n=w.navigator;
try{if(n.serviceWorker&&n.serviceWorker.getRegistrations)p.push(n.serviceWorker.getRegistrations().then(function(rs){return Promise.all(rs.map(function(r){return r.unregister()}))}))}catch(e){}
try{if(w.caches)p.push(w.caches.keys().then(function(ks){return Promise.all(ks.map(function(k){return w.caches.delete(k)}))}))}catch(e){}
try{w.localStorage.removeItem(${QKEY})}catch(e){}
function go(){w.location.reload()}Promise.all(p).then(go,go)}
function btn(text,primary,onClick){var b=d.createElement("button");b.textContent=text;var s=b.style;
s.padding="12px 18px";s.borderRadius="12px";s.fontSize="15px";s.fontWeight="600";s.width="100%";s.maxWidth="320px";
s.border=primary?"none":"1px solid var(--app-border, rgba(127,127,127,.35))";
s.background=primary?"var(--app-accent, #7C3AED)":"transparent";s.color=primary?"#fff":"inherit";
b.addEventListener("click",onClick);return b}
function show(rec){var o=d.createElement("div");o.setAttribute("id",${ID});var s=o.style;
s.position="fixed";s.top="0";s.left="0";s.right="0";s.bottom="0";s.zIndex="2147483000";
s.display="flex";s.flexDirection="column";s.alignItems="center";s.justifyContent="center";s.gap="12px";
s.padding="24px";s.textAlign="center";s.fontFamily="system-ui,-apple-system,sans-serif";
s.background="var(--app-sheet-bg, #fff)";s.color="var(--t-primary, #111)";
var h=d.createElement("div");h.textContent="Приложение не запустилось";h.style.fontSize="18px";h.style.fontWeight="700";
var p=d.createElement("div");p.textContent="Код приложения не стартовал за "+Math.round(rec.waitedMs/1000)+" с. Подробности сохранены и попадут в журнал ошибок при следующем запуске.";
p.style.fontSize="14px";p.style.maxWidth="340px";p.style.opacity=".8";
var sc=rec.scripts,info=d.createElement("div");
info.textContent="Скрипты: загружено "+sc.loaded+" из "+sc.total+(sc.failed.length?", с ошибкой "+sc.failed.length:"")+(sc.pending.length?", ждут "+sc.pending.length:"")+" · SW: "+(rec.sw?"да":"нет")+" · сеть: "+(rec.online?"есть":"нет")+" · версия "+rec.v;
info.style.fontSize="12px";info.style.opacity=".6";info.style.maxWidth="340px";
o.appendChild(h);o.appendChild(p);o.appendChild(info);
o.appendChild(btn("Перезагрузить",true,fresh));
o.appendChild(btn("Сбросить кэш и перезагрузить",false,function(){rec.reset=true;save(rec);reset()}));
(d.body||d.documentElement).appendChild(o)}
function collect(){var perf=w.performance,res=perf.getEntriesByType("resource")||[],seen={},slow=0,bytes=0,i,n;
for(i=0;i<res.length;i++){n=short(res[i].name);seen[n]=1;
if(res[i].initiatorType==="script"||n.slice(-3)===".js"){if(res[i].duration>slow)slow=res[i].duration;bytes+=res[i].transferSize||0}}
var list=d.querySelectorAll("script[src]"),total=0,loaded=0,pending=[];
for(i=0;i<list.length;i++){if(list[i].noModule)continue;total++;n=short(list[i].src);
if(failed.indexOf(n)>=0)continue;if(seen[n])loaded++;else pending.push(n)}
var nav=(perf.getEntriesByType("navigation")||[])[0]||{},sw=w.navigator.serviceWorker,ctl=sw&&sw.controller;
var rec={id:Date.now(),v:${V},path:w.location.pathname,waitedMs:Math.round(perf.now()),ready:d.readyState,
online:!!w.navigator.onLine,standalone:!!(w.matchMedia&&w.matchMedia("(display-mode: standalone)").matches),
sw:!!ctl,swState:ctl?ctl.state:null,
nav:{type:String(nav.type||""),viaSw:(nav.workerStart||0)>0,ttfbMs:Math.round(nav.responseStart||0),doneMs:Math.round(nav.responseEnd||0),bytes:nav.transferSize||0},
scripts:{total:total,loaded:loaded,failed:failed.slice(0,20),pending:pending.slice(0,20),slowestMs:Math.round(slow),bytes:bytes},
css:{total:d.querySelectorAll('link[rel="stylesheet"]').length,failed:css.slice(0,10)},
errors:errs,reset:false,auto:0,ua:String(w.navigator.userAgent).slice(0,200)};
return rec}
function check(){if(w.__flBooted)return;
if(d.hidden){w.setTimeout(check,${BOOT_TIMEOUT_MS});return}
var rec=collect();w.__flBootFailId=rec.id;save(rec);show(rec)}
w.setTimeout(check,${BOOT_TIMEOUT_MS});
}catch(e){}})();`;
}

function sec(ms: number): string {
  return (ms / 1000).toFixed(1).replace(".", ",");
}

function yes(v: boolean): string {
  return v ? "да" : "нет";
}

/** Запись сторожа → сообщение для журнала ошибок. */
export function bootFailureReport(
  rec: BootFailRecord,
  opts: { sameLoad: boolean; now: number; version: string; bootedAfterMs?: number },
): BootReport {
  let message: string;
  if (opts.sameLoad) {
    message =
      `Медленный запуск: приложение стартовало через ${sec(opts.bootedAfterMs ?? rec.waitedMs)} с ` +
      `(сторож показывает экран через ${sec(BOOT_TIMEOUT_MS)} с)`;
  } else if (rec.auto > 0) {
    const files = [...rec.scripts.failed, ...rec.css.failed].join(", ") || "?";
    message =
      `Файл сборки не загрузился (${files}) — сторож перекачал его и перезагрузил страницу ` +
      `(попытка ${rec.auto}, через ${sec(rec.waitedMs)} с после открытия)`;
  } else {
    const minutes = Math.max(0, Math.round((opts.now - rec.id) / 60_000));
    message =
      `Приложение не запустилось за ${sec(rec.waitedMs)} с (чёрный экран)` +
      (rec.reset ? " — запустилось после сброса кэша" : "") +
      `; ожило через ${minutes} мин`;
  }

  const sc = rec.scripts;
  const lines = [
    `версия страницы ${rec.v} · запустилась версия ${opts.version}`,
    `путь ${rec.path} · ждали ${sec(rec.waitedMs)} с · readyState ${rec.ready} · сеть ${yes(rec.online)} · PWA ${yes(rec.standalone)}`,
    `service worker: ${rec.sw ? `управляет (${rec.swState ?? "?"})` : "нет"}`,
    `страница: ${rec.nav.type || "?"}, через SW ${yes(rec.nav.viaSw)}, первый байт ${rec.nav.ttfbMs} мс, ` +
      `целиком ${rec.nav.doneMs} мс, ${rec.nav.bytes} Б`,
    `скрипты: ${sc.total}, загружено ${sc.loaded}, с ошибкой ${sc.failed.length}, ждут ${sc.pending.length}; ` +
      `самый долгий ${sc.slowestMs} мс, ${sc.bytes} Б`,
  ];
  if (sc.failed.length) lines.push(`  с ошибкой: ${sc.failed.join(", ")}`);
  if (sc.pending.length) lines.push(`  ждут: ${sc.pending.join(", ")}`);
  lines.push(`стили: ${rec.css.total}` + (rec.css.failed.length ? `, с ошибкой: ${rec.css.failed.join(", ")}` : ""));
  if (rec.errors.length) lines.push(`ошибки JS: ${rec.errors.map((e) => e.slice(0, 300)).join(" | ")}`);
  lines.push(`UA: ${rec.ua}`);

  return {
    message: message.slice(0, 1000),
    stack: lines.join("\n").slice(0, 2500),
    url: rec.path.slice(0, 255),
    version: opts.version,
  };
}

type BootWindow = Window & { __flBooted?: boolean; __flBootFailId?: number };

/**
 * Оболочка запустилась: снять экран сторожа и отправить в журнал запись о
 * прошлом незапуске, если она есть. Запись стирается только после
 * успешной отправки (send вернул true). Отправку передаёт
 * components/BootMark.tsx: этот модуль читает и корневой layout на
 * сервере, API-клиент ему ни к чему.
 */
export function markBooted(version: string, send: (r: BootReport) => Promise<boolean>): void {
  if (typeof window === "undefined") return;
  const w = window as BootWindow;
  w.__flBooted = true;
  document.getElementById(BOOT_OVERLAY_ID)?.remove();

  let raw: string | null = null;
  try {
    raw = localStorage.getItem(BOOT_FAIL_KEY);
  } catch {
    return;
  }
  if (!raw) return;
  let rec: BootFailRecord;
  try {
    rec = JSON.parse(raw) as BootFailRecord;
  } catch {
    localStorage.removeItem(BOOT_FAIL_KEY);
    return;
  }
  const sameLoad = w.__flBootFailId === rec.id;
  const report = bootFailureReport(rec, {
    sameLoad,
    now: Date.now(),
    version,
    bootedAfterMs: sameLoad ? performance.now() : undefined,
  });
  void send(report).then((ok) => {
    if (!ok) return;
    try {
      // Пока отправляли, сторож другой вкладки мог записать новый случай.
      if (localStorage.getItem(BOOT_FAIL_KEY) === raw) localStorage.removeItem(BOOT_FAIL_KEY);
    } catch { /* хранилище недоступно */ }
  });
}

/**
 * «Сбросить кэш и перезагрузить» для экранов ошибки оболочки
 * (app/global-error.tsx) и страницы (app/(app)/error.tsx): то же, что
 * кнопка сторожа.
 */
export async function resetAppCaches(): Promise<void> {
  try {
    const regs = (await navigator.serviceWorker?.getRegistrations?.()) ?? [];
    await Promise.all(regs.map((r) => r.unregister()));
  } catch { /* нет service worker */ }
  try {
    const keys = await caches.keys();
    await Promise.all(keys.map((k) => caches.delete(k)));
  } catch { /* нет CacheStorage */ }
  try {
    localStorage.removeItem(QUERY_CACHE_KEY);
  } catch { /* хранилище недоступно */ }
  window.location.reload();
}
