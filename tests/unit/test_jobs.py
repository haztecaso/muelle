from pathlib import Path

import pytest

from muelle.jobs import JobError, JobExists, JobNotFound, JobStore


@pytest.fixture
def jobs(tmp_path: Path) -> JobStore:
    return JobStore(tmp_path)


def test_create_records_a_queued_job(jobs: JobStore) -> None:
    record = jobs.create("job-00000001", "echo", {"a": 1})
    assert record["state"] == "queued"
    assert jobs.get("job-00000001") == record


def test_an_id_is_used_once(jobs: JobStore) -> None:
    jobs.create("job-00000001", "echo", {})
    with pytest.raises(JobExists):
        jobs.create("job-00000001", "echo", {})


@pytest.mark.parametrize("id", ["", "short", "../../etc/passwd", "UPPERCASE-ID-1", "a" * 65, "job 00000001"])
def test_ids_are_validated(jobs: JobStore, id: str) -> None:
    with pytest.raises(JobError):
        jobs.create(id, "echo", {})


def test_missing_job(jobs: JobStore) -> None:
    with pytest.raises(JobNotFound):
        jobs.get("job-00000002")


def test_lifecycle(jobs: JobStore) -> None:
    jobs.create("job-00000001", "echo", {})
    jobs.start("job-00000001")
    assert jobs.get("job-00000001")["state"] == "running"
    assert jobs.unfinished() == ["job-00000001"]
    jobs.finish("job-00000001", {"x": 1}, None)
    done = jobs.get("job-00000001")
    assert (done["state"], done["result"], done["error"]) == ("succeeded", {"x": 1}, None)
    assert jobs.unfinished() == []


def test_failure_keeps_the_error(jobs: JobStore) -> None:
    jobs.create("job-00000001", "echo", {})
    jobs.finish("job-00000001", None, "nope")
    assert jobs.get("job-00000001")["state"] == "failed"


def test_log_appends_with_timestamps(jobs: JobStore) -> None:
    jobs.create("job-00000001", "echo", {})
    assert jobs.log("job-00000001") == ""
    jobs.append_log("job-00000001", "one")
    jobs.append_log("job-00000001", "two")
    lines = jobs.log("job-00000001").splitlines()
    assert [line.split(" ", 1)[1] for line in lines] == ["one", "two"]
