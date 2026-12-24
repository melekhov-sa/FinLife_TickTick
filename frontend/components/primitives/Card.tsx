"use client";

import { ReactNode, MouseEvent } from "react";
import { cn } from "@/lib/utils";

type Padding = "none" | "sm" | "md" | "lg";

const cardPad: Record<Padding, string> = {
  none: "p-0",
  sm: "p-3",
  md: "p-4",
  lg: "p-6",
};

interface CardProps {
  children: ReactNode;
  hover?: boolean;
  padding?: Padding;
  className?: string;
  onClick?: (e: MouseEvent<HTMLElement>) => void;
}

export function Card({ children, hover, padding = "md", className, onClick }: CardProps) {
  const interactive = !!onClick;
  const Comp = interactive ? "button" : "div";
  return (
    <Comp
      onClick={onClick}
      type={interactive ? "button" : undefined}
      className={cn(
        "block w-full text-left rounded-xl border bg-white border-slate-200 shadow-sm",
        "dark:bg-white/[0.03] dark:border-white/[0.07]",
        cardPad[padding],
        (hover || interactive) &&
          "transition-[box-shadow,transform] duration-200 hover:shadow-md md:hover:-translate-y-[1px]",
        interactive && "cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--app-accent)]",
        className,
      )}
    >
      {children}
    </Comp>
  );
}
