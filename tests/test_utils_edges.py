import io
from unittest.mock import Mock, call

import pytest

from sqlite_utils import utils


def test_rows_from_file_rejects_conflicting_extra_options():
    with pytest.raises(ValueError, match="Cannot use ignore_extras= and extras_key="):
        utils.rows_from_file(
            io.BytesIO(b"id,name\n1,Cleo,extra\n"),
            format=utils.Format.CSV,
            ignore_extras=True,
            extras_key="extra",
        )


def test_rows_from_file_rejects_scalar_json():
    with pytest.raises(
        utils.RowsFromFileBadJSON, match="JSON must be a list or a dictionary"
    ):
        utils.rows_from_file(io.BytesIO(b"42"), format=utils.Format.JSON)


def test_maximize_csv_field_size_limit_recovers_from_overflow(monkeypatch):
    setter = Mock(side_effect=[OverflowError("limit too large"), 131072])
    monkeypatch.setattr(utils.csv, "field_size_limit", setter)

    utils.maximize_csv_field_size_limit()

    assert setter.call_count == 2
    assert setter.call_args_list[0] == call(utils.sys.maxsize)
    assert 0 < setter.call_args.args[0] < utils.sys.maxsize


def test_find_spatialite_returns_first_existing_library(monkeypatch):
    paths = ("missing-library", "available-library", "another-library")
    exists = Mock(side_effect=lambda path: path in paths[1:])
    with monkeypatch.context() as patch:
        patch.setattr(utils, "SPATIALITE_PATHS", paths)
        patch.setattr(utils.os.path, "exists", exists)
        found = utils.find_spatialite()

    assert found == "available-library"
    assert exists.call_args_list == [call(paths[0]), call(paths[1])]


def test_closeable_iterator_closes_stream_before_exhaustion():
    input_rows: list[utils.Row] = [{"id": 1}, {"id": 2}]
    with io.BytesIO(b"input") as stream:
        rows = utils._CloseableIterator(iter(input_rows), stream)
        assert next(rows) == {"id": 1}
        assert not stream.closed

        rows.close()

        assert stream.closed


def test_file_progress_silent_mode_preserves_stream(monkeypatch):
    progressbar = Mock()
    monkeypatch.setattr(utils.click, "progressbar", progressbar)
    with io.BytesIO(b"hello") as stream:
        with utils.file_progress(stream, silent=True) as supplied:
            assert supplied is stream
            assert supplied.read() == b"hello"
        assert not stream.closed
    progressbar.assert_not_called()
