"use client";

export type CsvCell = string | number | boolean | null | undefined | Date;

export type CsvColumn<T> = {
  header: string;
  value: keyof T | ((row: T) => CsvCell);
};

function getCellValue<T>(row: T, column: CsvColumn<T>): CsvCell {
  if (typeof column.value === "function") {
    return column.value(row);
  }
  return row[column.value] as CsvCell;
}

function escapeCsvCell(value: CsvCell): string {
  if (value === null || value === undefined) {
    return "";
  }

  const text = value instanceof Date ? value.toISOString() : String(value);
  const safeText = /^[=+\-@]/.test(text) ? `'${text}` : text;

  if (/[",\r\n]/.test(safeText)) {
    return `"${safeText.replace(/"/g, '""')}"`;
  }
  return safeText;
}

export function toCsv<T>(rows: T[], columns: CsvColumn<T>[]): string {
  const headerLine = columns.map((column) => escapeCsvCell(column.header)).join(",");
  const dataLines = rows.map((row) =>
    columns.map((column) => escapeCsvCell(getCellValue(row, column))).join(",")
  );
  return [headerLine, ...dataLines].join("\r\n");
}

export function downloadCsv<T>(
  filename: string,
  rows: T[],
  columns: CsvColumn<T>[]
): void {
  const csv = `\uFEFF${toCsv(rows, columns)}`;
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename.endsWith(".csv") ? filename : `${filename}.csv`;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}

export function safeFilenamePart(value: string): string {
  return (
    value
      .trim()
      .replace(/[\\/:*?"<>|]+/g, "_")
      .replace(/\s+/g, "_")
      .slice(0, 80) || "all"
  );
}
