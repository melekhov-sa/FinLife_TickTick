"use client";

import {
  cloneElement,
  isValidElement,
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type ReactElement,
  type ReactNode,
} from "react";
import { cn } from "@/lib/utils";

type Side = "top" | "bottom" | "left" | "right";
type Align = "start" | "center" | "end";

export interface PopoverProps {
  trigger: ReactElement;
  children: ReactNode;
  side?: Side;
  align?: Align;
  /** Controlled mode. */
  open?: boolean;
  onOpenChange?: (open: boolean) => void;
  /** Override для popover body. */
  className?: string;
  /** Закрывать popover при клике внутри (для меню). Default false. */
  closeOnClickInside?: boolean;
}

const positionMap: Record<Side, Record<Align, string>> = {
  top: {
    start:  "bottom-full left-0 mb-1.5",
    center: "bottom-full left-1/2 -translate-x-1/2 mb-1.5",
    end:    "bottom-full right-0 mb-1.5",
  },
  bottom: {
    start:  "top-full left-0 mt-1.5",
    center: "top-full left-1/2 -translate-x-1/2 mt-1.5",
    end:    "top-full right-0 mt-1.5",
  },
  left: {
    start:  "right-full top-0 mr-1.5",
    center: "right-full top-1/2 -translate-y-1/2 mr-1.5",
    end:    "right-full bottom-0 mr-1.5",
  },
  right: {
    start:  "left-full top-0 ml-1.5",
    center: "left-full top-1/2 -translate-y-1/2 ml-1.5",
    end:    "left-full bottom-0 ml-1.5",
  },
};

const FOCUSABLE_SELECTOR =
  'a[href], area[href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), button:not([disabled]), iframe, object, embed, [tabindex]:not([tabindex="-1"]), [contenteditable]';

export function Popover({
  trigger,
  children,
  side = "bottom",
  align = "start",
  open: openProp,
  onOpenChange,
  className,
  closeOnClickInside = false,
}: PopoverProps) {
  const [openInternal, setOpenInternal] = useState(false);
  const isControlled = openProp !== undefined;
  const open = isControlled ? !!openProp : openInternal;

  const setOpen = useCallback(
    (v: boolean) => {
      if (!isControlled) setOpenInternal(v);
      onOpenChange?.(v);
    },
    [isControlled, onOpenChange],
  );

  const wrapRef = useRef<HTMLSpanElement | null>(null);
  const popRef = useRef<HTMLDivElement | null>(null);

  // Keep the popover inside the viewport horizontally (mobile edge clamping).
  // marginLeft composes with the CSS transforms used for alignment.
  const [shiftX, setShiftX] = useState(0);
  // Вертикальный переворот: без него меню у нижнего края экрана уезжало за
  // границу, и нижние пункты становились недостижимы — выглядело так, будто
  // их просто нет.
  const [flipY, setFlipY] = useState(false);
  // Закрыли — сбрасываем сдвиг, чтобы при следующем открытии мерить с нуля.
  const [prevOpen, setPrevOpen] = useState(open);
  if (open !== prevOpen) {
    setPrevOpen(open);
    if (!open) {
      setShiftX(0);
      setFlipY(false);
    }
  }
  useLayoutEffect(() => {
    if (!open) return;
    const el = popRef.current;
    if (!el || typeof window === "undefined") return;
    const rect = el.getBoundingClientRect();
    const pad = 8;

    if (side === "bottom" || side === "top") {
      const overflowsBelow = rect.bottom > window.innerHeight - pad;
      const roomAbove = rect.top - rect.height > pad;
      // Замер DOM до отрисовки — штатный случай setState в layout-эффекте.
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setFlipY(side === "bottom" ? overflowsBelow && roomAbove : false);
    }

    let shift = 0;
    if (rect.right > window.innerWidth - pad) {
      shift = window.innerWidth - pad - rect.right; // negative → move left
    } else if (rect.left < pad) {
      shift = pad - rect.left; // positive → move right
    }
    if (shift !== 0) setShiftX(shift);
  }, [open, side]);

  // Outside click + Escape
  useEffect(() => {
    if (!open) return;
    function onDown(e: MouseEvent) {
      if (wrapRef.current && !wrapRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    }
    function onKey(e: KeyboardEvent) {
      if (e.key === "Escape") {
        setOpen(false);
        // Триггер — первый ребёнок обёртки: возвращаем на него фокус.
        (wrapRef.current?.firstElementChild as HTMLElement | null)?.focus();
      }
      // Focus trap (Tab cycling) within popover
      if (e.key === "Tab" && popRef.current) {
        const focusables = popRef.current.querySelectorAll<HTMLElement>(FOCUSABLE_SELECTOR);
        if (focusables.length === 0) return;
        const first = focusables[0];
        const last = focusables[focusables.length - 1];
        const active = document.activeElement as HTMLElement | null;
        if (!popRef.current.contains(active)) return;
        if (e.shiftKey && active === first) {
          e.preventDefault();
          last.focus();
        } else if (!e.shiftKey && active === last) {
          e.preventDefault();
          first.focus();
        }
      }
    }
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [open, setOpen]);

  // Auto-focus first focusable inside on open
  useEffect(() => {
    if (!open || !popRef.current) return;
    const focusables = popRef.current.querySelectorAll<HTMLElement>(FOCUSABLE_SELECTOR);
    focusables[0]?.focus();
  }, [open]);

  if (!isValidElement(trigger)) {
    return <>{trigger}</>;
  }

  const childProps = trigger.props as {
    onClick?: (e: React.MouseEvent) => void;
  };

  const triggerEl = cloneElement(trigger, {
    onClick: (e: React.MouseEvent) => {
      childProps.onClick?.(e);
      setOpen(!open);
    },
    "aria-haspopup": "dialog",
    "aria-expanded": open,
  } as Partial<typeof childProps> & Record<string, unknown>);

  return (
    <span ref={wrapRef} className="relative inline-flex">
      {triggerEl}
      {open && (
        <div
          ref={popRef}
          role="dialog"
          onClick={closeOnClickInside ? () => setOpen(false) : undefined}
          style={{ marginLeft: shiftX || undefined }}
          className={cn(
            "absolute z-[110] min-w-[180px] rounded-xl border shadow-lg p-1.5",
            // never exceed the viewport; scroll if the menu is tall
            "max-w-[calc(100vw-16px)] max-h-[80vh] overflow-y-auto overscroll-contain",
            "animate-in fade-in zoom-in-95 duration-150",
            "bg-white border-slate-200 dark:bg-[#1a1d23] dark:border-white/[0.08]",
            positionMap[flipY ? "top" : side][align],
            className,
          )}
        >
          {children}
        </div>
      )}
    </span>
  );
}
