import * as React from "react";
import { cn } from "@/lib/utils";

export interface SelectProps extends React.SelectHTMLAttributes<HTMLSelectElement> {}

export const Select = React.forwardRef<HTMLSelectElement, SelectProps>(({ className, ...props }, ref) => {
  return (
    <select
      ref={ref}
      className={cn(
        "h-12 w-full rounded-xl border border-edge bg-field px-3.5 text-base text-ink transition-colors focus:border-brand aria-[invalid=true]:border-danger-line",
        className
      )}
      {...props}
    />
  );
});
Select.displayName = "Select";
