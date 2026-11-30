import * as React from "react";
import { cn } from "@/lib/utils";

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "default" | "secondary" | "ghost";
}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant = "default", ...props }, ref) => {
    return (
      <button
        ref={ref}
        className={cn(
          "inline-flex min-h-11 items-center justify-center rounded-xl px-4 py-2.5 text-sm font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-60",
          variant === "default" && "bg-brand text-white shadow-sm enabled:hover:bg-brand-strong",
          variant === "secondary" && "border border-edge bg-surface text-ink enabled:hover:bg-hover",
          variant === "ghost" && "text-copy enabled:hover:bg-hover",
          className
        )}
        {...props}
      />
    );
  }
);
Button.displayName = "Button";
