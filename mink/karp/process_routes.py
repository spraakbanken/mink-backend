"""Routes related to processing lexicons with Karp Pipeline."""

import time
from typing import cast

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse

from mink.core import exceptions, models, registry, return_codes, route_utils, utils
from mink.core.logging import logger
from mink.core.resource_specs import get_spec
from mink.core.status import Status
from mink.karp import models as karp_models
from mink.karp.jobs import KarpDefaultJob, KarpJob
from mink.karp.spec import LEXICON, ProcessName
from mink.karp.storage import storage
from mink.sb_auth import login

router = APIRouter(tags=["Manage Lexicons"], prefix="/lexicon")
sbauth_corpus = get_spec(LEXICON).sbauth_resource_type
lexicon = str(LEXICON)
AUTH_LEXICON_WRITE = login.AuthDependency(min_level="WRITE", sbauth_resource_type=sbauth_corpus, resource_type=lexicon)


def _require_job(job: object) -> KarpJob:
    """Ensure that 'job' is a Karp job, raise an error if not."""
    if not isinstance(job, KarpJob):
        raise exceptions.MinkHTTPException(
            return_code=return_codes.INVALID_RESOURCE_TYPE, info="Expected a lexicon resource"
        )
    return cast(KarpJob, job)


@router.put(
    "/job/run/{resource_id}",
    operation_id="run-lexicon-job",
    response_model=models.StatusResponse,
    responses={
        **models.common_auth_error_responses,
        status.HTTP_400_BAD_REQUEST: {
            "model": models.BaseErrorResponse,
            "content": {
                "application/json": {
                    "example": {
                        "status": "error",
                        "message": return_codes.INVALID_CONFIG.message,
                        "return_code": return_codes.INVALID_CONFIG.code,
                        "info": "The importer in your config file is incompatible with your source files",
                        "current_importer": "text_import",
                        "expected_importer": "xml_import",
                    }
                }
            },
        },
        status.HTTP_404_NOT_FOUND: {
            "model": models.ErrorResponse404File,
            "content": {
                "application/json": {
                    "example": {
                        "status": "error",
                        "message": return_codes.FILE_NOT_FOUND.message,
                        "return_code": return_codes.FILE_NOT_FOUND.code,
                        "info": "No source files found for this resource",
                    }
                }
            },
        },
        status.HTTP_500_INTERNAL_SERVER_ERROR: {
            "model": models.ErrorResponse500,
            "content": {
                "application/json": {
                    "example": {
                        "status": "error",
                        "message": return_codes.FAILED_QUEUING.message,
                        "return_code": return_codes.FAILED_QUEUING.code,
                        "info": "BaseException",
                    }
                }
            },
        },
    },
)
async def run_karp_pipeline(
    auth_data: dict = Depends(AUTH_LEXICON_WRITE),
) -> JSONResponse:
    """Add a Karp pipeline job to the queue.

    There can only be one active job ('run' or 'install') for each resource at a time. A job must finish or be
    aborted before a new one can be started.

    ### Example

    ```bash
    curl -X PUT '{{host}}/lexicon/job/run/<resource_id>' -H 'Authorization: Bearer YOUR_JWT'
    ```
    """
    resource_id = auth_data["resource_id"]

    # Get info item, check for changes and remove exports if necessary
    source_changed = config_changed = False
    try:
        info_item = route_utils.get_info_from_auth(auth_data)
        if info_item.job.started:
            source_changed, config_changed = storage.get_file_changes(resource_id, info_item)
    except Exception as e:
        raise exceptions.MinkHTTPException(return_code=return_codes.FAILED_RUNNING, info=str(e)) from e
    if source_changed or config_changed:
        try:
            job = _require_job(info_item.job)
            karp_output = job.clean()
            logger.debug(f"Removed outdated Karp output before running Karp pipeline. Output: {karp_output}")
        except Exception as e:
            raise exceptions.MinkHTTPException(
                return_code=return_codes.FAILED_RUNNING,
                info=f"Failed to remove outdated export files before running Karp pipeline: {e}",
            ) from e

    # Check that all required files are present
    job = _require_job(info_item.job)
    job.check_requirements()

    # Queue job
    try:
        job = registry.add_to_queue(job)
    except Exception as e:
        raise exceptions.MinkHTTPException(return_code=return_codes.FAILED_QUEUING, info=str(e)) from e

    job.set_status(Status.waiting, ProcessName.karp_pipeline)

    # Wait a few seconds to check whether anything terminated early
    time.sleep(2)
    return utils.response(return_code=return_codes.CHECKED_STATUS, **route_utils.make_status_response(info_item))


@router.post(
    "/job/abort/{resource_id}",
    operation_id="abort-lexicon-job",
    response_model=models.BaseResponse,
    responses={
        status.HTTP_200_OK: {
            "content": {
                "application/json": {
                    "example": {
                        "status": "success",
                        "message": return_codes.ABORTED_JOB.message,
                        "return_code": return_codes.ABORTED_JOB.code,
                    }
                }
            }
        },
        **models.common_auth_error_responses,
        status.HTTP_404_NOT_FOUND: {
            "model": models.ErrorResponse404File,
            "content": {
                "application/json": {
                    "example": {
                        "status": "error",
                        "message": return_codes.NO_RUNNING_JOB.message,
                        "return_code": return_codes.NO_RUNNING_JOB.code,
                    }
                }
            },
        },
        status.HTTP_500_INTERNAL_SERVER_ERROR: {
            "model": models.ErrorResponse500,
            "content": {
                "application/json": {
                    "example": {
                        "status": "error",
                        "message": return_codes.FAILED_ABORTING.message,
                        "return_code": return_codes.FAILED_ABORTING.code,
                        "info": "BaseException",
                    }
                }
            },
        },
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": models.BaseErrorResponse,
            "content": {
                "application/json": {
                    "example": {
                        "status": "error",
                        "message": return_codes.PROCESS_RUNNING.message,
                        "return_code": return_codes.PROCESS_RUNNING.code,
                        "info": "Cannot abort job while syncing files",
                    }
                }
            },
        },
    },
)
async def abort_job(auth_data: dict = Depends(AUTH_LEXICON_WRITE)) -> JSONResponse:
    """Abort the currently running job for the resource.

    If the job is in the queue but not yet running, it will be removed from the queue. If the job is running, it will be
    stopped.

    ### Example

    ```bash
    curl -X POST '{{host}}/lexicon/job/abort/<resource_id>' -H 'Authorization: Bearer YOUR_JWT'
    ```
    """
    resource_id = auth_data["resource_id"]
    job = _require_job(registry.get(resource_id).job)
    # Waiting
    if job.status.is_waiting():
        try:
            registry.pop_from_queue(job)
            job.set_status(Status.aborted)
            return utils.response(return_code=return_codes.ABORTED_JOB, job_status=job.status.serialize())
        except Exception as e:
            raise exceptions.MinkHTTPException(return_code=return_codes.FAILED_UNQUEUING, info=str(e)) from e
    # No running job
    if not job.status.is_running():
        raise exceptions.MinkHTTPException(return_code=return_codes.NO_RUNNING_JOB)
    # Running job, try to abort
    try:
        job = _require_job(job)
        job.abort()
    except exceptions.ProcessNotRunningError as e:
        raise exceptions.MinkHTTPException(return_code=return_codes.NO_RUNNING_JOB) from e
    except Exception as e:
        raise exceptions.MinkHTTPException(return_code=return_codes.FAILED_ABORTING, info=str(e)) from e
    return utils.response(return_code=return_codes.ABORTED_JOB, job_status=job.status.serialize())


@router.put(
    "/karps/install/{resource_id}",
    operation_id="install-karps",
    response_model=models.StatusResponse,
    responses={
        **models.common_auth_error_responses,
        status.HTTP_500_INTERNAL_SERVER_ERROR: {
            "model": models.ErrorResponse500,
            "content": {
                "application/json": {
                    "example": {
                        "status": "error",
                        "message": return_codes.FAILED_QUEUING.message,
                        "return_code": return_codes.FAILED_QUEUING.code,
                        "info": "BaseException",
                    }
                }
            },
        },
    },
)
async def install_karps(auth_data: dict = Depends(AUTH_LEXICON_WRITE)) -> JSONResponse:
    """Install the resource in Karp's search mode.

    ### Example

    ```bash
    curl -X PUT '{{host}}/lexicon/karps/install/<resource_id>' -H 'Authorization: Bearer YOUR_JWT'
    ```
    """
    resource_id = auth_data["resource_id"]

    # Get info_item, check for changes and remove exports if necessary
    sources_changed = config_changed = False
    try:
        info_item = route_utils.get_info_from_auth(auth_data)
        if info_item.job.started:
            sources_changed, config_changed = storage.get_file_changes(resource_id, info_item)
    except Exception as e:
        raise exceptions.MinkHTTPException(return_code=return_codes.FAILED_RUNNING, info=str(e)) from e
    if sources_changed or config_changed:
        try:
            job = _require_job(info_item.job)
            karp_output = job.clean()
            logger.debug(f"Removed outdated Karp output before running Karp pipeline. Output: {karp_output}")
        except Exception as e:
            raise exceptions.MinkHTTPException(
                return_code=return_codes.FAILED_RUNNING,
                info=f"Failed to remove outdated export files before running Karp pipeline: {e}",
            ) from e

    # Queue job
    job = _require_job(info_item.job)
    try:
        job = registry.add_to_queue(job)
    except Exception as e:
        raise exceptions.MinkHTTPException(return_code=return_codes.FAILED_QUEUING, info=str(e)) from e

    job.set_status(Status.waiting, ProcessName.karps)

    # Wait a few seconds to check whether anything terminated early
    time.sleep(2)
    return utils.response(return_code=return_codes.CHECKED_STATUS, **route_utils.make_status_response(info_item))


@router.delete(
    "/karps/uninstall/{resource_id}",
    operation_id="uninstall-karps",
    response_model=models.BaseResponse,
    responses={
        status.HTTP_200_OK: {
            "content": {
                "application/json": {
                    "example": {
                        "status": "success",
                        "message": return_codes.UNINSTALLED.message,
                        "return_code": return_codes.UNINSTALLED.code,
                        "info": "Uninstalled from Karp's search mode",
                    }
                }
            }
        },
        **models.common_auth_error_responses,
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": models.BaseErrorResponse,
            "content": {
                "application/json": {
                    "example": {
                        "status": "error",
                        "message": return_codes.PROCESS_RUNNING.message,
                        "return_code": return_codes.PROCESS_RUNNING.code,
                        "info": "Cannot uninstall while a job is running",
                    }
                }
            },
        },
        status.HTTP_500_INTERNAL_SERVER_ERROR: {
            "model": models.ErrorResponse500,
            "content": {
                "application/json": {
                    "example": {
                        "status": "error",
                        "message": return_codes.FAILED_UNINSTALLING.message,
                        "return_code": return_codes.FAILED_UNINSTALLING.code,
                        "info": "Error when uninstalling from Karp's search mode",
                    }
                }
            },
        },
    },
)
async def uninstall_karps(auth_data: dict = Depends(AUTH_LEXICON_WRITE)) -> JSONResponse:
    """Uninstall the lexicon from Karp's search mode.

    ### Example

    ```bash
    curl -X DELETE '{{host}}/lexicon/karps/uninstall/<resource_id>' -H 'Authorization: Bearer YOUR_JWT'
    ```
    """
    resource_id = auth_data["resource_id"]
    # Check if there is an active job
    job = _require_job(registry.get(resource_id).job)
    if job.status.is_running():
        raise exceptions.MinkHTTPException(
            return_code=return_codes.PROCESS_RUNNING, info="Cannot uninstall while a job is running"
        )

    try:
        job = _require_job(job)
        warnings, output = job.uninstall_karps()
        return utils.response(
            return_code=return_codes.UNINSTALLED,
            info="Uninstalled from Karp's search mode",
            output=output,
            warnings=warnings,
        )
    except Exception as e:
        raise exceptions.MinkHTTPException(
            return_code=return_codes.FAILED_UNINSTALLING, info=f"Error when uninstalling from Karp's search mode: {e}"
        ) from e


@router.put(
    "/karpred/install/{resource_id}",
    operation_id="install-karpred",
    response_model=models.StatusResponse,
    responses={
        **models.common_auth_error_responses,
        status.HTTP_500_INTERNAL_SERVER_ERROR: {
            "model": models.ErrorResponse500,
            "content": {
                "application/json": {
                    "example": {
                        "status": "error",
                        "message": return_codes.FAILED_QUEUING.message,
                        "return_code": return_codes.FAILED_QUEUING.code,
                        "info": "BaseException",
                    }
                }
            },
        },
    },
)
async def install_karpred(auth_data: dict = Depends(AUTH_LEXICON_WRITE)) -> JSONResponse:
    """Install the resource in Karp's edit mode.

    ### Example

    ```bash
    curl -X PUT '{{host}}/lexicon/karpred/install/<resource_id>' -H 'Authorization: Bearer YOUR_JWT'
    ```
    """
    resource_id = auth_data["resource_id"]

    # Get info_item, check for changes and remove exports if necessary
    sources_changed = config_changed = False
    try:
        info_item = route_utils.get_info_from_auth(auth_data)
        if info_item.job.started:
            sources_changed, config_changed = storage.get_file_changes(resource_id, info_item)
    except Exception as e:
        raise exceptions.MinkHTTPException(return_code=return_codes.FAILED_RUNNING, info=str(e)) from e
    if sources_changed or config_changed:
        try:
            job = _require_job(info_item.job)
            karp_output = job.clean()
            logger.debug(f"Removed outdated Karp output before running Karp pipeline. Output: {karp_output}")
        except Exception as e:
            raise exceptions.MinkHTTPException(
                return_code=return_codes.FAILED_RUNNING,
                info=f"Failed to remove outdated export files before running Karp pipeline: {e}",
            ) from e

    # Queue job
    job = _require_job(info_item.job)
    try:
        job = registry.add_to_queue(job)
    except Exception as e:
        raise exceptions.MinkHTTPException(return_code=return_codes.FAILED_QUEUING, info=str(e)) from e

    job.set_status(Status.waiting, ProcessName.karpred)

    # Wait a few seconds to check whether anything terminated early
    time.sleep(2)
    return utils.response(return_code=return_codes.CHECKED_STATUS, **route_utils.make_status_response(info_item))


@router.delete(
    "/karpred/uninstall/{resource_id}",
    operation_id="uninstall-karpred",
    response_model=models.BaseResponse,
    responses={
        status.HTTP_200_OK: {
            "content": {
                "application/json": {
                    "example": {
                        "status": "success",
                        "message": return_codes.UNINSTALLED.message,
                        "return_code": return_codes.UNINSTALLED.code,
                        "info": "Uninstalled from Karp's edit mode",
                    }
                }
            }
        },
        **models.common_auth_error_responses,
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": models.BaseErrorResponse,
            "content": {
                "application/json": {
                    "example": {
                        "status": "error",
                        "message": return_codes.PROCESS_RUNNING.message,
                        "return_code": return_codes.PROCESS_RUNNING.code,
                        "info": "Cannot uninstall while a job is running",
                    }
                }
            },
        },
        status.HTTP_500_INTERNAL_SERVER_ERROR: {
            "model": models.ErrorResponse500,
            "content": {
                "application/json": {
                    "example": {
                        "status": "error",
                        "message": return_codes.FAILED_UNINSTALLING.message,
                        "return_code": return_codes.FAILED_UNINSTALLING.code,
                        "info": "Error when uninstalling from Karp's edit mode",
                    }
                }
            },
        },
    },
)
async def uninstall_karpred(auth_data: dict = Depends(AUTH_LEXICON_WRITE)) -> JSONResponse:
    """Uninstall the lexicon from Karp's edit mode.

    ### Example

    ```bash
    curl -X DELETE '{{host}}/lexicon/karpred/uninstall/<resource_id>' -H 'Authorization: Bearer YOUR_JWT'
    ```
    """
    resource_id = auth_data["resource_id"]
    # Check if there is an active job
    job = _require_job(registry.get(resource_id).job)
    if job.status.is_running():
        raise exceptions.MinkHTTPException(
            return_code=return_codes.PROCESS_RUNNING, info="Cannot uninstall while a job is running"
        )

    try:
        job = _require_job(job)
        warnings, output = job.uninstall_karpred()
        return utils.response(
            return_code=return_codes.UNINSTALLED,
            info="Uninstalled from Karp's edit mode",
            output=output,
            warnings=warnings,
        )
    except Exception as e:
        raise exceptions.MinkHTTPException(
            return_code=return_codes.FAILED_UNINSTALLING, info=f"Error when uninstalling from Karp's edit mode: {e}"
        ) from e


@router.get(
    "/karp-pipeline/get-user-config-schema",
    operation_id="get-karp-pipeline-user-config-schema",
    tags=["Documentation"],
    response_model=karp_models.SchemaResponse,
    responses={
        status.HTTP_500_INTERNAL_SERVER_ERROR: {
            "model": models.ErrorResponse500,
            "content": {
                "application/json": {
                    "example": {
                        "status": "error",
                        "message": return_codes.FAILED_LISTING_CONTENT.message,
                        "return_code": return_codes.FAILED_LISTING_CONTENT.code,
                        "info": "BaseException",
                    }
                }
            },
        },
    },
)
async def karp_pipeline_user_config_schema(update_cache: bool = False) -> JSONResponse:
    """Get the JSON schema for Karp pipeline user configuration.

    ### Example

    ```bash
    curl -X GET '{{host}}/lexicon/karp-pipeline/get-user-config-schema'
    ```
    """
    try:
        job = KarpDefaultJob()
        schema = job.get_karp_pipeline_user_config_schema(update_cache=update_cache)
    except Exception as e:
        raise exceptions.MinkHTTPException(
            return_code=return_codes.FAILED_LISTING_CONTENT,
            info=f"Failed getting Karp pipeline user config schema: {e}",
        ) from e
    return utils.response(
        return_code=return_codes.LISTING_CONTENT, info="Returning Karp pipeline user config schema", schema=schema
    )
