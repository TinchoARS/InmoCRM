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
          "inline-flex items-center justify-center rounded-2xl px-4 py-3 text-sm font-medium transition",
          variant === "default" && "bg-white text-slate-950 hover:opacity-90",
          variant === "secondary" && "border border-white/10 bg-white/5 text-white hover:bg-white/10",
          variant === "ghost" && "text-stone-300 hover:bg-white/5 hover:text-white",
          className
        )}
        {...props}
      />
    );
  }
);
Button.displayName = "Button";
