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
      variant={variant === "outline" ? "outline" : "filled"}
      color="cyan"
      size={size as "xs" | "sm" | "md" | "lg" | "xl"}
      loading={loading}
      disabled={disabled}
      onClick={onClick}
      fullWidth={fullWidth}
      type={type}
      styles={{
        root: {
          boxShadow: variant === "outline" ? undefined : "0 10px 24px rgba(34, 211, 238, 0.18)",
          borderWidth: 1,
        },
      }}
      style={
        variant === "outline"
          ? {
              borderColor: "var(--mantine-color-cyan-6)",
              color: "var(--mantine-color-cyan-4)",
              background: "transparent",
            }
          : undefined
      }
    >
      {children}
    </Button>
  );
}
