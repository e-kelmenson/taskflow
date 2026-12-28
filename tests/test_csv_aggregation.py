import csv

import pytest

from app.processing.csv_aggregation import aggregate_csv


def test_aggregate_csv_counts_rows_by_column_and_sorts_groups(tmp_path):
    input_path = tmp_path / "input.csv"
    output_path = tmp_path / "output.csv"

    input_path.write_text(
        "fruit,region\n"
        "Apple,west\n"
        "Banana, west \n"
        "Apple,east\n",
        encoding="utf-8",
    )

    summary = aggregate_csv(input_path, output_path, group_by="region")

    with output_path.open(newline="", encoding="utf-8") as result_file:
        rows = list(csv.reader(result_file))

    assert rows == [
        ["region", "count"],
        ["east", "1"],
        ["west", "2"],
    ]
    assert summary.input_rows == 3
    assert summary.groups_created == 2


def test_aggregate_csv_includes_blank_group_value(tmp_path):
    input_path = tmp_path / "input.csv"
    output_path = tmp_path / "output.csv"

    input_path.write_text(
        "name,region\n"
        "Ada,\n"
        "Grace,west\n",
        encoding="utf-8",
    )

    aggregate_csv(input_path, output_path, group_by="region")

    with output_path.open(newline="", encoding="utf-8") as result_file:
        rows = list(csv.reader(result_file))

    assert rows == [
        ["region", "count"],
        ["", "1"],
        ["west", "1"],
    ]


def test_aggregate_csv_rejects_missing_group_column(tmp_path):
    input_path = tmp_path / "input.csv"
    output_path = tmp_path / "output.csv"

    input_path.write_text(
        "name,region\n"
        "Ada,west\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="country"):
        aggregate_csv(input_path, output_path, group_by="country")

    assert not output_path.exists()


def test_aggregate_csv_rejects_malformed_row(tmp_path):
    input_path = tmp_path / "input.csv"
    output_path = tmp_path / "output.csv"

    input_path.write_text(
        "name,region\n"
        "Ada,west\n"
        "Grace\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="Row 3"):
        aggregate_csv(input_path, output_path, group_by="region")

    assert not output_path.exists()