import logging
import os
import uuid
import time
from typing import Optional, List
from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, UploadFile, status, Query, Request
from fastapi.responses import FileResponse, StreamingResponse, JSONResponse
from pydantic import BaseModel
from sqlalchemy import text

from open_webui.constants import ERROR_MESSAGES
from open_webui.env import SRC_LOG_LEVELS
from open_webui.internal.db import get_db
from open_webui.models.files import (
    FileForm,
    FileModel,
    FileModelResponse,
    Files,
    File as FileDB,
)
from open_webui.storage.provider import Storage
from open_webui.utils.auth import get_admin_user, get_verified_user
from open_webui.routers.retrieval import ProcessFileForm, process_file
from open_webui.routers.audio import transcribe
from ..constants import DriveConstants

log = logging.getLogger(__name__)
log.setLevel(SRC_LOG_LEVELS["MODELS"])

router = APIRouter()


# Define models
class DriveFileResponse(BaseModel):
    id: str
    name: str
    size: int
    content_type: str
    created_at: int
    updated_at: int
    folder_id: Optional[str] = None
    user_id: str
    meta: dict


class PaginationMetadata(BaseModel):
    total: int
    page: int
    page_size: int
    total_pages: int


class DriveFilesResponse(BaseModel):
    files: List[DriveFileResponse]
    pagination: PaginationMetadata


class FilenameUpdateForm(BaseModel):
    filename: str


# Helper functions
def file_to_drive_response(
    file: FileModel, folder_id: Optional[str] = None
) -> DriveFileResponse:
    """Convert a FileModel to a DriveFileResponse"""
    return DriveFileResponse(
        id=file.id,
        name=file.filename,
        size=file.meta.get("size", 0) if file.meta else 0,
        content_type=file.meta.get("content_type", "") if file.meta else "",
        created_at=file.created_at,
        updated_at=file.updated_at,
        folder_id=folder_id,
        user_id=file.user_id,
        meta=file.meta or {},
    )


############################
# Drive File Endpoints
############################


@router.get("/test", response_model=dict)
async def test_drive_api():
    """Test endpoint to check if the API is working"""
    # Add debug logging
    log.info("Test endpoint called")

    # Return a simple JSON response
    return {"status": "ok", "message": "Drive API is working"}


@router.post("/files/upload", response_model=DriveFileResponse)
async def upload_drive_file(
    request: Request,
    file: UploadFile = File(...),
    folder_id: Optional[str] = Query(None),
    user=Depends(get_verified_user),
    process: bool = Query(True),
):
    """Upload a file to the drive"""
    try:
        # Process the file upload
        filename = file.filename
        if not filename:
            return JSONResponse(
                content={"detail": "Filename is required"},
                status_code=status.HTTP_400_BAD_REQUEST,
                headers={"Content-Type": "application/json"},
            )

        # Generate a unique ID for the file
        file_id = str(uuid.uuid4())

        # Set folder_id to 'root' if it's None
        actual_folder_id = folder_id if folder_id is not None else "root"

        # Upload the file to storage
        storage_filename = f"{file_id}_{filename}"
        tags = {
            "OpenWebUI-User-Email": user.email,
            "OpenWebUI-User-Id": user.id,
            "OpenWebUI-User-Name": user.name,
            "OpenWebUI-File-Id": file_id,
            "OpenWebUI-Drive-Folder-Id": actual_folder_id,
        }

        contents, file_path = Storage.upload_file(file.file, storage_filename, tags)

        # Create file metadata
        file_meta = {
            "name": filename,
            "content_type": file.content_type,
            "size": len(contents),
            "drive_folder_id": actual_folder_id,  # Use actual_folder_id here
        }

        # Insert file record into database
        file_item = Files.insert_new_file(
            user.id,
            FileForm(
                **{
                    "id": file_id,
                    "filename": filename,
                    "path": file_path,
                    "meta": file_meta,
                }
            ),
        )

        if not file_item:
            return JSONResponse(
                content={"detail": "Failed to create file record"},
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                headers={"Content-Type": "application/json"},
            )

        # Process the file if requested (similar to files.py)
        if process:
            try:
                if file.content_type:
                    if file.content_type.startswith("audio/") or file.content_type in {
                        "video/webm"
                    }:
                        file_path = Storage.get_file(file_path)
                        result = transcribe(request, file_path)

                        process_file(
                            request,
                            ProcessFileForm(file_id=file_id, content=result.get("text", "")),
                            user=user,
                        )
                    elif file.content_type not in [
                        "image/png",
                        "image/jpeg",
                        "image/gif",
                        "video/mp4",
                        "video/ogg",
                        "video/quicktime",
                    ]:
                        process_file(request, ProcessFileForm(file_id=file_id), user=user)
                else:
                    log.info(
                        f"File type {file.content_type} is not provided, but trying to process anyway"
                    )
                    process_file(request, ProcessFileForm(file_id=file_id), user=user)

                # Get the updated file item after processing
                file_item = Files.get_file_by_id(id=file_id)
            except Exception as e:
                log.exception(e)
                log.error(f"Error processing file: {file_id}")
                # Continue with the upload even if processing fails
                # Just log the error and return the file without processing

        # Return the file information
        response_data = file_to_drive_response(
            file_item, actual_folder_id
        ).model_dump()  # Use actual_folder_id here
        return JSONResponse(
            content=response_data,
            status_code=status.HTTP_200_OK,
            headers={"Content-Type": "application/json"},
        )

    except Exception as e:
        log.exception(f"Error uploading file: {e}")
        return JSONResponse(
            content={"detail": f"Error uploading file: {str(e)}"},
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            headers={"Content-Type": "application/json"},
        )


@router.get("/files", response_model=DriveFilesResponse)
async def get_drive_files(
    folder_id: Optional[str] = Query(None),
    search_query: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(DriveConstants.DEFAULT_PAGE_SIZE, ge=DriveConstants.MIN_PAGE_SIZE, le=DriveConstants.MAX_PAGE_SIZE),
    user=Depends(get_verified_user),
):
    """Get files in a drive folder with pagination"""
    try:
        with get_db() as db:
            # Base conditions for both count and data queries
            base_conditions = """
                WHERE user_id = :user_id
                AND meta->>'drive_folder_id' IS NOT NULL
                AND (
                    (meta->>'drive_folder_id' = :folder_id)
                    OR (:folder_id IS NULL)
                )
                AND CASE
                    WHEN :search_query IS NOT NULL THEN LOWER(filename) LIKE LOWER(:search_pattern)
                    ELSE TRUE
                END
            """

            # Count total files matching the criteria
            count_query = f"SELECT COUNT(*) FROM file {base_conditions}"
            search_pattern = f"%{search_query}%" if search_query else None
            count_result = db.execute(
                text(count_query),
                {
                    "user_id": user.id,
                    "folder_id": folder_id,
                    "search_query": (
                        search_query if search_query and search_query.strip() else None
                    ),
                    "search_pattern": search_pattern,
                },
            )
            total_files = count_result.scalar()

            # Calculate pagination metadata
            total_pages = (total_files + page_size - 1) // page_size  # Ceiling division
            current_page = min(page, total_pages) if total_pages > 0 else 1
            offset = (current_page - 1) * page_size

            # Query files with pagination
            data_query = f"""
                SELECT * FROM file
                {base_conditions}
                ORDER BY updated_at DESC
                LIMIT :limit OFFSET :offset
            """

            result = db.execute(
                text(data_query),
                {
                    "user_id": user.id,
                    "folder_id": folder_id,
                    "search_query": (
                        search_query if search_query and search_query.strip() else None
                    ),
                    "search_pattern": search_pattern,
                    "limit": page_size,
                    "offset": offset,
                },
            )

            # Convert result to list of dictionaries using _mapping
            files_data = [dict(row._mapping) for row in result]

            # Convert to FileModel objects
            files = []
            for file_data in files_data:
                try:
                    # Convert meta string to dict if it's a string
                    if isinstance(file_data.get("meta"), str):
                        import json

                        file_data["meta"] = json.loads(file_data["meta"])

                    # Create FileModel
                    file_model = FileModel(
                        id=file_data["id"],
                        user_id=file_data["user_id"],
                        filename=file_data["filename"],
                        meta=file_data["meta"],
                        created_at=file_data["created_at"],
                        updated_at=file_data["updated_at"],
                        path=file_data["path"],
                        hash=file_data.get("hash"),
                        data=file_data.get("data", {}),
                        access_control=file_data.get("access_control"),
                    )
                    files.append(file_to_drive_response(file_model, folder_id))
                except Exception as file_error:
                    log.error(f"Error processing file data: {file_error}")
                    # Skip this file and continue with others
                    continue

            # Create pagination metadata
            pagination = PaginationMetadata(
                total=total_files,
                page=current_page,
                page_size=page_size,
                total_pages=total_pages,
            )

            # Return response with pagination
            response_data = DriveFilesResponse(
                files=files,
                pagination=pagination
            ).model_dump()

            return JSONResponse(
                content=response_data,
                status_code=status.HTTP_200_OK,
                headers={"Content-Type": "application/json"},
            )

    except Exception as e:
        log.exception(f"Error getting drive files: {e}")
        return JSONResponse(
            content={"detail": f"Error getting drive files: {str(e)}"},
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            headers={"Content-Type": "application/json"},
        )


@router.delete("/files/{file_id}", response_model=dict)
async def delete_drive_file(
    file_id: str,
    user=Depends(get_verified_user),
):
    """Delete a file from the drive"""
    try:
        # Get the file to verify ownership
        file = Files.get_file_by_id(file_id)
        if not file:
            return JSONResponse(
                content={"detail": "File not found"},
                status_code=status.HTTP_404_NOT_FOUND,
                headers={"Content-Type": "application/json"},
            )

        # Verify the user owns the file
        if file.user_id != user.id:
            return JSONResponse(
                content={"detail": "You don't have permission to delete this file"},
                status_code=status.HTTP_403_FORBIDDEN,
                headers={"Content-Type": "application/json"},
            )

        # Delete the file from storage
        if file.path:
            try:
                Storage.delete_file(file.path)
            except Exception as e:
                log.warning(f"Error deleting file from storage: {e}")

        # Delete the file record from the database
        success = Files.delete_file_by_id(file_id)
        if not success:
            return JSONResponse(
                content={"detail": "Failed to delete file record"},
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                headers={"Content-Type": "application/json"},
            )

        return JSONResponse(
            content={"success": True, "message": "File deleted successfully"},
            status_code=status.HTTP_200_OK,
            headers={"Content-Type": "application/json"},
        )

    except Exception as e:
        log.exception(f"Error deleting file: {e}")
        return JSONResponse(
            content={"detail": f"Error deleting file: {str(e)}"},
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            headers={"Content-Type": "application/json"},
        )


@router.post("/files/{file_id}/rename", response_model=DriveFileResponse)
async def rename_drive_file(
    file_id: str,
    form_data: FilenameUpdateForm,
    user=Depends(get_verified_user),
):
    """Rename a file in the drive"""
    try:
        # Get the file to verify ownership
        file = Files.get_file_by_id(file_id)
        if not file:
            return JSONResponse(
                content={"detail": "File not found"},
                status_code=status.HTTP_404_NOT_FOUND,
                headers={"Content-Type": "application/json"},
            )

        # Verify the user owns the file
        if file.user_id != user.id:
            return JSONResponse(
                content={"detail": "You don't have permission to rename this file"},
                status_code=status.HTTP_403_FORBIDDEN,
                headers={"Content-Type": "application/json"},
            )

        # Update the filename
        with get_db() as db:
            db_file = db.query(FileDB).filter(FileDB.id == file_id).first()
            if not db_file:
                return JSONResponse(
                    content={"detail": "File not found in database"},
                    status_code=status.HTTP_404_NOT_FOUND,
                    headers={"Content-Type": "application/json"},
                )

            # Update the filename
            setattr(db_file, "filename", form_data.filename)
            setattr(db_file, "updated_at", int(time.time()))

            # Also update the name in meta
            if hasattr(db_file, "meta") and db_file.meta is not None:
                meta_dict = (
                    db_file.meta.copy() if isinstance(db_file.meta, dict) else {}
                )
                meta_dict["name"] = form_data.filename
                setattr(db_file, "meta", meta_dict)

            db.commit()
            db.refresh(db_file)

            # Convert to FileModel
            updated_file = FileModel.model_validate(db_file)

            # Get folder_id from meta
            folder_id = None
            if updated_file.meta and "drive_folder_id" in updated_file.meta:
                folder_id = updated_file.meta["drive_folder_id"]

            response_data = file_to_drive_response(updated_file, folder_id).model_dump()
            return JSONResponse(
                content=response_data,
                status_code=status.HTTP_200_OK,
                headers={"Content-Type": "application/json"},
            )

    except Exception as e:
        log.exception(f"Error renaming file: {e}")
        return JSONResponse(
            content={"detail": f"Error renaming file: {str(e)}"},
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            headers={"Content-Type": "application/json"},
        )


@router.get("/files/{file_id}/content", response_class=StreamingResponse)
async def get_drive_file_content(
    file_id: str,
    user=Depends(get_verified_user),
):
    """Download a file from the drive"""
    try:
        # Get the file to verify ownership
        file = Files.get_file_by_id(file_id)
        if not file:
            return JSONResponse(
                content={"detail": "File not found"},
                status_code=status.HTTP_404_NOT_FOUND,
                headers={"Content-Type": "application/json"},
            )

        # Verify the user owns the file
        if file.user_id != user.id:
            return JSONResponse(
                content={"detail": "You don't have permission to access this file"},
                status_code=status.HTTP_403_FORBIDDEN,
                headers={"Content-Type": "application/json"},
            )

        # Get file from storage
        if not file.path:
            return JSONResponse(
                content={"detail": "File path not found"},
                status_code=status.HTTP_404_NOT_FOUND,
                headers={"Content-Type": "application/json"},
            )

        local_file_path = Storage.get_file(file.path)

        # Set content disposition header for download
        filename = quote(file.filename)  # URL encode the filename
        headers = {"Content-Disposition": f'attachment; filename="{filename}"'}

        # Get content type from meta or default to application/octet-stream
        content_type = (
            file.meta.get("content_type", "application/octet-stream")
            if file.meta
            else "application/octet-stream"
        )

        # Open file and return as streaming response
        file_stream = open(local_file_path, "rb")
        return StreamingResponse(file_stream, media_type=content_type, headers=headers)

    except Exception as e:
        log.exception(f"Error downloading file: {e}")
        return JSONResponse(
            content={"detail": f"Error downloading file: {str(e)}"},
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            headers={"Content-Type": "application/json"},
        )
