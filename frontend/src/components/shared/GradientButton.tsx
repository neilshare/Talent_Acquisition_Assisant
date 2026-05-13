import { Button } from "@mantine/core";
import type { ReactNode, MouseEventHandler } from "react";

interface GradientButtonProps {
  children: ReactNode;
  onClick?: MouseEventHandler<HTMLButtonElement>;
  loading?: boolean;
  disabled?: boolean;
  variant?: "filled" | "outline";
  size?: string;
  fullWidth?: boolean;
  type?: "button" | "submit" | "reset";
}

export function GradientButton({
  children,
  onClick,
  loading,
  disabled,
  variant = "filled",
  size,
  fullWidth,
  type = "button",
}: GradientButtonProps) {
  return (
    <Button
      variant={variant}
      size={size as "xs" | "sm" | "md" | "lg" | "xl"}
      loading={loading}
      disabled={disabled}
      onClick={onClick}
      fullWidth={fullWidth}
      type={type}
      style={
        variant === "outline"
          ? { borderColor: "#4263EB", color: "#4263EB" }
          : { background: "linear-gradient(135deg, #4263EB, #7048E8)", color: "#fff" }
      }
    >
      {children}
    </Button>
  );
}
