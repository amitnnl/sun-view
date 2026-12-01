import * as React from "react";
import { cn } from "@/lib/utils";
import { getStatusBadgeTone } from "@/lib/permissions";

export interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  status?: string;
}

export function Badge({ className, status, children, ...props }: BadgeProps) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium",
        status ? getStatusBadgeTone(status) : "bg-secondary text-secondary-foreground border-border",
        className,
      )}
      {...props}
    >
      {children ?? status}
    </span>
  );
}
