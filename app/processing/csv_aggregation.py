import csv
from collections import Counter
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class AggregationSummary:
    input_rows: int
    groups_created: int


def aggregate_csv(
    input_path: Path,
    output_path: Path,
    group_by: str,
) -> AggregationSummary:
    counts: Counter[str] = Counter()

    try:
        with input_path.open(
            "r",
            newline="",
            encoding="utf-8-sig",
        ) as source:
            reader = csv.reader(source, strict=True)

            try:
                header = next(reader)
            except StopIteration:
                raise ValueError("CSV file must contain a header row") from None

            normalized_header = tuple(column.strip() for column in header)

            if not normalized_header or any(not column for column in normalized_header):
                raise ValueError("CSV header names must not be empty")

            if len(set(normalized_header)) != len(normalized_header):
                raise ValueError("CSV header names must be unique")

            group_column = group_by.strip()
            if group_column not in normalized_header:
                raise ValueError(
                    f"Group-by column '{group_column}' was not found in the CSV"
                )

            group_index = normalized_header.index(group_column)
            input_rows = 0

            for row_number, row in enumerate(reader, start=2):
                if len(row) != len(normalized_header):
                    raise ValueError(
                        f"Row {row_number} has {len(row)} fields; "
                        f"expected {len(normalized_header)}"
                    )

                input_rows += 1
                group_value = row[group_index].strip()
                counts[group_value] += 1

    except csv.Error as exc:
        raise ValueError("CSV contains invalid quoting or formatting") from exc

    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = output_path.with_name(f".{output_path.name}.tmp")

    try:
        with temporary_path.open(
            "w",
            newline="",
            encoding="utf-8",
        ) as destination:
            writer = csv.writer(destination)
            writer.writerow([group_column, "count"])

            for group_value, count in sorted(counts.items()):
                writer.writerow([group_value, count])

        temporary_path.replace(output_path)

    except Exception:
        temporary_path.unlink(missing_ok=True)
        raise

    return AggregationSummary(
        input_rows=input_rows,
        groups_created=len(counts),
    )