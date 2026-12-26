import csv

import pytest

from app.processing.csv_cleaning import clean_csv



def test_clean_csv_trims_whitespace_and_removes_duplicates(tmp_path):
    input_path = tmp_path / "input.csv"
    output_path = tmp_path / "output.csv"

    input_path.write_text(
        "name, city \n"
        "Ada, London \n"
        "Ada,London\n"
        "Grace, New York\n",
        encoding="utf-8",
    )

    summary = clean_csv(input_path, output_path)

    with output_path.open(newline="", encoding="utf-8") as result_file:
        rows = list(csv.reader(result_file))

    assert rows == [
        ["name", "city"],
        ["Ada", "London"],
        ["Grace", "New York"],
    ]
    assert summary.input_rows == 3
    assert summary.output_rows == 2
    assert summary.duplicates_removed == 1


def test_clean_csv_rejects_a_row_with_wrong_field_count(tmp_path):
    input_path = tmp_path / "input.csv"
    output_path = tmp_path / "output.csv"

    input_path.write_text(
        "name,city\n"
        "Ada,London\n"
        "Grace\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="Row 3"):
        clean_csv(input_path, output_path)

    assert not output_path.exists()