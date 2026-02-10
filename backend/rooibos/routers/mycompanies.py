from fastapi import APIRouter, Request, HTTPException, Depends, status, File, UploadFile, Form
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel
from typing import Optional, List, Dict, Any

from open_webui.internal.db import get_db
from sqlalchemy import text
from open_webui.env import SRC_LOG_LEVELS
from open_webui.models.users import UserModel, Users
from open_webui.utils.access_control import has_access
from open_webui.models.groups import Groups
from open_webui.models.files import Files
from open_webui.routers.retrieval import ProcessFileForm, process_file
from open_webui.models.knowledge import Knowledges
from open_webui.utils.auth import get_verified_user
from open_webui.storage.provider import Storage

import json
import logging
import uuid
import os
import io
import pandas as pd
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from pathlib import Path
from urllib.parse import quote
from tempfile import NamedTemporaryFile

log = logging.getLogger(__name__)
log.setLevel(SRC_LOG_LEVELS["COMFYUI"])

router = APIRouter()

def format_parameter(param):
    if param is None:
        return "NULL"
    if isinstance(param, str):
        param = param.replace("'", "''")
        return f"'{param}'"
    return str(param)

def get_executable_query(sql_query: str, params: list) -> str:
    executable_query = sql_query

    sorted_params = sorted(
        [(param, index + 1) for index, param in enumerate(params)],
        key=lambda x: -x[1]
    )
    for param, index in sorted_params:
        placeholder = f"${index}"
        formatted_param = format_parameter(param)
        executable_query = executable_query.replace(placeholder, formatted_param)
    return executable_query

@router.get("/user/{user_id}")
async def get_mycompanies(user_id: str):
    try:
        params = [user_id]
        sql_query = """
            SELECT DISTINCT
                f.id,
                f.created_at,
                f.updated_at,
                f.company_id,
                rmc.master_id,
                rmc.company_name,
                rmc.address
            FROM corp_bookmark f
            INNER JOIN rb_master_company rmc
                ON f.company_id::text = rmc.master_id::text
            WHERE f.user_id = $1
            AND (f.is_deleted IS NULL OR f.is_deleted = FALSE)
            ORDER BY f.updated_at DESC
        """
        favorites = get_executable_query(sql_query, params)
        log.info(f"Executing query: {favorites}")

        with get_db() as db:
            result = db.execute(text(favorites))
            bookmarks = [row._mapping for row in result.fetchall()]

        return {
            "success": True,
            "data": bookmarks,
            "total": len(bookmarks),
        }
    except Exception as e:
        log.error("Search API error: " + str(e))
        return {
            "success": False,
            "error": "Search failed",
            "message": str(e)
        }


@router.get("/{id}")
async def get_mycompany_by_id(id: str, request: Request):
    search_params = request.query_params
    user_id = search_params.get("user_id")

    try:
        # 캐싱 키 생성
        cache_key = f"bookmark_{id}_{user_id}"
        cached_data = cached_query_results(cache_key) if 'cached_query_results' in globals() else None
        if cached_data and cached_data.get(cache_key):
            return cached_data.get(cache_key)

        # 1. 최적화된 쿼리: 북마크 정보 존재 여부 체크
        bookmark_check_query = """
        SELECT id, user_id, company_id, business_registration_number, access_control
        FROM corp_bookmark /*+ INDEX(corp_bookmark idx_corp_bookmark_id) */
        WHERE id = :id AND (is_deleted IS NULL OR is_deleted = FALSE)
        """

        with get_db() as db:
            # 먼저 북마크가 존재하는지 빠르게 확인
            check_result = db.execute(text(bookmark_check_query), {"id": id})
            bookmark_check = check_result.fetchone()

            if not bookmark_check:
                return {
                    "success": False,
                    "error": "북마크를 찾을 수 없음",
                    "message": f"Bookmark with id '{id}' 를 찾을 수 없습니다."
                }

            bookmark_user_id = bookmark_check.user_id
            company_id = bookmark_check.company_id
            business_registration_number = bookmark_check.business_registration_number
            access_control = bookmark_check.access_control

            # 권한 체크
            if user_id and user_id != bookmark_user_id:
                if access_control is None:
                    return {
                        "success": False,
                        "error": "권한 없음",
                        "message": f"Bookmark with id '{id}' 에 대한 접근 권한이 없습니다."
                    }

                user_groups = Groups.get_groups_by_member_id(user_id)
                user_group_ids = [group.id for group in user_groups]

                write_permission = access_control.get("write", {})
                permitted_group_ids = write_permission.get("group_ids", [])
                permitted_user_ids = write_permission.get("user_ids", [])

                if not (user_id in permitted_user_ids or any(
                    group_id in permitted_group_ids for group_id in user_group_ids
                )):
                    return {
                        "success": False,
                        "error": "권한 없음",
                        "message": f"Bookmark with id '{id}' 에 대한 접근 권한이 없습니다."
                    }

            # 회사 유형 판별: PRIVATE-로 시작하는 사업자등록번호는 사설 회사로 간주
            is_private_company = business_registration_number and business_registration_number.startswith('PRIVATE-')

            # 파일 정보 서브쿼리는 동일하게 사용
            file_subquery = """
            file_data AS (
                -- 파일 정보 미리 필터링 (bookmark_data에 파일 정보가 있는 경우만)
                SELECT
                    fi.id,
                    fi.user_id,
                    fi.filename,
                    fi.meta,
                    fi.created_at,
                    fi.hash,
                    fi.data,
                    fi.updated_at,
                    fi.path,
                    fi.access_control
                FROM bookmark_data bd
                JOIN LATERAL (
                    SELECT jsonb_array_elements_text(bd.data::jsonb->'file_ids') AS file_id
                    WHERE bd.data IS NOT NULL
                ) AS file_ids ON true
                JOIN file fi ON fi.id::text = file_ids.file_id
            )
            """

            # 북마크 데이터 서브쿼리
            bookmark_subquery = """
            bookmark_data AS (
                -- 북마크 기본 정보 조회
                SELECT
                    f.id, f.created_at, f.updated_at, f.company_id, f.user_id,
                    f.folder_id, f.data, f.access_control, f.business_registration_number
                FROM corp_bookmark f
                WHERE f.id = :id AND (f.is_deleted IS NULL OR f.is_deleted = FALSE)
            )
            """

            # 파일 정보 조회 부분 (공통)
            file_selection = """
            -- 파일 정보 JSON 변환 (NULL 처리 최적화)
            CASE WHEN EXISTS (SELECT 1 FROM file_data) THEN
                (SELECT jsonb_agg(
                    jsonb_build_object(
                        'id', fd.id,
                        'user_id', fd.user_id,
                        'filename', fd.filename,
                        'meta', fd.meta,
                        'created_at', fd.created_at,
                        'hash', fd.hash,
                        'data', fd.data,
                        'updated_at', fd.updated_at,
                        'path', fd.path,
                        'access_control', fd.access_control
                    )
                ) FROM file_data fd)
            ELSE NULL END AS files
            """

            # 회사 타입에 따라 다른 메인 쿼리 사용
            if is_private_company:
                # 사설 회사 정보 조회
                main_query = f"""
                WITH {bookmark_subquery},
                {file_subquery}
                SELECT
                    -- 북마크 정보
                    bd.id as bookmark_id,
                    bd.created_at,
                    bd.updated_at,
                    bd.company_id,
                    bd.user_id as bookmark_user_id,
                    bd.folder_id,
                    bd.data::jsonb as data_files,
                    bd.access_control::jsonb,

                    {file_selection},

                    -- 사설 기업 정보
                    pci.smtp_id as master_id,
                    pci.company_name,
                    pci.representative,
                    pci.postal_code,
                    pci.address,
                    pci.phone_number,
                    pci.fax_number,
                    pci.website,
                    pci.email,
                    pci.company_type,
                    pci.entity_type,
                    pci.establishment_date,
                    pci.founding_date,
                    pci.employee_count,
                    pci.industry_code1,
                    pci.industry_code2,
                    pci.industry,
                    pci.main_product,
                    pci.main_bank,
                    pci.main_branch,
                    pci.group_name,
                    pci.stock_code,
                    pci.business_registration_number,
                    pci.corporate_number,
                    pci.english_name,
                    pci.trade_name,
                    pci.fiscal_month,
                    pci.region1,
                    pci.region2,
                    pci.industry_major,
                    pci.industry_middle,
                    pci.industry_small,
                    pci.latitude,
                    pci.longitude,
                    pci.family_info,
                    pci.collection,
                    'private' as company_type
                FROM bookmark_data bd
                -- 사설 기업 정보 JOIN - 사업자등록번호 기준 (인덱스 사용 유도)
                JOIN private_entity_info pci /*+ INDEX(pci idx_private_entity_info_brn) */
                    ON bd.business_registration_number::text = pci.business_registration_number::text
                """
                error_message = f"Private company info for bookmark '{id}' 를 찾을 수 없습니다."
            else:
                # 일반 회사 정보 조회
                main_query = f"""
                WITH {bookmark_subquery},
                {file_subquery}
                SELECT
                    -- 북마크 정보
                    bd.id as bookmark_id,
                    bd.created_at,
                    bd.updated_at,
                    bd.company_id,
                    bd.user_id as bookmark_user_id,
                    bd.folder_id,
                    bd.data::jsonb as data_files,
                    bd.access_control::jsonb,

                    {file_selection},

                    -- 회사 정보 (필요한 필드만 명시적으로 선택)
                    rmc.master_id,
                    rmc.company_name,
                    rmc.representative,
                    rmc.postal_code,
                    rmc.address,
                    rmc.phone_number,
                    rmc.fax_number,
                    rmc.website,
                    rmc.email,
                    rmc.business_registration_number,
                    rmc.company_type,
                    rmc.establishment_date,
                    rmc.founding_date,
                    rmc.employee_count,
                    rmc.industry_code1,
                    rmc.industry_code2,
                    rmc.industry,
                    rmc.main_product,
                    rmc.main_bank,
                    rmc.main_branch,
                    rmc.group_name,
                    rmc.stock_code,
                    rmc.corporate_number,
                    rmc.english_name,
                    rmc.trade_name,
                    rmc.fiscal_month,
                    rmc.sales_year,
                    rmc.recent_sales,
                    rmc.profit_year,
                    rmc.recent_profit,
                    rmc.operating_profit_year,
                    rmc.recent_operating_profit,
                    rmc.asset_year,
                    rmc.recent_total_assets,
                    rmc.debt_year,
                    rmc.recent_total_debt,
                    rmc.equity_year,
                    rmc.recent_total_equity,
                    rmc.capital_year,
                    rmc.recent_capital,
                    rmc.region1,
                    rmc.region2,
                    rmc.industry_major,
                    rmc.industry_middle,
                    rmc.industry_small,
                    rmc.latitude,
                    rmc.longitude,
                    rmc.sme_type,
                    rmc.research_info,
                    rmc.representative_birth,
                    rmc.is_family_shareholder,
                    rmc.is_non_family_shareholder,
                    rmc.financial_statement_year,
                    rmc.total_assets,
                    rmc.total_equity,
                    rmc.net_income,
                    rmc.venture_confirmation_type,
                    rmc.venture_valid_from,
                    rmc.venture_valid_until,
                    rmc.confirming_authority,
                    rmc.new_reconfirmation_code,
                    'public' as company_type
                FROM bookmark_data bd
                -- 회사 정보 조인 (master_id 필드에 인덱스 사용)
                JOIN rb_master_company rmc /*+ INDEX(rmc idx_rb_master_company_id) */
                    ON bd.company_id::text = rmc.master_id::text
                """
                error_message = f"Company info for bookmark '{id}' 를 찾을 수 없습니다."

            log.info(f"Executing query for {'private' if is_private_company else 'public'} company")
            bookmark_result = db.execute(text(main_query), {"id": id})
            bookmark_data = [dict(row._mapping) for row in bookmark_result.fetchall()]

            if not bookmark_data:
                # 회사 정보가 없는 경우
                return {
                    "success": False,
                    "error": "회사 정보를 찾을 수 없음",
                    "message": error_message
                }

            # Chat List 조회 - 최적화: 필요한 컬럼만 선택하고 인덱스 사용 유도
            chat_query = """
            SELECT c.*
            FROM chat c /*+ INDEX(c idx_chat_user_id_brn) */
            WHERE c.user_id = :user_id
            AND c.business_registration_number = :brn
            AND c.archived != TRUE
            """

            chat_params = {
                "user_id": bookmark_user_id,
                "brn": business_registration_number
            }

            chat_result = db.execute(text(chat_query), chat_params)
            chat_list = [dict(row._mapping) for row in chat_result.fetchall()]

            response = {
                "success": True,
                "bookmark": bookmark_data,
                "bookmark_total": len(bookmark_data),
                "chatList": chat_list,
                "chat_total": len(chat_list)
            }

            # 캐싱 적용 (함수가 존재하는 경우)
            if 'cache_result' in globals():
                cache_result(cache_key, {cache_key: response})

            return response

    except Exception as e:
        log.error(f"Get mycompany by ID error: {str(e)}")
        return {
            "success": False,
            "error": "Fetch failed",
            "message": str(e)
        }



@router.delete("/{id}/delete")
async def delete_mycompany(id: str):
    try:
        # 먼저 corp_bookmark 테이블에서 삭제할 항목의 정보를 가져옵니다
        get_info_query = """
        SELECT business_registration_number, user_id
        FROM corp_bookmark
        WHERE id = :id
        """

        delete_bookmark_query = """
        DELETE FROM corp_bookmark
        WHERE id = :id
        """

        with get_db() as db:
            # 먼저 정보 가져오기
            log.info(f"Executing query: {get_info_query} with parameter id={id}")
            result = db.execute(text(get_info_query), {"id": id})
            bookmark_info = result.fetchone()

            if not bookmark_info:
                return {
                    "success": False,
                    "error": "Bookmark not found",
                    "message": f"Bookmark with id {id} not found."
                }

            business_registration_number = bookmark_info[0]
            user_id = bookmark_info[1]

            # 해당 사업자등록번호와 사용자 ID로 private_entity_info 테이블에서 데이터 삭제
            if business_registration_number and business_registration_number.startswith("PRIVATE-"):
                delete_private_entity_query = """
                DELETE FROM private_entity_info
                WHERE business_registration_number = :business_registration_number
                AND user_id = :user_id
                """
                log.info(f"Executing query: {delete_private_entity_query} with parameters business_registration_number={business_registration_number}, user_id={user_id}")
                db.execute(
                    text(delete_private_entity_query),
                    {
                        "business_registration_number": business_registration_number,
                        "user_id": user_id
                    }
                )

            # corp_bookmark 테이블에서 데이터 삭제
            log.info(f"Executing query: {delete_bookmark_query} with parameter id={id}")
            db.execute(text(delete_bookmark_query), {"id": id})

            db.commit()

        return {
            "success": True,
            "message": f"Bookmark with id {id} has been successfully deleted from all tables."
        }
    except Exception as e:
        log.error("Delete API error: " + str(e))
        return {
            "success": False,
            "error": "Delete failed",
            "message": str(e)
        }

@router.put("/{id}/softdelete")
async def soft_delete_mycompany(id: str):
    try:
        sql_query = """
        UPDATE corp_bookmark
        SET is_deleted = TRUE, updated_at = now()
        WHERE id = :id
        RETURNING id
        """

        with get_db() as db:
            log.info(f"Executing query: {sql_query} with parameter id={id}")
            result = db.execute(text(sql_query), {"id": id})
            deleted_id = result.fetchone()

            if not deleted_id:
                return {
                    "success": False,
                    "error": "Bookmark not found",
                    "message": f"Bookmark with id {id} not found."
                }

            db.commit()

        return {
            "success": True,
            "message": f"Bookmark with id {id} has been successfully soft-deleted."
        }
    except Exception as e:
        log.error("Soft Delete API error: " + str(e))
        return {
            "success": False,
            "error": "Soft delete failed",
            "message": str(e)
        }

@router.put("/{id}/restore")
async def restore_mycompany(id: str):
    try:
        sql_query = """
        UPDATE corp_bookmark
        SET is_deleted = FALSE, updated_at = now()
        WHERE id = :id
        RETURNING id
        """

        with get_db() as db:
            log.info(f"Executing query: {sql_query} with parameter id={id}")
            result = db.execute(text(sql_query), {"id": id})
            restored_id = result.fetchone()

            if not restored_id:
                return {
                    "success": False,
                    "error": "Bookmark not found",
                    "message": f"Bookmark with id {id} not found."
                }

            db.commit()

        return {
            "success": True,
            "message": f"Bookmark with id {id} has been successfully restored."
        }
    except Exception as e:
        log.error("Restore API error: " + str(e))
        return {
            "success": False,
            "error": "Restore failed",
            "message": str(e)
        }

@router.post("/add")
async def add_mycompany(request: Request):
    try:
        body = await request.json()
        user_id = body.get("userId")
        company_id = body.get("companyId")
        business_registration_number = body.get("business_registration_number")
        folder_id = body.get("folderId")

        if not user_id or not company_id:
            raise HTTPException(status_code=400, detail="Invalid input. 'userId' and 'companyId' are required.")

        with get_db() as db:
            # 중복 체크 - 이미 저장된 항목이 있는지 확인 (삭제 여부 상관없이, 같은 폴더에만 중복 방지)
            check_query = """
            SELECT id, is_deleted FROM corp_bookmark
            WHERE user_id = :user_id AND company_id = :company_id AND folder_id = :folder_id
            """
            log.info(f"Checking duplicate bookmark: {check_query} with parameters: user_id={user_id}, company_id={company_id}, folder_id={folder_id}")
            result = db.execute(
                text(check_query),
                {
                    "user_id": user_id,
                    "company_id": company_id,
                    "folder_id": folder_id
                }
            )
            existing_bookmark = result.fetchone()

            if existing_bookmark:
                bookmark_id = existing_bookmark[0]
                is_deleted = existing_bookmark[1]

                # 삭제된 북마크가 있다면 is_deleted를 NULL로 업데이트
                if is_deleted:
                    update_query = """
                    UPDATE corp_bookmark
                    SET is_deleted = FALSE, updated_at = now(), folder_id = :folder_id
                    WHERE id = :id
                    """
                    log.info(f"Restoring deleted bookmark: {update_query} with parameters: id={bookmark_id}")
                    db.execute(
                        text(update_query),
                        {"id": bookmark_id}
                    )
                    db.commit()

                    return {
                        "success": True,
                        "message": "Deleted bookmark has been restored.",
                        "id": bookmark_id
                    }

                # 삭제되지 않은 북마크가 있다면 그대로 반환
                log.info(f"Bookmark already exists with id: {bookmark_id}")
                return {
                    "success": True,
                    "message": "Bookmark already exists.",
                    "id": bookmark_id
                }

            # 새 북마크 추가
            insert_query = """
            INSERT INTO corp_bookmark (user_id, company_id, business_registration_number, folder_id, created_at, updated_at)
            VALUES (:user_id, :company_id, :business_registration_number, :folder_id, now(), now())
            RETURNING id
            """
            log.info(
                f"Executing query: {insert_query} with parameters: user_id={user_id}, company_id={company_id}, business_registration_number={business_registration_number}, folder_id={folder_id}"
            )

            result = db.execute(
                text(insert_query),
                {
                    "user_id": user_id,
                    "company_id": company_id,
                    "business_registration_number": business_registration_number,
                    "folder_id": folder_id,
                }
            )
            row = result.fetchone()
            if row is None:
                raise HTTPException(status_code=500, detail="Insertion failed, no ID returned.")
            bookmark_id = row[0]
            db.commit()

        return {
            "success": True,
            "message": "Bookmark successfully added.",
            "id": bookmark_id
        }
    except Exception as e:
        log.error("Add Bookmark API error: " + str(e))
        return {
            "success": False,
            "error": "Add failed",
            "message": str(e)
        }


@router.post("/{id}/file/add")
async def add_file_to_bookmark_by_id(request: Request, id: str):
    try:
        body = await request.json()
        file_id = body.get("file_id")

        if not file_id:
            raise HTTPException(status_code=400, detail="Invalid input. 'file_id' is required.")

        check_query = """
        SELECT data FROM corp_bookmark WHERE id = :id
        """
        update_query = """
        UPDATE corp_bookmark
        SET
            data = :new_data,
            updated_at = now()
        WHERE id = :id
        RETURNING data
        """
        log.info(f"Executing query: {check_query} with parameter id={id}")
        with get_db() as db:
            result = db.execute(text(check_query), {"id": id})
            current_row = result.fetchone()

            if current_row and current_row[0]:
                current_data = current_row[0]
                file_ids = current_data.get("file_ids", [])
                if file_id not in file_ids:
                    file_ids.append(file_id)
                new_data = {"file_ids": file_ids}
            else:
                new_data = {"file_ids": [file_id]}

            log.info(f"Executing query: {update_query} with parameters: id={id}, new_data={json.dumps(new_data)}")
            result = db.execute(
                text(update_query),
                {"id": id, "new_data": json.dumps(new_data)}
            )
            db.commit()

        return {
            "success": True,
            # "data": corp_bookmark_data["data"],
            "message": "File successfully added to bookmark."
        }
    except Exception as e:
        log.error("Add File to Bookmark API error: " + str(e))
        return {
            "success": False,
            "error": "Add failed",
            "message": str(e)
        }

@router.post("/{id}/file/remove")
async def remove_file_from_bookmark_by_id(request: Request, id: str):
    try:
        body = await request.json()
        file_id = body.get("file_id")

        if not file_id:
            raise HTTPException(status_code=400, detail="Invalid input. 'file_id' is required.")

        check_query = """
        SELECT data FROM corp_bookmark WHERE id = :id
        """
        update_query = """
        UPDATE corp_bookmark
        SET
            data = :new_data,
            updated_at = now()
        WHERE id = :id
        RETURNING data
        """
        delete_file_query = """
        DELETE FROM file WHERE id = :file_id
        """
        log.info(f"Executing query: {check_query} with parameter id={id}")
        with get_db() as db:
            result = db.execute(text(check_query), {"id": id})
            current_row = result.fetchone()

            if current_row and current_row[0]:
                current_data = current_row[0]
                file_ids = current_data.get("file_ids", [])

                if file_id in file_ids:
                    file_ids.remove(file_id)
                else:
                    raise HTTPException(status_code=404, detail="File ID not found in bookmark.")

                new_data = {"file_ids": file_ids} if file_ids else None
            else:
                raise HTTPException(status_code=404, detail="Bookmark not found.")

            log.info(f"Executing query: {update_query} with parameters: id={id}, new_data={json.dumps(new_data) if new_data else None}")
            result = db.execute(
                text(update_query),
                {"id": id, "new_data": json.dumps(new_data) if new_data else None}
            )
            updated_data = result.fetchone()[0]

            log.info(f"Executing query: {delete_file_query} with parameter file_id={file_id}")
            db.execute(
                text(delete_file_query),
                {"file_id": file_id}
            )

            db.commit()

        return {
            "success": True,
            "data": updated_data,
            "message": "File successfully removed from bookmark and deleted."
        }
    except Exception as e:
        log.error("Remove File from Bookmark API error: " + str(e))
        return {
            "success": False,
            "error": "Remove failed",
            "message": str(e)
        }

@router.post("/{id}/file/reset")
async def file_reset_mycompany_by_id(id: str):
    try:
        # corp_bookmark의 data 컬럼 초기화
        check_query = """
        SELECT data FROM corp_bookmark WHERE id = :id
        """
        update_query = """
        UPDATE corp_bookmark
        SET
            data = NULL,
            updated_at = now()
        WHERE id = :id
        RETURNING data
        """
        delete_file_query = """
        DELETE FROM file WHERE id = :file_id
        """
        log.info(f"Executing query: {check_query} with parameter id={id}")
        with get_db() as db:
            result = db.execute(text(check_query), {"id": id})
            current_row = result.fetchone()
            db.commit()

            if current_row and current_row[0]:
                current_data = current_row[0]
                file_ids = current_data.get("file_ids", [])

                for file_id in file_ids:
                    log.info(f"Executing query: {delete_file_query} with parameter file_id={file_id}")
                    db.execute(text(delete_file_query), {"file_id": file_id})

                log.info(f"Executing query: {update_query} with parameter id={id}")
                db.execute(text(update_query), {"id": id})
                db.commit()
            else:
                raise HTTPException(status_code=404, detail="Bookmark not found.")

        return {
            "success": True,
            "message": f"All files reset and removed for bookmark {id}."
        }
    except Exception as e:
        log.error("File Reset API error: " + str(e))
        return {
            "success": False,
            "error": "Reset failed",
            "message": str(e)
        }

@router.get("/{id}/accessControl/users")
async def get_access_control_users(id: str, request: Request):
    try:
        with get_db() as db:
            # bookmark의 access_control 필드를 조회
            sql_select = "SELECT access_control FROM corp_bookmark WHERE id = :id"
            result = db.execute(text(sql_select), {"id": id})
            row = result.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Bookmark not found")
            current_access = row[0] or {}
            user_ids = current_access.get("user_ids", [])
            if not user_ids:
                return {"success": True, "data": []}

            user_list = []
            for user_id in user_ids:
                user_list.append(Users.get_user_by_id(user_id))

        return {"success": True, "data": user_list}

    except Exception as e:
        log.error("Get access control users error: " + str(e))
        return {"success": False, "error": "Get users failed", "message": str(e)}

@router.post("/{id}/accessControl/addUser")
async def add_user_access_control(id: str, request: Request):
    try:
        search_params = request.query_params
        user_id = search_params.get("user_id")
        if not user_id:
            raise HTTPException(status_code=400, detail="user_id is required")

        with get_db() as db:
            sql_select = "SELECT access_control FROM corp_bookmark WHERE id = :id"
            result = db.execute(text(sql_select), {"id": id})
            row = result.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Bookmark not found")

            current_access = row[0] or {}

            if "user_ids" not in current_access or not isinstance(current_access["user_ids"], list):
                current_access["user_ids"] = []

            if user_id not in current_access["user_ids"]:
                current_access["user_ids"].append(user_id)

            sql_update = """
                UPDATE corp_bookmark
                SET access_control = :access_control, updated_at = now()
                WHERE id = :id
                RETURNING access_control
            """
            result_update = db.execute(
                text(sql_update),
                {"access_control": json.dumps(current_access), "id": id}
            )
            updated_access = result_update.fetchone()[0]
            db.commit();

        return {
            "success": True,
            "data": updated_access
        }

    except Exception as e:
        log.error("File Reset API error: " + str(e))
        return {
            "success": False,
            "error": "Reset failed",
            "message": str(e)
        }


@router.post("/{id}/accessControl/removeUser")
async def remove_user_access_control(id: str, request: Request):
    try:
        search_params = request.query_params
        user_id = search_params.get("user_id")

        if not user_id:
            raise HTTPException(status_code=400, detail="user_id is required")

        with get_db() as db:
            sql_select = "SELECT access_control FROM corp_bookmark WHERE id = :id"
            result = db.execute(text(sql_select), {"id": id})
            row = result.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Bookmark not found")

            current_access = row[0] or {}
            if "user_ids" not in current_access or not isinstance(current_access["user_ids"], list):
                current_access["user_ids"] = []

            current_access["user_ids"] = [uid for uid in current_access["user_ids"] if uid != user_id]

            sql_update = """
                UPDATE corp_bookmark
                SET access_control = :access_control, updated_at = now()
                WHERE id = :id
                RETURNING access_control
            """
            result_update = db.execute(
                text(sql_update),
                {"access_control": json.dumps(current_access), "id": id}
            )
            updated_access = result_update.fetchone()[0]
            db.commit();

        return {
            "success": True,
            "status_code":200,
            "data": updated_access
        }

    except Exception as e:
        log.error("Remove user access error: " + str(e))
        return {
            "status_code":500,
            "content":{
                "success": False,
                "error": "Remove user failed",
                "message": str(e)
            }
        }

@router.post("/{id}/accessControl")
async def update_access_control(id: str, request: Request):
    """
    북마크의 액세스 컨트롤 설정을 업데이트합니다.

    요청 본문 예시:
    {
        "access_control": {
            "read": {
                "group_ids": ["group1", "group2"],
                "user_ids": ["user1", "user2"]
            },
            "write": {
                "group_ids": ["group1"],
                "user_ids": ["user1"]
            }
        }
    }

    또는 액세스 컨트롤을 제거하려면:
    {
        "access_control": null
    }
    """
    try:
        body = await request.json()
        access_control = body.get("access_control")

        log.info(f"Updating access control for bookmark {id}: {access_control}")

        with get_db() as db:
            # 북마크가 존재하는지 확인
            check_query = "SELECT id, access_control FROM corp_bookmark WHERE id = :id"
            result = db.execute(text(check_query), {"id": id})
            bookmark = result.fetchone()
            if not bookmark:
                log.error(f"Bookmark with id '{id}' not found")
                return {
                    "success": False,
                    "error": "Bookmark not found",
                    "message": f"Bookmark with id '{id}' does not exist."
                }

            log.info(f"Current access control for bookmark {id}: {bookmark[1]}")

            # 액세스 컨트롤 업데이트
            update_query = """
                UPDATE corp_bookmark
                SET access_control = :access_control,
                    updated_at = now()
                WHERE id = :id
                RETURNING id, access_control
            """

            # access_control이 None이면 NULL로 설정, 그렇지 않으면 JSON으로 변환
            access_control_param = json.dumps(access_control) if access_control is not None else None

            log.info(f"Setting access_control to: {access_control_param}")

            result = db.execute(
                text(update_query),
                {"id": id, "access_control": access_control_param}
            )
            updated = result.fetchone()
            db.commit()

            log.info(f"Updated access control for bookmark {id}: {updated[1]}")

            return {
                "success": True,
                "message": "Access control updated successfully",
                "data": {
                    "id": updated[0],
                    "access_control": updated[1]
                }
            }

    except Exception as e:
        log.error("Update access control error: " + str(e))
        return {
            "success": False,
            "error": "Update failed",
            "message": str(e)
        }

@router.post("/move")
async def moveBookmark(request: Request):
    data = await request.json()
    userId = request.query_params.get("userId")
    bookmarkId = data.get("bookmarkId")
    targetFolderId = data.get("targetFolderId")

    if not (userId and bookmarkId and targetFolderId):
        raise HTTPException(
            status_code=400,
            detail={
                "success": False,
                "error": "Missing required parameters",
                "message": "userId, bookmarkId, 그리고 targetFolderId 값이 필요합니다."
            }
        )

    try:
        with get_db() as db:
            query = """
                UPDATE corp_bookmark
                SET folder_id = :targetFolderId, updated_at = now()
                WHERE id = :bookmarkId AND user_id = :userId
                RETURNING *
            """
            params = {
                "targetFolderId": targetFolderId,
                "bookmarkId": bookmarkId,
                "userId": userId
            }
            result = db.execute(text(query), params)
            updated = result.fetchone()
            if updated is None:
                raise Exception("해당 북마크가 존재하지 않거나 사용자 정보가 일치하지 않습니다.")
            updated_bookmark = dict(updated._mapping)
            db.commit()

        return {
            "success": True,
            "bookmark": updated_bookmark
        }
    except Exception as e:
        log.error("나의 고객 이동 실패: %s", e)
        raise HTTPException(
            status_code=500,
            detail={
                "success": False,
                "error": "나의 고객 이동 실패",
                "message": str(e)
            }
        )

@router.get("/user/find-by-email/{email}")
async def find_user_by_email(email: str, request: Request):
    try:
        # Users 모델을 사용하여 이메일로 사용자 조회
        user = Users.get_user_by_email(email.lower())

        if user:
            return {
                "success": True,
                "data": {
                    "id": user.id,
                    "email": user.email,
                    "name": user.name
                }
            }
        else:
            return {
                "success": False,
                "error": "User not found",
                "message": f"이메일 '{email}'에 해당하는 사용자를 찾을 수 없습니다."
            }
    except Exception as e:
        log.error("Find user by email error: " + str(e))
        return {
            "success": False,
            "error": "Find user failed",
            "message": str(e)
        }

@router.get("/user/find-by-id/{user_id}")
async def find_user_by_id(user_id: str, request: Request):
    try:
        # Users 모델을 사용하여 ID로 사용자 조회
        user = Users.get_user_by_id(user_id)

        if user:
            return {
                "success": True,
                "data": {
                    "id": user.id,
                    "email": user.email,
                    "name": user.name
                }
            }
        else:
            return {
                "success": False,
                "error": "User not found",
                "message": f"ID '{user_id}'에 해당하는 사용자를 찾을 수 없습니다."
            }
    except Exception as e:
        log.error("Find user by ID error: " + str(e))
        return {
            "success": False,
            "error": "Find user failed",
            "message": str(e)
        }

@router.post("/{chat_id}/share")
async def update_share_id_for_chat(chat_id: str, request: Request):
    """
    채팅 공유 ID를 생성하거나 기존 공유 ID를 반환합니다.
    """
    try:
        log.info(f"Creating or retrieving share ID for chat: {chat_id}")

        # 3. 공유 ID 생성
        update_share_query = """
        UPDATE chat
        SET share_id = :share_id
        WHERE id = :chat_id
        RETURNING share_id
        """

        with get_db() as db:

            # 새 공유 ID 생성
            share_id = str(uuid.uuid4())
            result = db.execute(
                text(update_share_query),
                {"share_id": share_id, "chat_id": chat_id}
            )
            created_share_id = result.fetchone()[0]
            db.commit()

            log.info(f"Created new share ID for chat {chat_id}: {created_share_id}")

            return {
                "success": True,
                "share_id": created_share_id
            }

    except Exception as e:
        log.error(f"Error creating share ID: {str(e)}")
        return {
            "success": False,
            "error": "Share ID creation failed",
            "message": str(e)
        }

@router.get("/s/{share_id}")
async def get_chat_by_share_id(share_id: str, request: Request):
    """
    공유 ID를 사용하여 채팅을 조회합니다.
    """
    try:
        sql_query = """
        SELECT * FROM chat
        WHERE share_id = :share_id
        """

        with get_db() as db:
            log.info(f"Executing query: {sql_query} with parameter share_id={share_id}")
            result = db.execute(text(sql_query), {"share_id": share_id})
            chat_data = result.fetchone()

            if not chat_data:
                return {
                    "success": False,
                    "error": "채팅을 찾을 수 없음",
                    "message": f"Share ID '{share_id}'에 해당하는 채팅을 찾을 수 없습니다."
                }

            chat = dict(chat_data._mapping)

        return {
            "success": True,
            "data": chat
        }
    except Exception as e:
        log.error("Get chat by share ID error: " + str(e))
        return {
            "success": False,
            "error": "조회 실패",
            "message": str(e)
        }

@router.post("/company/add")
async def add_private_entity_info(request: Request):
    """
    기업 정보를 private_entity_info 테이블에 저장합니다.
    """
    try:
        data = await request.json()
        company_data = data.get("company_data", {})
        customer_data = data.get("customer_data", {})
        folder_id = data.get("folder_id")
        user_id = data.get("userId")
        entity_type = data.get("entity_type", "COMPANY")  # 'COMPANY' 또는 'CUSTOMER' 값, 기본값은 'COMPANY'
        item_type = data.get("item_type", "company")

        client_business_registration_number = data.get("business_registration_number")
        allow_duplicate = data.get("allow_duplicate", False)

        # 조회된 데이터인 경우 중복 체크를 건너뛰도록 함
        if client_business_registration_number and user_id and not allow_duplicate:
            internal_brn = client_business_registration_number
            if not internal_brn.startswith("PRIVATE-"):
                internal_brn = f"PRIVATE-{internal_brn}"

            # 중복 체크 - 현재 사용자가 이미 등록한 사업자등록번호가 있는지 확인
            check_duplicate_query = """
            SELECT pei.*, cb.folder_id, f.name as folder_name
            FROM private_entity_info pei
            LEFT JOIN corp_bookmark cb ON pei.smtp_id = cb.company_id
            LEFT JOIN folder f ON cb.folder_id = f.id
            WHERE pei.business_registration_number = :business_registration_number
            AND pei.user_id = :user_id
            """

            # 이 회사가 저장된 모든 폴더 ID 가져오기
            get_all_folders_query = """
            SELECT DISTINCT cb.folder_id
            FROM private_entity_info pei
            JOIN corp_bookmark cb ON pei.smtp_id = cb.company_id
            WHERE pei.business_registration_number = :business_registration_number
            AND pei.user_id = :user_id
            """

            with get_db() as db:
                duplicate_result = db.execute(
                    text(check_duplicate_query),
                    {
                        "business_registration_number": internal_brn,
                        "user_id": user_id
                    }
                )
                duplicate_data = duplicate_result.fetchone()

                if duplicate_data:
                    # 중복된 데이터를 반환하여 프론트엔드에서 처리할 수 있도록 함
                    duplicate_info = dict(duplicate_data._mapping)

                    # 폴더 정보 추가
                    folder_info = {
                        "folder_id": duplicate_info.get("folder_id"),
                        "folder_name": duplicate_info.get("folder_name", "알 수 없는 폴더")
                    }

                    # 이 회사가 저장된 모든 폴더 ID 가져오기
                    folders_result = db.execute(
                        text(get_all_folders_query),
                        {
                            "business_registration_number": internal_brn,
                            "user_id": user_id
                        }
                    )

                    existing_folder_ids = [row[0] for row in folders_result.fetchall()]

                    return {
                        "success": False,
                        "error": "중복된 사업자등록번호",
                        "message": "동일한 사업자등록번호가 이미 등록되어 있습니다.",
                        "duplicate_data": duplicate_info,
                        "folder_info": folder_info,
                        "existing_folder_ids": existing_folder_ids
                    }

        internal_id = ""
        if client_business_registration_number:
            if client_business_registration_number.startswith("PRIVATE-"):
                internal_id = client_business_registration_number
            else:
                internal_id = f"PRIVATE-{client_business_registration_number}"
        else:
            internal_id = f"PRIVATE-{str(uuid.uuid4())[:8]}"

        # master_id가 있으면 그것을 smtp_id로 사용, 없으면 새로 생성
        master_id = company_data.get("master_id")
        if master_id:
            smtp_id = master_id  # master_id를 그대로 smtp_id로 사용
            log.info(f"Using master_id as smtp_id: {master_id}")
        else:
            smtp_id = f"SMTP-{str(uuid.uuid4())}"
            log.info(f"Generated new smtp_id: {smtp_id}")

        # 이미 동일한 smtp_id로 저장된 데이터가 있는지 확인
        with get_db() as db:
            check_smtp_id_query = """
            SELECT COUNT(*) FROM private_entity_info
            WHERE smtp_id = :smtp_id AND user_id = :user_id
            """

            smtp_id_result = db.execute(
                text(check_smtp_id_query),
                {
                    "smtp_id": smtp_id,
                    "user_id": user_id
                }
            )
            smtp_id_count = smtp_id_result.fetchone()[0]

            if smtp_id_count > 0:
                log.warning(f"이미 동일한 smtp_id가 존재합니다: {smtp_id}")
                # 기존 데이터가 있으면 새로운 smtp_id 생성
                smtp_id = f"SMTP-{str(uuid.uuid4())}"
                log.info(f"새로운 smtp_id 생성: {smtp_id}")

        family_info = data.get("family_info")

        collection_data = data.get("collection")

        if item_type == "company":
            if not company_data.get("company_name"):
                return {
                    "success": False,
                    "error": "필수 정보 누락",
                    "message": "회사명은 필수 입력 항목입니다."
                }
            company_data["user_id"] = user_id

            if "business_registration_number" in company_data:
                brn = company_data["business_registration_number"]
                if brn and not brn.startswith("PRIVATE-"):
                    company_data["business_registration_number"] = f"PRIVATE-{brn}"

            columns = []
            placeholders = []
            values = {}

            # 허용된 모든 필드 목록
            allowed_fields = [
                "company_name", "representative", "postal_code", "address", "phone_number",
                "fax_number", "website", "email", "company_type", "establishment_date",
                "founding_date", "employee_count", "industry_code1", "industry_code2",
                "industry", "main_product", "main_bank", "main_branch", "group_name",
                "stock_code", "corporate_number", "english_name", "trade_name", "fiscal_month",
                "sales_year", "recent_sales", "profit_year", "recent_profit",
                "operating_profit_year", "recent_operating_profit", "asset_year",
                "recent_total_assets", "debt_year", "recent_total_debt", "equity_year",
                "recent_total_equity", "capital_year", "recent_capital", "region1",
                "region2", "industry_major", "industry_middle", "industry_small",
                "latitude", "longitude", "birth_year", "family_shareholder_yn",
                "external_shareholder_yn", "financial_statement_year", "employees",
                "total_assets", "total_equity", "sales_amount", "net_income",
                "venture_confirmation_type", "venture_valid_from", "venture_valid_until",
                "confirming_authority", "new_reconfirmation_code", "sme_type", "research_info", "user_id"
            ]

            for i, (key, value) in enumerate(company_data.items(), 1):
                if value is not None and key in allowed_fields:
                    columns.append(key)
                    placeholders.append(f":{key}")
                    values[key] = value
        elif item_type == "collection":
            if not collection_data or not collection_data.get("name"):
                return {
                    "success": False,
                    "error": "필수 정보 누락",
                    "message": "콜렉션 이름은 필수 입력 항목입니다."
                }

            if "name" in collection_data:
                collection_name = collection_data.get("name", "")
                company_data["company_name"] = collection_name

            company_data["user_id"] = user_id

            columns = []
            placeholders = []
            values = {}

            for i, (key, value) in enumerate(company_data.items(), 1):
                if value is not None:
                    columns.append(key)
                    placeholders.append(f":{key}")
                    values[key] = value

            # collection 컬럼에 JSON 형태로 저장
            columns.append("collection")
            placeholders.append(":collection")
            values["collection"] = json.dumps(collection_data)
        else:  # customer
            if not customer_data.get("representative"):
                return {
                    "success": False,
                    "error": "필수 정보 누락",
                    "message": "대표자는 필수 입력 항목입니다."
                }
            # 데이터 변환: 고객 데이터를 회사 데이터 형식으로 변환
            # 대표자를 회사명 필드에 저장
            customer_data["company_name"] = customer_data.get("representative", "")
            customer_data["user_id"] = user_id

            # 쿼리 및 파라미터 준비
            columns = []
            placeholders = []
            values = {}

            # 허용된 모든 필드 목록
            allowed_fields = [
                "company_name", "representative", "postal_code", "address", "phone_number",
                "fax_number", "website", "email", "company_type", "establishment_date",
                "founding_date", "employee_count", "industry_code1", "industry_code2",
                "industry", "main_product", "main_bank", "main_branch", "group_name",
                "stock_code", "corporate_number", "english_name", "trade_name", "fiscal_month",
                "sales_year", "recent_sales", "profit_year", "recent_profit",
                "operating_profit_year", "recent_operating_profit", "asset_year",
                "recent_total_assets", "debt_year", "recent_total_debt", "equity_year",
                "recent_total_equity", "capital_year", "recent_capital", "region1",
                "region2", "industry_major", "industry_middle", "industry_small",
                "latitude", "longitude", "birth_year", "family_shareholder_yn",
                "external_shareholder_yn", "financial_statement_year", "employees",
                "total_assets", "total_equity", "sales_amount", "net_income",
                "venture_confirmation_type", "venture_valid_from", "venture_valid_until",
                "confirming_authority", "new_reconfirmation_code", "sme_type", "research_info", "user_id"
            ]

            for i, (key, value) in enumerate(customer_data.items(), 1):
                if value is not None and key in allowed_fields:
                    columns.append(key)
                    placeholders.append(f":{key}")
                    values[key] = value

        # 가족 정보가 있으면 처리
        if family_info and entity_type == "CUSTOMER":
            # 가족 정보 접근 제어 설정
            family_access_control = {
                "read": {"group_ids": [], "user_ids": []},
                "write": {"group_ids": [], "user_ids": []}
            }

            # 현재 사용자 ID를 가족 정보 접근 제어에 추가
            if user_id:
                family_access_control["read"]["user_ids"].append(user_id)
                family_access_control["write"]["user_ids"].append(user_id)

            # 가족 정보 JSON 구성
            family_data = {
                "members": family_info,
                "access_control": family_access_control
            }

            columns.append("family_info")
            placeholders.append(":family_info")
            values["family_info"] = json.dumps(family_data)

        # 사업자등록번호 내부용 추가
        if "business_registration_number" not in columns:
            columns.append("business_registration_number")
            placeholders.append(":business_registration_number")
            values["business_registration_number"] = internal_id
        # 만약 데이터에 이미 사업자 번호가 있지만 PRIVATE- 접두사가 없는 경우 추가
        elif values.get("business_registration_number") and not values["business_registration_number"].startswith("PRIVATE-"):
            values["business_registration_number"] = f"PRIVATE-{values['business_registration_number']}"

        # smtp_id 추가
        columns.append("smtp_id")
        placeholders.append(":smtp_id")
        values["smtp_id"] = smtp_id

        # entity_type 추가
        columns.append("entity_type")
        placeholders.append(":entity_type")
        values["entity_type"] = entity_type

        columns_str = ", ".join(columns)
        placeholders_str = ", ".join(placeholders)

        # 1. private_entity_info 테이블에 기업 정보 저장
        insert_query = f"""
        INSERT INTO private_entity_info ({columns_str})
        VALUES ({placeholders_str})
        RETURNING smtp_id, company_name
        """

        with get_db() as db:
            log.info(f"Executing query: {insert_query} with values: {values}")
            result = db.execute(text(insert_query), values)
            inserted = result.fetchone()

            if not inserted:
                return {
                    "success": False,
                    "error": "저장 실패",
                    "message": "기업 정보를 저장하는 데 실패했습니다."
                }

            inserted_smtp_id = inserted[0]
            company_name = inserted[1]

            # 2. 폴더 ID가 있으면 corp_bookmark 테이블에도 추가
            if folder_id:
                # corp_bookmark 테이블에 추가
                bookmark_query = """
                INSERT INTO corp_bookmark (user_id, company_id, business_registration_number, folder_id, created_at, updated_at)
                VALUES (:user_id, :company_id, :business_registration_number, :folder_id, now(), now())
                RETURNING id
                """

                bookmark_result = db.execute(
                    text(bookmark_query),
                    {
                        "user_id": user_id,
                        "company_id": inserted_smtp_id,  # 여기서 smtp_id를 company_id로 사용
                        "business_registration_number": internal_id,  # PRIVATE- 접두사가 추가된 사업자등록번호 사용
                        "folder_id": folder_id
                    }
                )
                bookmark_row = bookmark_result.fetchone()
                if bookmark_row:
                    log.info(f"Added company to bookmark with id: {bookmark_row[0]}")

            db.commit()

            return {
                "success": True,
                "message": "기업 정보가 성공적으로 저장되었습니다.",
                "data": {
                    "smtp_id": inserted_smtp_id,
                    "company_name": company_name,
                    "user_id": user_id
                }
            }

    except Exception as e:
        log.error("기업 정보 저장 오류: " + str(e))
        return {
            "success": False,
            "error": "저장 실패",
            "message": str(e)
        }

@router.get("/company/excel-template")
async def get_company_excel_template():
    """
    회사 정보 대량 등록을 위한 엑셀 템플릿 파일을 생성하고 다운로드합니다.
    """
    try:
        # 새 워크북 생성
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "회사 정보"

        # 스타일 정의
        header_font = Font(bold=True, color="FFFFFF")
        header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
        header_alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        required_fill = PatternFill(start_color="FFD966", end_color="FFD966", fill_type="solid")

        # 테두리 스타일
        thin_border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )

        # 헤더 행 추가 - CompanyForm과 동일한 필드 사용
        headers = [
            "회사명*", "사업자등록번호*", "대표자", "우편번호", "주소", "전화번호", "팩스번호",
            "웹사이트", "이메일", "회사유형", "설립일", "창립일", "직원수", "산업코드1",
            "산업코드2", "산업", "주요제품", "주거래은행", "주거래지점", "그룹명", "증권코드",
            "영문명", "상호", "법인등록번호", "결산월", "지역(시/도)", "지역(시/군/구)",
            "업종(대분류)", "업종(중분류)", "업종(소분류)"
        ]

        for col_idx, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col_idx, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_alignment
            cell.border = thin_border

            # 필수 필드 표시
            if header.endswith("*"):
                for row_idx in range(2, 102):  # 100개 행 추가
                    cell = ws.cell(row=row_idx, column=col_idx)
                    cell.fill = required_fill
                    cell.border = thin_border
            else:
                for row_idx in range(2, 102):  # 100개 행 추가
                    cell = ws.cell(row=row_idx, column=col_idx)
                    cell.border = thin_border

        # 샘플 데이터 없이 헤더만 포함

        # 열 너비 설정
        for col_idx in range(1, len(headers) + 1):
            ws.column_dimensions[openpyxl.utils.get_column_letter(col_idx)].width = 15

        # 설명 없이 데이터만 포함

        # 임시 파일로 저장
        with NamedTemporaryFile(delete=False, suffix=".xlsx") as tmp:
            wb.save(tmp.name)
            tmp_path = tmp.name

        # 파일 응답 생성 - 영문 파일명 사용
        return FileResponse(
            path=tmp_path,
            filename="company_template.xlsx",
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )

    except Exception as e:
        log.error(f"엑셀 템플릿 생성 오류: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"엑셀 템플릿 생성 중 오류가 발생했습니다: {str(e)}"
        )

@router.post("/company/import-excel")
async def import_companies_from_excel(
    request: Request,
    file: UploadFile = File(...),
    folder_id: str = None,
    user: UserModel = Depends(get_verified_user)
):
    """
    엑셀 파일에서 회사 정보를 대량으로 가져와 등록합니다.
    """
    # 폴더 ID 로깅
    query_folder_id = request.query_params.get("folder_id")
    log.info(f"Excel 가져오기 시작 - 함수 파라미터 폴더 ID: {folder_id}, 쿼리 파라미터 폴더 ID: {query_folder_id}")

    if not file.filename.endswith(('.xlsx', '.xls')):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="엑셀 파일(.xlsx 또는 .xls)만 업로드 가능합니다."
        )

    try:
        # 파일 내용 읽기
        contents = await file.read()

        # 엑셀 파일 파싱
        try:
            df = pd.read_excel(io.BytesIO(contents), sheet_name="회사 정보")
            log.info(f"엑셀 파일 파싱 성공: {len(df)} 행 읽음")
        except Exception as parse_error:
            log.error(f"엑셀 파일 파싱 오류: {str(parse_error)}", exc_info=True)
            return {
                "success": False,
                "error": "엑셀 파일 파싱 오류",
                "message": f"엑셀 파일을 읽는 중 오류가 발생했습니다: {str(parse_error)}"
            }

        # 필수 필드 확인
        required_fields = ["회사명*", "사업자등록번호*"]
        for field in required_fields:
            if field not in df.columns:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"필수 필드 '{field}'가 엑셀 파일에 없습니다."
                )

        # 빈 행 제거
        df = df.dropna(subset=["회사명*", "사업자등록번호*"], how="all")

        if df.empty:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="등록할 회사 정보가 없습니다."
            )

        # 데이터 유효성 검사
        validation_errors = []
        for idx, row in df.iterrows():
            row_num = idx + 2  # 엑셀 행 번호 (헤더 제외)

            # 필수 필드 검사
            if pd.isna(row["회사명*"]) or str(row["회사명*"]).strip() == "":
                validation_errors.append(f"{row_num}행: 회사명이 비어 있습니다.")

            if pd.isna(row["사업자등록번호*"]) or str(row["사업자등록번호*"]).strip() == "":
                validation_errors.append(f"{row_num}행: 사업자등록번호가 비어 있습니다.")
            else:
                # 사업자등록번호 형식 검사 (숫자만 허용)
                brn = str(row["사업자등록번호*"]).replace("-", "").strip()
                if not brn.isdigit():
                    validation_errors.append(f"{row_num}행: 사업자등록번호는 숫자만 입력해야 합니다.")

        if validation_errors:
            return {
                "success": False,
                "error": "데이터 유효성 검사 실패",
                "validation_errors": validation_errors
            }

        # 데이터 변환 및 저장
        success_count = 0
        error_count = 0
        errors = []

        user_id = user.id

        for idx, row in df.iterrows():
            row_num = idx + 2

            try:
                # 사업자등록번호 정리
                brn = str(row["사업자등록번호*"]).replace("-", "").strip()
                internal_brn = f"PRIVATE-{brn}"

                # 회사 데이터 준비 - CompanyForm과 동일한 구조로 맞춤
                company_data = {
                    "company_name": str(row["회사명*"]),
                    "business_registration_number": internal_brn,
                    "representative": str(row["대표자"]) if not pd.isna(row["대표자"]) else None,
                    "postal_code": str(row["우편번호"]) if not pd.isna(row["우편번호"]) else None,
                    "address": str(row["주소"]) if not pd.isna(row["주소"]) else None,
                    "phone_number": str(row["전화번호"]) if not pd.isna(row["전화번호"]) else None,
                    "fax_number": str(row["팩스번호"]) if not pd.isna(row["팩스번호"]) else None,
                    "website": str(row["웹사이트"]) if not pd.isna(row["웹사이트"]) else None,
                    "email": str(row["이메일"]) if not pd.isna(row["이메일"]) else None,
                    "company_type": str(row["회사유형"]) if not pd.isna(row["회사유형"]) else None,
                    "establishment_date": str(row["설립일"]) if not pd.isna(row["설립일"]) else None,
                    "founding_date": str(row["창립일"]) if not pd.isna(row["창립일"]) else None,
                    "employee_count": str(row["직원수"]) if not pd.isna(row["직원수"]) else None,
                    "industry_code1": str(row["산업코드1"]) if not pd.isna(row["산업코드1"]) else None,
                    "industry_code2": str(row["산업코드2"]) if not pd.isna(row["산업코드2"]) else None,
                    "industry": str(row["산업"]) if not pd.isna(row["산업"]) else None,
                    "main_product": str(row["주요제품"]) if not pd.isna(row["주요제품"]) else None,
                    "main_bank": str(row["주거래은행"]) if not pd.isna(row["주거래은행"]) else None,
                    "main_branch": str(row["주거래지점"]) if not pd.isna(row["주거래지점"]) else None,
                    "group_name": str(row["그룹명"]) if not pd.isna(row["그룹명"]) else None,
                    "stock_code": str(row["증권코드"]) if not pd.isna(row["증권코드"]) else None,
                    "user_id": user_id,
                    "entity_type": "COMPANY",
                    # 추가 필드 - 템플릿에 추가된 필드
                    "english_name": str(row["영문명"]) if "영문명" in row and not pd.isna(row["영문명"]) else None,
                    "trade_name": str(row["상호"]) if "상호" in row and not pd.isna(row["상호"]) else None,
                    "corporate_number": str(row["법인등록번호"]) if "법인등록번호" in row and not pd.isna(row["법인등록번호"]) else None,
                    "fiscal_month": str(row["결산월"]) if "결산월" in row and not pd.isna(row["결산월"]) else None,
                    "region1": str(row["지역(시/도)"]) if "지역(시/도)" in row and not pd.isna(row["지역(시/도)"]) else None,
                    "region2": str(row["지역(시/군/구)"]) if "지역(시/군/구)" in row and not pd.isna(row["지역(시/군/구)"]) else None,
                    "industry_major": str(row["업종(대분류)"]) if "업종(대분류)" in row and not pd.isna(row["업종(대분류)"]) else None,
                    "industry_middle": str(row["업종(중분류)"]) if "업종(중분류)" in row and not pd.isna(row["업종(중분류)"]) else None,
                    "industry_small": str(row["업종(소분류)"]) if "업종(소분류)" in row and not pd.isna(row["업종(소분류)"]) else None,
                    # 기타 필드 (CompanyForm과 동일하게)
                    "latitude": None,
                    "longitude": None,
                    "birth_year": None,
                    "family_shareholder_yn": None,
                    "external_shareholder_yn": None,
                    "financial_statement_year": None,
                    "employees": None,
                    "total_assets": None,
                    "total_equity": None,
                    "sales_amount": None,
                    "net_income": None,
                    "sme_type": None,
                    "research_info": None,
                    "venture_confirmation_type": None,
                    "venture_valid_from": None,
                    "venture_valid_until": None,
                    "confirming_authority": None,
                    "new_reconfirmation_code": None
                }

                # 중복 검사
                check_duplicate_query = """
                SELECT * FROM private_entity_info
                WHERE business_registration_number = :business_registration_number
                AND user_id = :user_id
                """

                try:
                    with get_db() as db:
                        try:
                            # 중복 검사
                            duplicate_result = db.execute(
                                text(check_duplicate_query),
                                {
                                    "business_registration_number": internal_brn,
                                    "user_id": user_id
                                }
                            )
                            duplicate_data = duplicate_result.fetchone()

                            if duplicate_data:
                                errors.append(f"{row_num}행: 사업자등록번호 '{brn}'는 이미 등록되어 있습니다.")
                                error_count += 1
                                continue

                            # SMTP ID 생성
                            smtp_id = f"SMTP-{str(uuid.uuid4())}"
                            log.info(f"행 {row_num}: SMTP ID 생성: {smtp_id}")

                            # CompanyForm과 동일한 방식으로 처리
                            # 컬럼과 값 준비
                            columns = []
                            placeholders = []
                            values = {}

                            # 허용된 모든 필드 목록
                            allowed_fields = [
                                "company_name", "representative", "postal_code", "address", "phone_number",
                                "fax_number", "website", "email", "company_type", "establishment_date",
                                "founding_date", "employee_count", "industry_code1", "industry_code2",
                                "industry", "main_product", "main_bank", "main_branch", "group_name",
                                "stock_code", "corporate_number", "english_name", "trade_name", "fiscal_month",
                                "sales_year", "recent_sales", "profit_year", "recent_profit",
                                "operating_profit_year", "recent_operating_profit", "asset_year",
                                "recent_total_assets", "debt_year", "recent_total_debt", "equity_year",
                                "recent_total_equity", "capital_year", "recent_capital", "region1",
                                "region2", "industry_major", "industry_middle", "industry_small",
                                "latitude", "longitude", "birth_year", "family_shareholder_yn",
                                "external_shareholder_yn", "financial_statement_year", "employees",
                                "total_assets", "total_equity", "sales_amount", "net_income",
                                "venture_confirmation_type", "venture_valid_from", "venture_valid_until",
                                "confirming_authority", "new_reconfirmation_code", "sme_type", "research_info", "user_id",
                                "business_registration_number"
                            ]

                            for key, value in company_data.items():
                                if value is not None and key in allowed_fields:
                                    columns.append(key)
                                    placeholders.append(f":{key}")
                                    values[key] = value

                            # smtp_id 추가
                            columns.append("smtp_id")
                            placeholders.append(":smtp_id")
                            values["smtp_id"] = smtp_id

                            # entity_type 추가
                            columns.append("entity_type")
                            placeholders.append(":entity_type")
                            values["entity_type"] = "COMPANY"

                            columns_str = ", ".join(columns)
                            placeholders_str = ", ".join(placeholders)

                            # 회사 정보 저장
                            insert_query = f"""
                            INSERT INTO private_entity_info ({columns_str})
                            VALUES ({placeholders_str})
                            RETURNING smtp_id, company_name
                            """

                            log.info(f"행 {row_num}: 회사 정보 저장 시도")
                            result = db.execute(text(insert_query), values)
                            inserted = result.fetchone()

                            if not inserted:
                                raise Exception("회사 정보 저장 실패")

                            inserted_smtp_id = inserted[0]
                            log.info(f"행 {row_num}: 회사 정보 저장 성공, smtp_id: {inserted_smtp_id}")

                            # corp_bookmark 테이블에도 저장
                            # 폴더 ID가 쿼리 파라미터에 없으면 함수 파라미터에서 가져옴
                            current_folder_id = folder_id or request.query_params.get("folder_id")
                            if current_folder_id:
                                log.info(f"행 {row_num}: 폴더 ID: {current_folder_id}로 북마크 추가 시도")
                                bookmark_query = """
                                INSERT INTO corp_bookmark (user_id, company_id, business_registration_number, folder_id, created_at, updated_at)
                                VALUES (:user_id, :company_id, :business_registration_number, :folder_id, now(), now())
                                RETURNING id
                                """

                                bookmark_params = {
                                    "user_id": user_id,
                                    "company_id": inserted_smtp_id,  # 저장된 smtp_id 사용
                                    "business_registration_number": internal_brn,  # PRIVATE- 접두사가 추가된 사업자등록번호 사용
                                    "folder_id": current_folder_id
                                }
                                bookmark_result = db.execute(text(bookmark_query), bookmark_params)
                                bookmark_row = bookmark_result.fetchone()
                                if bookmark_row:
                                    log.info(f"행 {row_num}: 북마크 추가 성공, id: {bookmark_row[0]}")
                                else:
                                    log.warning(f"행 {row_num}: 북마크 추가 실패")

                            db.commit()
                            log.info(f"행 {row_num}: 트랜잭션 커밋 성공")
                            success_count += 1
                        except Exception as db_error:
                            db.rollback()
                            log.error(f"행 {row_num}: 데이터베이스 오류: {str(db_error)}", exc_info=True)
                            errors.append(f"{row_num}행: 데이터베이스 오류 - {str(db_error)}")
                            error_count += 1
                except Exception as outer_error:
                    log.error(f"행 {row_num}: 외부 오류: {str(outer_error)}", exc_info=True)
                    errors.append(f"{row_num}행: 처리 중 오류 발생 - {str(outer_error)}")
                    error_count += 1

            except Exception as e:
                log.error(f"행 {row_num} 처리 중 오류: {str(e)}", exc_info=True)
                errors.append(f"{row_num}행: 처리 중 오류 발생 - {str(e)}")
                error_count += 1

        return {
            "success": True,
            "message": f"총 {success_count}개의 회사 정보가 성공적으로 등록되었습니다.",
            "total_rows": len(df),
            "success_count": success_count,
            "error_count": error_count,
            "errors": errors
        }

    except Exception as e:
        log.error(f"엑셀 파일 처리 오류: {str(e)}", exc_info=True)  # 스택 트레이스 추가
        return {
            "success": False,
            "error": "엑셀 파일 처리 오류",
            "message": f"엑셀 파일 처리 중 오류가 발생했습니다: {str(e)}",
            "detail": str(e)
        }

@router.get("/company/folders/{business_registration_number}")
async def get_company_folders(business_registration_number: str, user_id: str):
    """
    사업자등록번호로 회사가 저장된 폴더 목록을 가져옵니다.
    """
    try:
        # 사업자등록번호 형식 처리
        
        internal_brn = business_registration_number

        # 이 회사가 저장된 모든 폴더 ID 가져오기
        query = """
        SELECT DISTINCT f.id, f.name
        FROM corp_bookmark cb
        JOIN rb_folder f ON cb.folder_id = f.id
        WHERE cb.business_registration_number = :business_registration_number
        AND cb.user_id = :user_id        
        """

        with get_db() as db:
            result = db.execute(
                text(query),
                {
                    "business_registration_number": internal_brn,
                    "user_id": user_id
                }
            )

            folders = [{"id": row[0], "name": row[1]} for row in result.fetchall()]

            return {
                "success": True,
                "folders": folders
            }

    except Exception as e:
        log.error(f"폴더 목록 조회 오류: {str(e)}")
        return {
            "success": False,
            "error": "조회 실패",
            "message": str(e)
        }

@router.get("/company/lookup-by-brn/{business_registration_number}")
async def lookup_company_by_brn(business_registration_number: str):
    """
    사업자등록번호로 rb_master_company 테이블에서 회사 정보를 조회합니다.
    """
    try:
        # 사업자등록번호 유효성 검사
        if not business_registration_number or len(business_registration_number) < 5:
            return {
                "success": False,
                "error": "유효하지 않은 사업자등록번호",
                "message": "유효한 사업자등록번호를 입력해주세요."
            }

        # rb_master_company 테이블에서 조회 - 모든 필드 가져오기
        query = """
        SELECT
            master_id,
            company_name,
            representative,
            postal_code,
            address,
            phone_number,
            fax_number,
            website,
            email,
            company_type,
            establishment_date,
            founding_date,
            employee_count,
            industry_code1,
            industry_code2,
            industry,
            main_product,
            main_bank,
            main_branch,
            group_name,
            stock_code,
            business_registration_number,
            corporate_number,
            english_name,
            trade_name,
            fiscal_month,
            sales_year,
            recent_sales,
            profit_year,
            recent_profit,
            operating_profit_year,
            recent_operating_profit,
            asset_year,
            recent_total_assets,
            debt_year,
            recent_total_debt,
            equity_year,
            recent_total_equity,
            capital_year,
            recent_capital,
            region1,
            region2,
            industry_major,
            industry_middle,
            industry_small,
            latitude,
            longitude,
            representative_birth,
            is_family_shareholder,
            is_non_family_shareholder,
            financial_statement_year,
            total_assets,
            total_equity,
            revenue,
            net_income,
            sme_type,
            research_info,
            venture_confirmation_type,
            venture_valid_from,
            venture_valid_until,
            confirming_authority,
            new_reconfirmation_code
        FROM rb_master_company
        WHERE business_registration_number = :business_registration_number
        """

        with get_db() as db:
            result = db.execute(
                text(query),
                {"business_registration_number": business_registration_number}
            )
            company_data = result.fetchone()

            if not company_data:
                return {
                    "success": False,
                    "error": "회사 정보 없음",
                    "message": "해당 사업자등록번호로 등록된 회사 정보가 없습니다."
                }

            # 결과를 딕셔너리로 변환
            company_info = dict(company_data._mapping)

            # master_id가 있는지 확인하고 로그 출력
            if "master_id" in company_info:
                log.info(f"Found master_id in company_info: {company_info['master_id']}")
            else:
                log.warning("master_id not found in company_info")

            # 필드 이름 매핑 (rb_master_company -> private_entity_info)
            field_mapping = {
                "representative_birth": "birth_year",
                "is_family_shareholder": "family_shareholder_yn",
                "is_non_family_shareholder": "external_shareholder_yn",
                "revenue": "sales_amount",
                "financial_statement_year": "financial_statement_year",
                "total_assets": "total_assets",
                "total_equity": "total_equity",
                "net_income": "net_income",
                "employee_count": "employees",
                "sme_type": "sme_type",
                "research_info": "research_info",
                "venture_confirmation_type": "venture_confirmation_type",
                "venture_valid_from": "venture_valid_from",
                "venture_valid_until": "venture_valid_until",
                "confirming_authority": "confirming_authority",
                "new_reconfirmation_code": "new_reconfirmation_code",
                "master_id": "master_id"  # master_id 필드 추가
            }

            # 필드 이름 변환
            for old_field, new_field in field_mapping.items():
                if old_field in company_info and company_info[old_field] is not None:
                    company_info[new_field] = company_info[old_field]

            # 데이터 형식 변환
            if "financial_statement_year" in company_info and company_info["financial_statement_year"] is not None:
                try:
                    # 쉼표 제거 후 정수로 변환
                    if isinstance(company_info["financial_statement_year"], str) and "," in company_info["financial_statement_year"]:
                        company_info["financial_statement_year"] = int(company_info["financial_statement_year"].replace(",", ""))
                except:
                    pass

            # 우편번호 형식 변환
            if "postal_code" in company_info and company_info["postal_code"] is not None:
                if company_info["postal_code"].startswith("우)"):
                    company_info["postal_code"] = company_info["postal_code"].replace("우)", "").strip()

            return {
                "success": True,
                "data": company_info
            }

    except Exception as e:
        log.error(f"사업자등록번호 조회 오류: {str(e)}")
        return {
            "success": False,
            "error": "조회 실패",
            "message": str(e)
        }

@router.put("/company/update")
async def update_private_entity_info(request: Request):
    """
    기업 정보를 private_entity_info 테이블에서 업데이트합니다.
    """
    try:
        data = await request.json()
        company_data = data.get("company_data", {})
        business_registration_number = data.get("business_registration_number")
        entity_type = data.get("entity_type", "COMPANY")

        # 요청 데이터 전체 로깅
        log.info(f"update_private_entity_info 요청 데이터: {data}")
        user_id = data.get("user_id")
        if not user_id:
            user_id = data.get("userId")  # 이전 버전 호환성 유지
        log.info(f"userId: {user_id}, 타입: {type(user_id)}")

        # 콜렉션 데이터 처리
        collection_data = data.get("collection")

        # smtp_id를 필수로 사용
        smtp_id = company_data.get("smtp_id")
        if not smtp_id:
            return {
                "success": False,
                "error": "필수 정보 누락",
                "message": "smtp_id는 필수 입력 항목입니다."
            }

        if "business_registration_number" in company_data:
            brn = company_data["business_registration_number"]
            if brn and not brn.startswith("PRIVATE-"):
                company_data["business_registration_number"] = f"PRIVATE-{brn}"

            if brn:
                internal_brn = company_data["business_registration_number"]

                with get_db() as db:
                    check_duplicate_query = """
                    SELECT COUNT(*) FROM private_entity_info
                    WHERE business_registration_number = :business_registration_number
                    AND smtp_id != :smtp_id  -- 자기 자신은 제외
                    """

                    duplicate_result = db.execute(
                        text(check_duplicate_query),
                        {
                            "business_registration_number": internal_brn,
                            "smtp_id": smtp_id
                        }
                    )
                    duplicate_count = duplicate_result.fetchone()[0]

                    if duplicate_count > 0:
                        log.warning(f"중복된 사업자번호 발견 (단순 체크): {internal_brn}")
                        return {
                            "success": False,
                            "error": "중복된 사업자등록번호",
                            "message": "동일한 사업자등록번호가 이미 등록되어 있습니다."
                        }
        elif business_registration_number:
            if not business_registration_number.startswith("PRIVATE-"):
                brn = f"PRIVATE-{business_registration_number}"
            else:
                brn = business_registration_number

            with get_db() as db:
                check_duplicate_query = """
                SELECT COUNT(*) FROM private_entity_info
                WHERE business_registration_number = :business_registration_number
                AND smtp_id != :smtp_id  -- 자기 자신은 제외
                """

                duplicate_result = db.execute(
                    text(check_duplicate_query),
                    {
                        "business_registration_number": brn,
                        "smtp_id": smtp_id
                    }
                )
                duplicate_count = duplicate_result.fetchone()[0]

                if duplicate_count > 0:
                    log.warning(f"중복된 사업자번호 발견 (단순 체크): {brn}")
                    return {
                        "success": False,
                        "error": "중복된 사업자등록번호",
                        "message": "동일한 사업자등록번호가 이미 등록되어 있습니다."
                    }

            company_data["business_registration_number"] = brn

        family_info = company_data.pop("family_info", None)

        set_clauses = []
        params = {}

        params["smtp_id"] = smtp_id
        where_clause = "smtp_id = :smtp_id"

        for key, value in company_data.items():
            if key == "smtp_id":
                continue

            allowed_fields = [
                "company_name", "representative", "postal_code", "address", "phone_number",
                "fax_number", "website", "email", "company_type", "establishment_date",
                "founding_date", "employee_count", "industry_code1", "industry_code2",
                "industry", "main_product", "main_bank", "main_branch", "group_name",
                "stock_code", "corporate_number", "english_name", "trade_name", "fiscal_month",
                "sales_year", "recent_sales", "profit_year", "recent_profit",
                "operating_profit_year", "recent_operating_profit", "asset_year",
                "recent_total_assets", "debt_year", "recent_total_debt", "equity_year",
                "recent_total_equity", "capital_year", "recent_capital", "region1",
                "region2", "industry_major", "industry_middle", "industry_small",
                "latitude", "longitude", "birth_year", "family_shareholder_yn",
                "external_shareholder_yn", "financial_statement_year", "employees",
                "total_assets", "total_equity", "sales_amount", "net_income",
                "venture_confirmation_type", "venture_valid_from", "venture_valid_until",
                "confirming_authority", "new_reconfirmation_code", "sme_type", "research_info",
                "business_registration_number"
            ]

            if key in allowed_fields:
                set_clauses.append(f"{key} = :{key}")
                params[key] = value

        if family_info is not None:            

            family_data = {
                "members": family_info
            }

            set_clauses.append("family_info = :family_info")
            params["family_info"] = json.dumps(family_data)

        if collection_data is not None and entity_type.lower() == 'collection':
            set_clauses.append("collection = :collection")
            params["collection"] = json.dumps(collection_data)

        if not set_clauses:
            return {
                "success": False,
                "error": "업데이트 정보 누락",
                "message": "업데이트할 정보가 없습니다."
            }

        update_query = f"""
        UPDATE private_entity_info
        SET {", ".join(set_clauses)}
        WHERE {where_clause}
        RETURNING smtp_id, company_name, business_registration_number
        """

        with get_db() as db:
            log.info(f"Executing query: {update_query} with params: {params}")
            result = db.execute(text(update_query), params)
            updated = result.fetchone()

            if not updated:
                return {
                    "success": False,
                    "error": "업데이트 실패",
                    "message": "해당 정보를 가진 기업을 찾을 수 없습니다."
                }

            # 사업자번호가 업데이트된 경우 corp_bookmark 테이블도 업데이트
            if "business_registration_number" in params:
                # 관련된 북마크 가져오기
                bookmark_query = """
                SELECT id FROM corp_bookmark
                WHERE company_id = :company_id
                """
                bookmark_results = db.execute(
                    text(bookmark_query),
                    {"company_id": smtp_id}
                )
                bookmark_ids = [row[0] for row in bookmark_results.fetchall()]

                if bookmark_ids:
                    brn_for_bookmark = updated[2]

                    if len(brn_for_bookmark) > 20:
                        brn_for_bookmark = brn_for_bookmark[:20]
                        log.warning(f"사업자번호 길이가 20자를 초과하여 잘랐습니다: {brn_for_bookmark}")

                    bookmark_update_query = """
                    UPDATE corp_bookmark
                    SET business_registration_number = :business_registration_number,
                        updated_at = now()
                    WHERE id = ANY(:bookmark_ids)
                    """
                    db.execute(
                        text(bookmark_update_query),
                        {
                            "business_registration_number": brn_for_bookmark,
                            "bookmark_ids": bookmark_ids
                        }
                    )

            db.commit()

            return {
                "success": True,
                "message": "기업 정보가 성공적으로 업데이트되었습니다.",
                "data": {
                    "smtp_id": updated[0],
                    "company_name": updated[1]
                }
            }
    except Exception as e:
        log.error("기업 정보 업데이트 오류: " + str(e))
        return {
            "success": False,
            "error": "업데이트 실패",
            "message": str(e)
        }

# 파일 컨텐츠 업데이트 API
class ContentForm(BaseModel):
    content: str

@router.post("/files/{id}/data/content/update")
async def update_file_data_content_by_id(
    request: Request, id: str, form_data: ContentForm, user=Depends(get_verified_user)
):
    file = Files.get_file_by_id(id)

    if not file:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="파일을 찾을 수 없습니다.",
        )

    try:
        process_file(
            request,
            ProcessFileForm(file_id=id, content=form_data.content),
            user=user,
        )
        file = Files.get_file_by_id(id=id)
    except Exception as e:
        log.exception(e)
        log.error(f"Error processing file: {file.id}")

    return {"content": file.data.get("content", "")}



# 파일 데이터 내용 가져오기 API
@router.get("/files/{id}/data/content")
async def get_file_data_content_by_id(id: str, user=Depends(get_verified_user)):
    file = Files.get_file_by_id(id)

    if not file:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="파일을 찾을 수 없습니다.",
        )

    return {"content": file.data.get("content", "")}

# 파일 내용 가져오기 API
@router.get("/files/{id}/content")
async def get_file_content_by_id(
    id: str, user=Depends(get_verified_user), attachment: bool = False
):
    log.info(f"Getting file content for ID: {id}, attachment: {attachment}")
    file = Files.get_file_by_id(id)

    if not file:
        log.warning(f"File not found with ID: {id}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="파일을 찾을 수 없습니다.",
        )

    try:
        file_path = Storage.get_file(file.path)
        file_path = Path(file_path)
        log.info(f"Retrieved file path: {file_path}, exists: {file_path.is_file()}")

        # 파일이 존재하는지 확인
        if file_path.is_file():
            # Handle Unicode filenames
            filename = file.meta.get("name", file.filename)
            encoded_filename = quote(filename)  # RFC5987 encoding

            content_type = file.meta.get("content_type", "text/plain")
            log.info(f"File content type: {content_type}, filename: {filename}")

            headers = {}

            if attachment:
                headers["Content-Disposition"] = (
                    f"attachment; filename*=UTF-8''{encoded_filename}"
                )
            else:
                # PDF 파일 확인 및 content_type 설정 개선
                is_pdf = False

                # 1. 파일명으로 PDF 여부 확인
                if filename and filename.lower().endswith(".pdf"):
                    is_pdf = True
                    log.info(f"PDF detected by filename: {filename}")

                # 2. content_type으로 PDF 여부 확인
                if content_type and "pdf" in content_type.lower():
                    is_pdf = True
                    log.info(f"PDF detected by content_type: {content_type}")

                if is_pdf:
                    headers["Content-Disposition"] = (
                        f"inline; filename*=UTF-8''{encoded_filename}"
                    )
                    content_type = "application/pdf"
                    log.info("Setting content_type to application/pdf")
                elif content_type != "text/plain":
                    headers["Content-Disposition"] = (
                        f"attachment; filename*=UTF-8''{encoded_filename}"
                    )

            # 텍스트 파일은 항상 text/plain으로 리턴
            if filename.lower().endswith(".txt"):
                content_type = "text/plain"


            # PDF 파일인 경우 최종 확인 후 강제 적용
            if filename.lower().endswith(".pdf"):
                response = FileResponse(file_path, headers=headers, media_type="application/pdf")
                return response

            return FileResponse(file_path, headers=headers, media_type=content_type)
        else:
            log.warning(f"File path exists but file not found at: {file_path}")

            # 파일이 존재하지 않으면 데이터베이스 내용 반환 시도
            if file.data and "content" in file.data:
                log.info("File not found on disk, returning content from database")
                content = file.data.get("content", "")

                # HTML 내용이면 text/html로, 그 외에는 text/plain으로 반환
                if content.strip().startswith("<") and content.strip().endswith(">"):
                    content_type = "text/html"
                else:
                    content_type = "text/plain"

                # 스트리밍 응답으로 콘텐츠 반환
                def content_generator():
                    yield content.encode("utf-8")

                filename = file.meta.get("name", file.filename)
                encoded_filename = quote(filename)
                headers = {
                    "Content-Disposition": f"attachment; filename*=UTF-8''{encoded_filename}"
                }

                return StreamingResponse(
                    content_generator(),
                    media_type=content_type,
                    headers=headers,
                )

            # 데이터베이스에도 내용이 없으면 오류 반환
            log.error(f"File not found and no content in database for ID: {id}")
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="파일을 찾을 수 없습니다.",
            )
    except Exception as e:
        log.exception(e)
        log.error(f"Error getting file content for ID {id}: {str(e)}")

        # 오류 발생 시 데이터베이스에서 내용 반환 시도
        try:
            if file.data and "content" in file.data:
                log.info("Error accessing file, returning content from database")
                content = file.data.get("content", "")

                # HTML 내용이면 text/html로, 그 외에는 text/plain으로 반환
                if content.strip().startswith("<") and content.strip().endswith(">"):
                    content_type = "text/html"
                else:
                    content_type = "text/plain"

                # 스트리밍 응답으로 콘텐츠 반환
                def content_generator():
                    yield content.encode("utf-8")

                filename = file.meta.get("name", file.filename)
                encoded_filename = quote(filename)
                headers = {
                    "Content-Disposition": f"attachment; filename*=UTF-8''{encoded_filename}"
                }

                return StreamingResponse(
                    content_generator(),
                    media_type=content_type,
                    headers=headers,
                )
        except Exception as inner_e:
            log.exception(inner_e)
            log.error(f"Failed to return database content after file error: {str(inner_e)}")

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"파일 내용을 가져오는 중 오류 발생: {str(e)}",
        )


# 파일 정보 가져오기 API
@router.get("/files/{id}")
async def get_file_by_id(id: str, user=Depends(get_verified_user)):
    file = Files.get_file_by_id(id)

    if not file:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="파일을 찾을 수 없습니다.",
        )


    return file


# 파일 내용 업데이트 API
@router.post("/files/update_content")
def update_file_content(
    request: Request,
    file: UploadFile = File(...),
    file_id: str = Form(...),
    update_only: bool = Form(True),
    user=Depends(get_verified_user),
):
    """
    Update the content of an existing file in both database and file system.
    This endpoint only updates the content without creating a new file.
    """
    log.info(f"Updating file content for file_id: {file_id}")
    try:
        existing_file = Files.get_file_by_id(file_id)

        if not existing_file:
            log.warning(f"File not found for update: {file_id}")
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="파일을 찾을 수 없습니다.",
            )

        # 파일 시스템에 내용 업데이트
        contents = file.file.read()
        if not contents:
            log.warning(f"Empty content provided for file update: {file_id}")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="비어있는 파일 내용입니다.",
            )

        log.info(f"File content length for update: {len(contents)} bytes")

        # 기존 파일 경로 유지하면서 내용만 업데이트
        file_path = existing_file.path
        log.info(f"Existing file path: {file_path}")

        if file_path:
            # 로컬 파일 경로 얻기
            local_path = Storage.get_file(file_path)
            log.info(f"Local file path for update: {local_path}")

            # 디렉토리가 존재하는지 확인하고 필요하면 생성
            try:
                directory = os.path.dirname(local_path)
                if not os.path.exists(directory):
                    log.info(f"Creating directory for file: {directory}")
                    os.makedirs(directory, exist_ok=True)
            except Exception as e:
                log.warning(f"Failed to create directory: {e}")

            # 파일 시스템에 내용 쓰기
            try:
                with open(local_path, "wb") as f:
                    f.write(contents)
                log.info(f"File content updated successfully at {local_path}")

                # 파일이 존재하는지 확인
                if os.path.exists(local_path):
                    file_size = os.path.getsize(local_path)
                    log.info(f"Confirmed file exists with size: {file_size} bytes")
                else:
                    log.warning(f"File still doesn't exist after write: {local_path}")
            except Exception as write_error:
                log.exception(f"Error writing to file: {write_error}")
                # 오류가 발생했지만 계속 진행 (DB 업데이트 시도)

        else:
            # 경로가 없으면 새 파일 생성
            filename = f"{file_id}_{existing_file.filename}"
            log.info(f"No existing path, creating new file: {filename}")

            # 파일 스트림 위치를 처음으로 되돌려 놓기
            file.file.seek(0)

            try:
                _, file_path = Storage.upload_file(file.file, filename)
                log.info(f"New file created at path: {file_path}")

                # 파일 메타데이터에 경로 업데이트
                Files.update_file_metadata_by_id(file_id, {"path": file_path})
                log.info(f"File metadata updated with new path")
            except Exception as upload_error:
                log.exception(f"Error uploading new file: {upload_error}")
                # 오류가 발생했지만 계속 진행 (DB 업데이트 시도)

        # 텍스트 디코딩
        try:
            content_text = contents.decode('utf-8', errors='replace')
            log.info(f"Content decoded successfully, length: {len(content_text)}")
        except Exception as e:
            log.warning(f"Failed to decode file content as UTF-8: {e}")
            content_text = ""

        # DB에 내용 업데이트 (process_file 함수 호출)
        try:
            result = process_file(
                request,
                ProcessFileForm(
                    file_id=file_id,
                    content=content_text
                ),
                user=user,
            )
            log.info(f"File content processed successfully in database for file_id: {file_id}")
        except Exception as e:
            log.exception(e)
            log.error(f"Error processing file content: {file_id}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"파일 내용 처리 중 오류 발생: {str(e)}",
            )

        # 업데이트된 파일 정보 반환
        updated_file = Files.get_file_by_id(file_id)
        if updated_file:
            log.info(f"File update complete for {file_id}")
            return updated_file
        else:
            log.error(f"Failed to get updated file information for {file_id}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="업데이트된 파일 정보를 가져올 수 없습니다.",
            )

    except HTTPException:
        raise
    except Exception as e:
        log.exception(e)
        log.error(f"Unhandled error in update_file_content: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )

# 파일 콘텐츠를 파일 시스템에 직접 업데이트 API
@router.post("/files/{id}/content/update")
async def update_file_content_by_id(
    request: Request, id: str, user=Depends(get_verified_user)
):
    """
    파일 콘텐츠를 파일 시스템에 직접 업데이트합니다.
    이 엔드포인트는 클라이언트가 직접 전송한 내용을 파일 시스템의 해당 파일에 저장합니다.
    """
    try:
        # 파일 존재 여부 확인
        file = Files.get_file_by_id(id)
        if not file:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="파일을 찾을 수 없습니다."
            )
        
        # 파일 경로 확인
        file_path = file.path
        if not file_path:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="파일 경로가 없습니다."
            )
        
        # 요청 본문 읽기
        content = await request.body()
        if not content:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="업데이트할 내용이 없습니다."
            )
        
        # Storage 클래스를 사용하여 파일 시스템에 저장
        try:
            # get_file_path 대신 get_file 메소드 사용
            real_path = Storage.get_file(file_path)
            
            # 파일 디렉토리 확인 및 생성
            os.makedirs(os.path.dirname(real_path), exist_ok=True)
            
            # 파일에 내용 쓰기
            with open(real_path, "wb") as f:
                f.write(content)
                
            log.info(f"파일 내용이 성공적으로 업데이트되었습니다: {id}, 경로: {real_path}")
            
            # 데이터베이스 업데이트를 위한 처리
            try:
                # 텍스트 디코딩
                content_text = content.decode('utf-8', errors='replace')
                log.info(f"Content decoded successfully, length: {len(content_text)}")
                
                # DB에 내용 업데이트 (process_file 함수 호출)
                process_file(
                    request,
                    ProcessFileForm(file_id=id, content=content_text),
                    user=user,
                )
                log.info(f"File content processed successfully in database for file_id: {id}")
                fileSystemSaved = True
            except Exception as db_error:
                log.exception(f"데이터베이스 업데이트 중 오류 발생: {db_error}")
                fileSystemSaved = True
                # 데이터베이스 업데이트 실패해도 파일 시스템에는 저장됨
            
            return {
                "success": True,
                "fileSystemSaved": fileSystemSaved,
                "message": "파일 내용이 성공적으로 업데이트되었습니다."
            }
        except Exception as e:
            log.exception(f"파일 시스템에 저장 중 오류 발생: {e}")
            
            # 파일 시스템 저장 실패 시 데이터베이스만 업데이트 시도
            try:
                # 텍스트 디코딩
                content_text = content.decode('utf-8', errors='replace')
                
                # DB에 내용 업데이트 (process_file 함수 호출)
                process_file(
                    request,
                    ProcessFileForm(file_id=id, content=content_text),
                    user=user,
                )
                log.info(f"File content saved to database only for file_id: {id}")
                
                return {
                    "success": True,
                    "fileSystemSaved": False,
                    "message": "파일 내용이 데이터베이스에만 저장되었습니다."
                }
            except Exception as db_error:
                log.exception(f"데이터베이스 업데이트 중 오류 발생: {db_error}")
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=f"파일 저장 중 오류가 발생했습니다: {str(e)}"
                )
            
    except HTTPException:
        raise
    except Exception as e:
        log.exception(f"파일 콘텐츠 업데이트 중 오류 발생: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"파일 콘텐츠 업데이트 중 오류가 발생했습니다: {str(e)}"
        )

