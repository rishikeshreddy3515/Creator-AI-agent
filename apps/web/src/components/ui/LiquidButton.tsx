import * as React from "react";
import { cn } from "../../lib/utils";

export type ButtonVariant =
  | "default"
  | "destructive"
  | "cool"
  | "outline"
  | "secondary"
  | "ghost"
  | "link";

export type ButtonSize = "default" | "sm" | "lg" | "xl" | "xxl" | "icon";

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant = "default", size = "default", type = "button", ...props }, ref) => {
    const cls =
      variant === "default" || variant === "cool"
        ? "btn a"
        : variant === "destructive"
        ? "btn-pill danger"
        : "btn";
    return <button ref={ref} type={type} className={cn(cls, size === "sm" && "sm", className)} {...props} />;
  }
);
Button.displayName = "Button";

export interface LiquidButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "default" | "mint" | "peach" | "dark" | "destructive" | "outline" | "secondary" | "ghost";
  size?: ButtonSize;
}

export const LiquidButton = React.forwardRef<HTMLButtonElement, LiquidButtonProps>(
  ({ className, variant = "default", size = "default", type = "button", children, ...props }, ref) => {
    const isPrimary = variant === "dark" || variant === "mint" || variant === "peach";
    return (
      <button
        ref={ref}
        type={type}
        className={cn(isPrimary ? "btn a" : "btn", size === "sm" && "sm", className)}
        {...props}
      >
        {children}
      </button>
    );
  }
);
LiquidButton.displayName = "LiquidButton";

export type MetalColorVariant = "default" | "primary" | "success" | "error" | "gold" | "bronze";

export interface MetalButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: MetalColorVariant;
}

export const MetalButton = React.forwardRef<HTMLButtonElement, MetalButtonProps>(
  ({ children, className, type = "button", ...props }, ref) => {
    return (
      <button ref={ref} type={type} className={cn("btn a", className)} {...props}>
        {children || "Button"}
      </button>
    );
  }
);
MetalButton.displayName = "MetalButton";
