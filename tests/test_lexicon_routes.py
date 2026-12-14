"""Test lexicon routes."""

import typing
from pathlib import Path

import pytest
from fastapi import status

from mink.core import return_codes
from tests.utils import HEADERS, call_route, check_resource_loop


@pytest.fixture(scope="module")
def lexicon() -> typing.Generator[str, None, None]:
    """Test creating a lexicon."""
    response = call_route("POST", "/lexicon/create", status_code=status.HTTP_201_CREATED, headers=HEADERS)
    json_data = response.json()
    assert json_data.get("return_code") == return_codes.CREATED_RESOURCE.code, f"Lexicon creation failed: {json_data}"
    resource_id = json_data.get("resource_id")
    assert json_data.get("resource_id") is not None, "Resource ID should not be None"
    yield resource_id

    # Teardown: remove resource after all tests are done
    # call_route("POST", f"/lexicon/job/abort/{resource_id}", headers=HEADERS, fail_ok=True)
    response = call_route("DELETE", f"/lexicon/remove/{resource_id}", headers=HEADERS)
    json_data = response.json()
    assert json_data.get("return_code") == return_codes.REMOVED_RESOURCE.code, f"Lexicon removal failed: {json_data}"


@pytest.mark.lexicon
def test_list_lexicons(lexicon: str) -> None:
    """Test listing lexicons."""
    response = call_route("GET", "/lexicon/list", headers=HEADERS)
    json_data = response.json()
    assert isinstance(json_data.get("resources"), list), "Response should be a list of resources"
    assert lexicon in json_data.get("resources", []), f"Lexicon {lexicon} should be in the list of lexicons"


@pytest.fixture(scope="module")
def lexicon_with_data(lexicon: str) -> str:
    """Ensure a lexicon exists and a data file is uploaded."""
    with (
        Path("tests/test_data/test_lexicon_data.jsonl").open("rb") as f1,
    ):
        call_route(
            "PUT",
            f"/lexicon/sources/upload/{lexicon}",
            status_code=status.HTTP_201_CREATED,
            headers=HEADERS,
            files=[
                ("files", ("test_lexicon.jsonl", f1)),
            ],
        )
    return lexicon


@pytest.mark.lexicon
def test_manage_lexicon_sources(lexicon_with_data: str) -> None:
    """Test manage lexicon sources routes."""
    routes = [
        ("GET", f"/lexicon/sources/list/{lexicon_with_data}", None),
        ("GET", f"/lexicon/sources/download/{lexicon_with_data}", None),
        ("DELETE", f"/lexicon/sources/remove/{lexicon_with_data}", "remove=test_lexicon.jsonl"),
    ]
    for method, path, query in routes:
        response = call_route(method, path, query=query, headers=HEADERS)
        if path.startswith("/lexicon/sources/list/"):
            json_data = response.json()
            assert isinstance(json_data.get("contents"), list), "Response should be a list of sources"
            assert len(json_data.get("contents", [])) > 0, "There should be at least one source file in the list"
        elif path.startswith("/lexicon/sources/download/"):
            assert response.headers.get("Content-Disposition") is not None, (
                "Download response should have Content-Disposition header"
            )
            assert len(response.content) > 0, "Downloaded file should not be empty"
        elif path.startswith("/lexicon/sources/remove/"):
            json_data = response.json()
            assert json_data.get("return_code") == return_codes.REMOVED_CONTENT.code, (
                f"Source removal failed: {json_data}"
            )


@pytest.fixture(scope="module")
def lexicon_with_data_and_config(lexicon: str) -> str:
    """Ensure a lexicon exists and data and config are uploaded."""
    with (
        Path("tests/test_data/test_lexicon_data.jsonl").open("rb") as f1,
    ):
        call_route(
            "PUT",
            f"/lexicon/sources/upload/{lexicon}",
            status_code=status.HTTP_201_CREATED,
            headers=HEADERS,
            files=[
                ("files", ("test_lexicon1.jsonl", f1)),
                ("files", ("test_lexicon2.jsonl", f1)),
            ],
        )

    with Path("tests/test_data/test_lexicon_config.yaml").open("rb") as f:
        call_route(
            "PUT",
            f"/lexicon/config/upload/{lexicon}",
            status_code=status.HTTP_201_CREATED,
            headers=HEADERS,
            files=[("file", ("config.yaml", f))],
        )
    return lexicon


@pytest.mark.lexicon
def test_download_lexicon_config(lexicon_with_data_and_config: str) -> None:
    """Test download config route."""
    response = call_route("GET", f"/lexicon/config/download/{lexicon_with_data_and_config}", headers=HEADERS)
    assert len(response.content) > 0, "Downloaded file should not be empty"


@pytest.fixture(scope="module")
def lexicon_processed(lexicon_with_data_and_config: str) -> str:
    """Ensure a lexicon is processed."""
    call_route("PUT", f"/lexicon/job/run/{lexicon_with_data_and_config}", headers=HEADERS)
    json_data = check_resource_loop(resource_id=lexicon_with_data_and_config, process_name="karp_pipeline")
    karp_status = json_data.get("job", {}).get("status", {}).get("karp_pipeline")
    assert karp_status == "done", f"Lexicon processing failed. Karp pipeline status: {karp_status}"
    return lexicon_with_data_and_config


@pytest.mark.lexicon
def test_manage_lexicon_exports(lexicon_processed: str) -> None:
    """Test manage lexicon exports routes."""
    routes = [
        ("GET", f"/lexicon/exports/list/{lexicon_processed}", None),
        ("GET", f"/lexicon/exports/download/{lexicon_processed}", None),
        ("DELETE", f"/lexicon/exports/remove/{lexicon_processed}", None),
    ]
    for method, path, query in routes:
        response = call_route(method, path, query=query, headers=HEADERS)
        if path.startswith("/lexicon/exports/list/"):
            json_data = response.json()
            assert isinstance(json_data.get("contents"), list), "Response should be a list of exports"
        elif path.startswith("/lexicon/exports/download/"):
            assert response.headers.get("Content-Disposition") is not None, (
                "Download response should have Content-Disposition header"
            )
            assert response.headers.get("Content-Type") == "application/zip", "Download response should be a zip file"
            assert len(response.content) > 0, "Downloaded exports file should not be empty"
        elif path.startswith("/lexicon/exports/remove/"):
            json_data = response.json()
            assert json_data.get("return_code") == return_codes.REMOVED_CONTENT.code, (
                f"Exports removal failed: {json_data}"
            )


@pytest.mark.lexicon
def test_processing_lexicons(lexicon_processed: str) -> None:
    """Test routes for processing lexicons."""
    routes = [
        ("PUT", f"/lexicon/job/run/{lexicon_processed}", None),  # No process name because we want to abort before done
        ("POST", f"/lexicon/job/abort/{lexicon_processed}", None),
        ("PUT", f"/lexicon/job/run/{lexicon_processed}", "karp_pipeline"),  # Needs to run again after output removal
        ("PUT", f"/lexicon/karps/install/{lexicon_processed}", "karps"),
        ("DELETE", f"/lexicon/karps/uninstall/{lexicon_processed}", None),
        ("PUT", f"/lexicon/karpred/install/{lexicon_processed}", "karpred"),
        ("DELETE", f"/lexicon/karpred/uninstall/{lexicon_processed}", None),
    ]
    for method, path, process_name in routes:
        call_route(method, path, headers=HEADERS)

        if process_name:
            json_data = check_resource_loop(resource_id=lexicon_processed, process_name=process_name, timeout=60)
            status = json_data.get("job", {}).get("status", {}).get(process_name)
            assert status == "done", f"{process_name} installation failed. Status: {status}"


@pytest.mark.lexicon
def test_get_karp_config() -> None:
    """Test getting Karp config."""
    response = call_route("GET", "/lexicon/karp-pipeline/get-user-config-schema", headers=HEADERS)
    json_data = response.json()
    assert json_data.get("return_code") == return_codes.LISTING_CONTENT.code, f"Getting Karp config failed: {json_data}"
    schema = json_data.get("schema")
    assert isinstance(schema, dict), "Karp config schema should be a dictionary"
