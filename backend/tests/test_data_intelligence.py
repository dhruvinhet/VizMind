"""Deterministic data intelligence layer tests."""

import hashlib
from datetime import datetime
from pathlib import Path

import pytest
from openpyxl import Workbook  # type: ignore[import-untyped]
from pydantic import ValidationError

from app.data import Dataset, DatasetAnalyzer
from app.data.exceptions import (
    CorruptedExcelError,
    DuplicateColumnsError,
    EmptyDatasetError,
    InvalidEncodingError,
    MalformedDataError,
    UnsupportedFileTypeError,
)
from app.data.loader import DataLoadLimits, DatasetLoader
from app.data.relationships import RelationshipKind
from app.data.schema import PhysicalType, SemanticType
from app.data.statistics import calculate_categorical


def _write_csv(path: Path, content: str, *, encoding: str = "utf-8") -> Path:
    path.write_text(content, encoding=encoding, newline="")
    return path


def _sample_csv(path: Path) -> Path:
    return _write_csv(
        path,
        "id,region,sales,active,ordered_at\n"
        "1,EMEA,10.5,true,2026-01-01\n"
        "2,APAC,20.5,false,2026-01-02\n"
        "3,EMEA,,true,2026-01-03\n",
    )


def test_csv_handles_utf8_bom_semicolon_and_normalized_headers(
    tmp_path: Path,
) -> None:
    source = _write_csv(
        tmp_path / "regional.csv",
        "\ufeff Region ; Revenue \nNorth;1,200\nSouth;950\n",
    )

    dataset = DatasetAnalyzer().analyze(source)

    assert dataset.raw_dataframe.columns == ("Region", "Revenue")
    assert dataset.row_count == 2


def test_loader_enforces_row_and_cell_budgets(tmp_path: Path) -> None:
    source = _write_csv(tmp_path / "too-many.csv", "name,value\na,1\nb,2\n")
    analyzer = DatasetAnalyzer(
        loader=DatasetLoader(
            DataLoadLimits(max_rows=1, max_cells=2, max_cell_characters=10)
        )
    )

    with pytest.raises(MalformedDataError) as error:
        analyzer.analyze(source)

    assert error.value.issues[0].code == "row_limit_exceeded"


def test_currency_percent_boolean_and_common_dates_are_inferred(
    tmp_path: Path,
) -> None:
    source = _write_csv(
        tmp_path / "business.csv",
        "amount,rate,active,booked\n"
        '"$1,200.50",12%,yes,23-Jul-2026\n'
        '"(€200.00)",5%,no,24-Jul-2026\n',
    )

    dataset = DatasetAnalyzer().analyze(source)
    columns = {column.name: column for column in dataset.columns}

    assert columns["amount"].semantic_type is SemanticType.NUMERIC
    assert columns["rate"].semantic_type is SemanticType.NUMERIC
    assert columns["active"].semantic_type is SemanticType.BOOLEAN
    assert columns["booked"].semantic_type is SemanticType.TEMPORAL
    assert columns["rate"].statistics.numeric is not None
    assert columns["rate"].statistics.numeric.mean == pytest.approx(0.085)


def test_nested_json_fails_with_actionable_error(tmp_path: Path) -> None:
    source = tmp_path / "nested.json"
    source.write_text('[{"region":"North","details":{"sales":10}}]', encoding="utf-8")

    with pytest.raises(MalformedDataError) as error:
        DatasetAnalyzer().analyze(source)

    assert error.value.issues[0].code == "nested_json_not_supported"


def test_categorical_frequency_is_bounded_but_cardinality_is_exact() -> None:
    statistics = calculate_categorical(
        tuple(f"category-{index}" for index in range(150))
    )

    assert statistics.unique_count == 150
    assert len(statistics.frequency) == 100


def test_csv_loading_returns_canonical_immutable_dataset(tmp_path: Path) -> None:
    """CSV sources produce the canonical model with tuple-backed raw data."""
    source = _sample_csv(tmp_path / "sales.csv")

    dataset = DatasetAnalyzer().analyze(source)

    assert isinstance(dataset, Dataset)
    assert dataset.source_type == "csv"
    assert dataset.row_count == 3
    assert dataset.column_count == 5
    assert dataset.raw_dataframe.columns == (
        "id",
        "region",
        "sales",
        "active",
        "ordered_at",
    )
    assert dataset.schema is dataset.dataset_schema
    assert dataset.raw_dataframe.rows[0][2] == "10.5"
    with pytest.raises(ValidationError):
        dataset.name = "changed"  # type: ignore[misc]


def test_excel_loading_preserves_sheet_and_temporal_values(tmp_path: Path) -> None:
    """XLSX loading uses the requested sheet and retains typed cell values."""
    source = tmp_path / "workbook.xlsx"
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = "Metrics"
    worksheet.append(("id", "captured_at", "value"))
    worksheet.append((1, datetime(2026, 1, 1, 8, 30), 12.5))
    worksheet.append((2, datetime(2026, 1, 2, 9, 0), 13.5))
    workbook.save(source)
    workbook.close()

    dataset = DatasetAnalyzer().analyze(source, sheet_name="Metrics")

    assert dataset.source_type == "excel"
    assert dataset.metadata.sheet_name == "Metrics"
    assert dataset.metadata.encoding is None
    assert dataset.dataset_schema.temporal_columns == ("captured_at",)
    assert isinstance(dataset.raw_dataframe.rows[0][1], datetime)


def test_json_loading_supports_records_and_column_arrays(tmp_path: Path) -> None:
    """Both supported JSON tabular orientations produce the same schema shape."""
    records = tmp_path / "records.json"
    records.write_text(
        '[{"id":1,"group":"A"},{"id":2,"group":"B"}]',
        encoding="utf-8",
    )
    columns = tmp_path / "columns.json"
    columns.write_text(
        '{"id":[1,2],"group":["A","B"]}',
        encoding="utf-8",
    )

    record_dataset = DatasetAnalyzer().analyze(records)
    column_dataset = DatasetAnalyzer().analyze(columns)

    assert record_dataset.raw_dataframe.rows == column_dataset.raw_dataframe.rows
    assert record_dataset.dataset_schema.identifier_columns == ("id",)
    assert record_dataset.metadata.format == "json"


def test_schema_inference_detects_required_type_families(tmp_path: Path) -> None:
    """Physical and structural types follow deterministic value rules."""
    dataset = DatasetAnalyzer().analyze(_sample_csv(tmp_path / "types.csv"))
    columns = {column.name: column for column in dataset.columns}

    assert columns["id"].physical_type is PhysicalType.INTEGER
    assert columns["id"].semantic_type is SemanticType.IDENTIFIER
    assert columns["sales"].physical_type is PhysicalType.FLOAT
    assert columns["sales"].semantic_type is SemanticType.NUMERIC
    assert columns["region"].semantic_type is SemanticType.CATEGORICAL
    assert columns["active"].semantic_type is SemanticType.BOOLEAN
    assert columns["ordered_at"].semantic_type is SemanticType.TEMPORAL
    assert dataset.dataset_schema.primary_keys == ("id",)
    assert dataset.dataset_schema.index_columns == ("id",)


def test_column_statistics_are_exact_and_auditable(tmp_path: Path) -> None:
    """Numeric, categorical, boolean, and temporal statistics are generated."""
    dataset = DatasetAnalyzer().analyze(_sample_csv(tmp_path / "stats.csv"))
    columns = {column.name: column for column in dataset.columns}

    numeric = columns["sales"].statistics.numeric
    assert numeric is not None
    assert numeric.mean == 15.5
    assert numeric.median == 15.5
    assert numeric.minimum == 10.5
    assert numeric.maximum == 20.5
    assert numeric.variance == 25.0
    assert numeric.quartiles is not None
    assert numeric.quartiles.first == 13.0

    categorical = columns["region"].statistics.categorical
    assert categorical is not None
    assert categorical.unique_count == 2
    assert categorical.top_values[0].value == "EMEA"
    assert categorical.top_values[0].count == 2

    boolean = columns["active"].statistics.boolean
    assert boolean is not None
    assert (boolean.true_count, boolean.false_count) == (2, 1)

    temporal = columns["ordered_at"].statistics.temporal
    assert temporal is not None
    assert temporal.span_seconds == 172800.0


def test_quality_score_uses_documented_weighted_factors(tmp_path: Path) -> None:
    """Quality scoring combines completeness, duplicates, consistency, and IDs."""
    dataset = DatasetAnalyzer().analyze(_sample_csv(tmp_path / "quality.csv"))
    profile = dataset.profile

    assert profile.duplicate_row_count == 0
    assert profile.quality_components.completeness == pytest.approx(0.933333)
    assert profile.quality_components.row_uniqueness == 1.0
    assert profile.quality_components.column_consistency == 1.0
    assert profile.quality_components.identifier_uniqueness == 1.0
    assert profile.quality_score == 97.33


def test_relationship_detection_finds_shared_ids_and_foreign_keys(
    tmp_path: Path,
) -> None:
    """Cross-dataset discovery reports evidence without joining either table."""
    customers = _write_csv(
        tmp_path / "customers.csv",
        "customer_id,name\n1,Ada\n2,Lin\n3,Sam\n",
    )
    orders = _write_csv(
        tmp_path / "orders.csv",
        "order_id,customer_id,amount\n10,1,5\n11,1,7\n12,2,9\n",
    )
    analyzer = DatasetAnalyzer()
    left = analyzer.analyze(customers)
    right = analyzer.analyze(orders)

    graph = analyzer.compare_relationships(left, right)

    assert graph.identical_column_names == ("customer_id",)
    assert graph.shared_identifiers == ("customer_id",)
    assert {edge.kind for edge in graph.edges} >= {
        RelationshipKind.IDENTICAL_COLUMN_NAME,
        RelationshipKind.SHARED_IDENTIFIER,
        RelationshipKind.FOREIGN_KEY_CANDIDATE,
    }
    foreign = next(
        edge
        for edge in graph.edges
        if edge.kind is RelationshipKind.FOREIGN_KEY_CANDIDATE
        and edge.left_column == "customer_id"
        and edge.right_column == "customer_id"
    )
    assert foreign.overlap_ratio == 1.0
    assert left.row_count == 3
    assert right.row_count == 3


def test_metadata_is_stable_and_source_derived(tmp_path: Path) -> None:
    """Metadata records checksum, size, loader, format, and analysis version."""
    source = _sample_csv(tmp_path / "metadata.csv")
    expected_content = source.read_bytes()

    first = DatasetAnalyzer().analyze(source)
    second = DatasetAnalyzer().analyze(source)

    assert first.dataset_id == second.dataset_id
    assert first.metadata.checksum == hashlib.sha256(expected_content).hexdigest()
    assert first.metadata.file_size == len(expected_content)
    assert first.metadata.loader == "csv"
    assert first.metadata.format == "csv"
    assert first.metadata.encoding == "utf-8"
    assert first.metadata.analysis_version == "1.0"
    assert first.metadata.created_at.tzinfo is not None


@pytest.mark.parametrize("suffix", [".txt", ""])
def test_unsupported_files_return_structured_errors(
    tmp_path: Path,
    suffix: str,
) -> None:
    """Unknown formats are rejected through a stable issue contract."""
    source = tmp_path / f"dataset{suffix}"
    source.write_text("data", encoding="utf-8")

    with pytest.raises(UnsupportedFileTypeError) as error:
        DatasetAnalyzer().analyze(source)

    assert error.value.issues[0].code == "unsupported_file_type"


def test_malformed_parquet_returns_structured_error(tmp_path: Path) -> None:
    """A supported Parquet extension does not bypass content validation."""
    source = tmp_path / "dataset.parquet"
    source.write_text("data", encoding="utf-8")

    with pytest.raises(MalformedDataError) as error:
        DatasetAnalyzer().analyze(source)

    assert error.value.issues[0].code == "malformed_parquet"


@pytest.mark.parametrize(
    ("name", "content"),
    [
        ("empty.csv", "id,name\n"),
        ("empty.json", "[]"),
    ],
)
def test_empty_datasets_are_rejected(
    tmp_path: Path,
    name: str,
    content: str,
) -> None:
    """Header-only and empty-record sources cannot produce a Dataset."""
    source = tmp_path / name
    source.write_text(content, encoding="utf-8")

    with pytest.raises(EmptyDatasetError) as error:
        DatasetAnalyzer().analyze(source)

    assert error.value.issues[0].code == "empty_dataset"


def test_duplicate_columns_are_rejected(tmp_path: Path) -> None:
    """Duplicate flat-file headers are reported before schema inference."""
    source = _write_csv(tmp_path / "duplicate.csv", "id,id\n1,2\n")

    with pytest.raises(DuplicateColumnsError) as error:
        DatasetAnalyzer().analyze(source)

    assert error.value.issues[0].affected_fields == ("id",)


def test_malformed_json_and_csv_are_rejected(tmp_path: Path) -> None:
    """Malformed textual inputs produce structured parse errors."""
    malformed_json = tmp_path / "bad.json"
    malformed_json.write_text('[{"id": 1}', encoding="utf-8")
    malformed_csv = tmp_path / "bad.csv"
    malformed_csv.write_text('id,name\n1,"unfinished', encoding="utf-8")

    with pytest.raises(MalformedDataError) as json_error:
        DatasetAnalyzer().analyze(malformed_json)
    with pytest.raises(MalformedDataError) as csv_error:
        DatasetAnalyzer().analyze(malformed_csv)

    assert json_error.value.issues[0].code == "malformed_json"
    assert csv_error.value.issues[0].code == "malformed_csv"


def test_invalid_encoding_is_rejected(tmp_path: Path) -> None:
    """Unknown codecs return a structured invalid-encoding issue."""
    source = _write_csv(tmp_path / "encoding.csv", "id\n1\n")

    with pytest.raises(InvalidEncodingError) as error:
        DatasetAnalyzer().analyze(source, encoding="not-a-real-codec")

    assert error.value.issues[0].code == "invalid_encoding"


def test_corrupted_excel_is_rejected(tmp_path: Path) -> None:
    """Unreadable XLSX sources return a structured workbook error."""
    source = tmp_path / "corrupted.xlsx"
    source.write_bytes(b"not an xlsx archive")

    with pytest.raises(CorruptedExcelError) as error:
        DatasetAnalyzer().analyze(source)

    assert error.value.issues[0].code == "corrupted_excel"


def test_large_dataset_analysis_is_complete_and_deterministic(tmp_path: Path) -> None:
    """A 10,000-row source is fully analyzed without sampling the dataset."""
    source = tmp_path / "large.csv"
    rows = ["id,group,value"]
    rows.extend(f"{index},G{index % 10},{index * 0.5}" for index in range(10_000))
    source.write_text("\n".join(rows), encoding="utf-8")

    first = DatasetAnalyzer().analyze(source)
    second = DatasetAnalyzer().analyze(source)

    assert first.row_count == 10_000
    assert first.columns[0].cardinality == 10_000
    assert first.profile.numeric_statistics[0].statistics.maximum == 4999.5
    assert first.profile.quality_score == 100.0
    assert first == second
