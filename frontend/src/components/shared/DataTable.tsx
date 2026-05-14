import { Table, Text, Loader, Center, Checkbox } from "@mantine/core";
import type { ReactNode } from "react";

export interface Column<T> {
  key: string;
  header: string;
  width?: string | number;
  render?: (row: T, index: number) => ReactNode;
}

interface DataTableProps<T> {
  columns: Column<T>[];
  data: T[];
  loading?: boolean;
  emptyState?: ReactNode;
  onRowClick?: (row: T) => void;
  rowKey?: (row: T) => string;
  selectable?: boolean;
  selectedIds?: Set<string>;
  onSelectionChange?: (ids: Set<string>) => void;
  getRowId?: (row: T) => string;
}

export function DataTable<T>({
  columns,
  data,
  loading,
  emptyState,
  onRowClick,
  rowKey,
  selectable,
  selectedIds,
  onSelectionChange,
  getRowId,
}: DataTableProps<T>) {
  if (loading) {
    return (
      <Center py="xl">
        <Loader size="sm" />
      </Center>
    );
  }

  if (data.length === 0 && emptyState) {
    return <>{emptyState}</>;
  }

  const allSelected =
    selectable && getRowId && data.length > 0 && data.every((r) => selectedIds?.has(getRowId(r)));

  const toggleAll = () => {
    if (!selectable || !getRowId || !onSelectionChange) return;
    if (allSelected) {
      onSelectionChange(new Set());
    } else {
      onSelectionChange(new Set(data.map((r) => getRowId(r))));
    }
  };

  const toggleRow = (id: string) => {
    if (!onSelectionChange || !selectedIds) return;
    const next = new Set(selectedIds);
    if (next.has(id)) {
      next.delete(id);
    } else {
      next.add(id);
    }
    onSelectionChange(next);
  };

  return (
    <Table striped highlightOnHover verticalSpacing="sm">
      <Table.Thead>
        <Table.Tr>
          {selectable && (
            <Table.Th w={40}>
              <Checkbox
                checked={allSelected}
                indeterminate={!allSelected && selectedIds && selectedIds.size > 0}
                onChange={toggleAll}
                aria-label="Select all"
              />
            </Table.Th>
          )}
          {columns.map((col) => (
            <Table.Th key={col.key} style={col.width ? { width: col.width } : undefined}>
              {col.header}
            </Table.Th>
          ))}
        </Table.Tr>
      </Table.Thead>
      <Table.Tbody>
        {data.map((row, i) => {
          const rid = getRowId ? getRowId(row) : "";
          const isSelected = rid && selectedIds?.has(rid);
          return (
            <Table.Tr
              key={rowKey ? rowKey(row) : i}
              style={onRowClick ? { cursor: "pointer" } : undefined}
              onClick={() => onRowClick?.(row)}
            >
              {selectable && getRowId && (
                <Table.Td onClick={(e) => e.stopPropagation()}>
                  <Checkbox
                    checked={isSelected || false}
                    onChange={() => toggleRow(rid)}
                    aria-label={`Select ${rid}`}
                  />
                </Table.Td>
              )}
              {columns.map((col) => (
                <Table.Td key={col.key}>
                  {col.render
                    ? col.render(row, i)
                    : (
                      <Text size="md">
                        {(row as Record<string, unknown>)[col.key] as ReactNode}
                      </Text>
                    )}
                </Table.Td>
              ))}
            </Table.Tr>
          );
        })}
      </Table.Tbody>
    </Table>
  );
}
