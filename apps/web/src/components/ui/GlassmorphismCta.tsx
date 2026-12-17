import React, { type ButtonHTMLAttributes } from "react";
import { cn } from "../../lib/utils";

export type GlassmorphismCtaProps = Omit<ButtonHTMLAttributes<HTMLButtonElement>, "children"> & {
  label?: string;
  avatarSrc?: string;
  avatarAlt?: string;
  avatarInitial?: string;
  spread?: string;
  shimmerColor?: string;
  speed?: string;
  href?: string;
  icon?: React.ReactNode;
};

export function GlassmorphismCta({
  label = "Refresh",
  className,
  onClick,
  disabled,
  type = "button",
  ...props
}: GlassmorphismCtaProps) {
  return (
    <button
      type={type}
      disabled={disabled}
      onClick={onClick}
      className={cn("btn a", className)}
      {...props}
    >
      {label}
    </button>
  );
}

export default GlassmorphismCta;
