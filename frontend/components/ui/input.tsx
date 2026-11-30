import * as React from "react";
import { cn } from "@/lib/utils";

export interface InputProps extends React.InputHTMLAttributes<HTMLInputElement> {}

export const Input = React.forwardRef<HTMLInputElement, InputProps>(({ className, ...props }, ref) => {
  return (
    <input
      ref={ref}
      className={cn(
        "h-12 w-full rounded-xl border border-edge bg-field px-3.5 text-base text-ink transition-colors placeholder:text-subtle focus:border-brand aria-[invalid=true]:border-danger-line",
        className
      )}
      {...props}
    />
  );
});
Input.displayName = "Input";
