import csv
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class CleaningSummary:
    input_rows: int
    output_rows: int
    duplicates_removed: int


def clean_csv(input_path: Path, output_path: Path) -> CleaningSummary:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = output_path.with_name(f".{output_path.name}.tmp")

    input_rows = 0
    output_rows = 0
    duplicates_removed = 0
    seen_rows: set[tuple[str, ...]] = set()

    try:
        with input_path.open(
            "r",
            newline="",
            encoding="utf-8-sig",
        ) as source:
            reader = csv.reader(source)

            try:
                header = next(reader)
            except StopIteration:
                raise ValueError("CSV file must contain a header row") from None

            normalized_header = [column.strip() for column in header]

            if not normalized_header or any(not column for column in normalized_header):
                raise ValueError("CSV header names must not be empty")

            if len(set(normalized_header)) != len(normalized_header):
                raise ValueError("CSV header names must be unique")

            with temporary_path.open(
                "w",
                newline="",
                encoding="utf-8",
            ) as destination:
                writer = csv.writer(destination)
                writer.writerow(normalized_header)

                for row_number, row in enumerate(reader, start=2):
                    input_rows += 1

                    if len(row) != len(normalized_header):
                        raise ValueError(
                            f"Row {row_number} has {len(row)} fields; "
                            f"expected {len(normalized_header)}"
                        )

                    cleaned_row = tuple(value.strip() for value in row)

                    if cleaned_row in seen_rows:
                        duplicates_removed += 1
                        continue

                    seen_rows.add(cleaned_row)
                    writer.writerow(cleaned_row)
                    output_rows += 1

        temporary_path.replace(output_path)

    except Exception:
        temporary_path.unlink(missing_ok=True)
        raise

    return CleaningSummary(
        input_rows=input_rows,
        output_rows=output_rows,
        duplicates_removed=duplicates_removed,
    )