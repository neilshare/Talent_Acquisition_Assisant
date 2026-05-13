import { Badge } from "@mantine/core";

const STATUS_COLORS: Record<string, string> = {
  open: "green",
  closed: "gray",
  candidate: "yellow",
  hired: "blue",
  rejected: "red",
};

interface StatusBadgeProps {
  status: string;
  label?: string;
}

export function StatusBadge({ status, label }: StatusBadgeProps) {
  return (
    <Badge color={STATUS_COLORS[status] || "gray"} variant="filled" size="md">
      {label || status}
    </Badge>
  );
}
