import csv
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ValidationResult:
    data_rows_checked: int
    missing_required_columns: tuple[str, ...]
    malformed_row_count: int
    malformed_row_numbers: tuple[int, ...]

    @property
    def is_valid(self) -> bool:
        return (
            not self.missing_required_columns
            and self.malformed_row_count == 0
        )


def validate_csv(
    input_path: Path,
    required_columns: Sequence[str],
) -> ValidationResult:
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

            missing_columns = tuple(
                column
                for column in required_columns
                if column not in normalized_header
            )

            data_rows_checked = 0
            malformed_row_count = 0
            malformed_row_numbers: list[int] = []

            for row_number, row in enumerate(reader, start=2):
                data_rows_checked += 1

                if len(row) != len(normalized_header):
                    malformed_row_count += 1
                    malformed_row_numbers.append(row_number)

    except csv.Error as exc:
        raise ValueError("CSV contains invalid quoting or formatting") from exc

    return ValidationResult(
        data_rows_checked=data_rows_checked,
        missing_required_columns=missing_columns,
        malformed_row_count=malformed_row_count,
        malformed_row_numbers=tuple(malformed_row_numbers),
    )