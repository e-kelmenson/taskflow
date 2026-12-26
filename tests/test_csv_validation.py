import pytest

from app.processing.csv_validation import validate_csv



def test_validate_csv_accepts_valid_file(tmp_path):
    input_path = tmp_path / "input.csv"
    input_path.write_text(
        "name,email\n"
        "Ada,ada@example.com\n"
        "Grace,grace@example.com\n",
        encoding="utf-8",
    )

    result = validate_csv(
        input_path,
        required_columns=("name", "email"),
    )

    assert result.is_valid is True
    assert result.data_rows_checked == 2
    assert result.malformed_row_count == 0
    assert result.malformed_row_numbers == ()


def test_validate_csv_reports_missing_required_columns(tmp_path):
    input_path = tmp_path / "input.csv"
    input_path.write_text(
        "name,email\n"
        "Ada,ada@example.com\n",
        encoding="utf-8",
    )

    result = validate_csv(
        input_path,
        required_columns=("name", "email", "user_id"),
    )

    assert result.is_valid is False
    assert result.missing_required_columns == ("user_id",)


def test_validate_csv_reports_rows_with_wrong_field_count(tmp_path):
    input_path = tmp_path / "input.csv"
    input_path.write_text(
        "name,email\n"
        "Ada,ada@example.com\n"
        "Grace\n"
        "Lin,lin@example.com,extra\n",
        encoding="utf-8",
    )

    result = validate_csv(input_path, required_columns=("name", "email"))

    assert result.is_valid is False
    assert result.data_rows_checked == 3
    assert result.malformed_row_count == 2
    assert result.malformed_row_numbers == (3, 4)


@pytest.mark.parametrize(
    "contents",
    [
        "",
        "name,,email\nAda,ignored,ada@example.com\n",
        "name,email,name\nAda,ada@example.com,Ada\n",
    ],
)
def test_validate_csv_rejects_empty_or_ambiguous_headers(tmp_path, contents):
    input_path = tmp_path / "input.csv"
    input_path.write_text(contents, encoding="utf-8")

    with pytest.raises(ValueError):
        validate_csv(input_path, required_columns=())

