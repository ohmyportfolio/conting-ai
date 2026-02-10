from fastapi import APIRouter, Request, HTTPException, Depends
from typing import Optional, Dict, Any
from open_webui.internal.db import get_db
from sqlalchemy import text
from open_webui.env import SRC_LOG_LEVELS
from rooibos.config_extension import NAVER_MAP_CLIENT_ID, NAVER_MAP_CLIENT_SECRET, NAVER_ID, NAVER_CLIENT_SECRET
from starlette.responses import JSONResponse
from functools import lru_cache

import json
import logging
import requests
import time
import hashlib

log = logging.getLogger(__name__)
log.setLevel(SRC_LOG_LEVELS["COMFYUI"])

router = APIRouter()

@lru_cache(maxsize=500)
def cached_query_results(query_hash: str):
    return {}

def cache_result(query_hash: str, result: Dict[str, Any]) -> None:
    """쿼리 결과를 캐시에 저장"""
    cache_dict = cached_query_results(query_hash)
    if not cache_dict:
        cached_query_results.cache_clear()
        temp_dict = {query_hash: result}
        cached_query_results(query_hash)
    return result

def create_hash(data: str) -> str:
    """문자열에서 고정 길이 해시 생성"""
    return hashlib.md5(data.encode('utf-8')).hexdigest()

def search_place(query: str):
    url = "https://openapi.naver.com/v1/search/local.json"
    headers = {
        "X-Naver-Client-Id": str(NAVER_ID).strip(),
        "X-Naver-Client-Secret": str(NAVER_CLIENT_SECRET).strip(),
    }
    params = {"query": query}
    response = requests.get(url, headers=headers, params=params)

    if response.status_code != 200:
        return {"error": response.json()}

    data = response.json()

    if data.get("items"):
        for place in data["items"]:
            if "mapx" in place and "mapy" in place:
                try:
                    place["x"] = float(place["mapx"]) / 1e7
                    place["y"] = float(place["mapy"]) / 1e7
                except Exception:
                    place["x"] = None
                    place["y"] = None
        return data["items"]
    else:
        return {"error": "검색된 장소가 없습니다."}


def get_coordinates(query: str):
    cache_key = f"coordinates_{create_hash(query)}"
    cached_data = cached_query_results(cache_key)
    if cached_data:
        return cached_data.get(cache_key, {})

    url = "https://naveropenapi.apigw.ntruss.com/map-geocode/v2/geocode"
    headers = {
        "X-NCP-APIGW-API-KEY-ID": str(NAVER_MAP_CLIENT_ID).strip(),
        "X-NCP-APIGW-API-KEY": str(NAVER_MAP_CLIENT_SECRET).strip(),
    }
    params = {"query": query}
    response = requests.get(url, headers=headers, params=params)
    data = response.json()

    result = {}
    if data.get("addresses"):
        result = data["addresses"]
    else:
        result = {"error": "주소로 검색된 결과가 없습니다."}

    cache_result(cache_key, {cache_key: result})
    return result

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

def get_distance_conditions(lat, lng, distance, param_count):
    """효율적인 거리 계산 조건 생성 (성능 최적화된 구면 거리 계산)"""
    return f"""
        (
            6371 * 2 * asin(
                sqrt(
                    power(sin((radians(rmc.latitude) - radians(${param_count})) / 2), 2) +
                    cos(radians(${param_count})) * cos(radians(rmc.latitude)) *
                    power(sin((radians(rmc.longitude) - radians(${param_count + 1})) / 2), 2)
                )
            ) * 1000
        ) <= ${param_count + 2}
    """

def get_distance_expression(lat_col, lng_col, lat_param, lng_param):
    """재사용 가능한 거리 계산 표현식"""
    return f"""
        ROUND(
            (
                6371 * 2 * asin(
                    sqrt(
                        power(sin((radians({lat_col}) - radians({lat_param})) / 2), 2) +
                        cos(radians({lat_param})) * cos(radians({lat_col})) *
                        power(sin((radians({lng_col}) - radians({lng_param})) / 2), 2)
                    )
                )
            ) * 1000
        )
    """

@router.get("/")
async def search(
    request: Request,
):
    start_time = time.time()
    search_params = request.query_params
    id = search_params.get("id")
    query = search_params.get("query", "").strip()
    user_id = search_params.get("user_id")
    latitude = search_params.get("latitude")
    longitude = search_params.get("longitude")

    categories_str = search_params.get("queryCategories", "")
    categories = [cat.strip() for cat in categories_str.split(",") if cat.strip()]

    if "location" in categories and query:
        cache_key = f"location_{create_hash(query)}"
        cached_result = cached_query_results(cache_key)
        if cached_result:
            log.info(f"Cache hit for location query: {query}")
            return cached_result.get(cache_key, {})

        if "역" in query:
            location_result = search_place(query)
        else:
            location_result = get_coordinates(query)

        # 리스트인 경우와 딕셔너리인 경우 구분하여 처리
        if isinstance(location_result, list):
            result = {
                "success": True,
                "data": location_result,
                "total": len(location_result),
                "query": {
                    "search": query,
                    "filters": {},
                },
            }
        else:  # 딕셔너리인 경우
            result = {
                "success": not location_result.get("error", False),
                "data": location_result,
                "total": 0,
                "query": {
                    "search": query,
                    "filters": {},
                },
            }

            if location_result.get("error"):
                result["error"] = location_result["error"]

        cache_result(cache_key, {cache_key: result})
        return result

    user_latitude = float(search_params.get("userLatitude", 0))
    user_longitude = float(search_params.get("userLongitude", 0))

    filters_param = search_params.get("filters")
    filters = json.loads(filters_param) if filters_param else {}

    distance = float(filters.get("radius", {}).get("value", "200")) if filters.get("radius") else 200

    certification = filters.get("certification", {}).get("value") if filters.get("certification") else None

    employee_count_data = filters.get("employee_count", {})
    employee_count_min = employee_count_data.get("min") if filters.get("employee_count") else None
    employee_count_max = employee_count_data.get("max") if filters.get("employee_count") else None

    establishment_year = filters.get("establishment_year", {}).get("value") if filters.get("establishment_year") else None

    included_industries = filters.get("included_industries", {}).get("value") if filters.get("included_industries") else None
    excluded_industries = filters.get("excluded_industries", {}).get("value") if filters.get("excluded_industries") else None

    gender_raw = filters.get("gender", {}).get("value") if filters.get("gender") else None
    gender = "남" if gender_raw == "male" else ("여" if gender_raw == "female" else None)
    representative_age = filters.get("representative_age", {}).get("value") if filters.get("representative_age") else None

    def process_range_filter(data):
        if not data:
            return None, None
        min_val = data.get("min")
        max_val = data.get("max")

        min_val = None if min_val == '' else min_val
        max_val = None if max_val == '' else max_val

        return (min_val, max_val)

    net_profit_min, net_profit_max = process_range_filter(filters.get("net_profit"))
    profit_min, profit_max = process_range_filter(filters.get("profit"))
    sales_min, sales_max = process_range_filter(filters.get("sales"))
    unallocated_profit_min, unallocated_profit_max = process_range_filter(filters.get("unallocated_profit"))
    total_equity_min, total_equity_max = process_range_filter(filters.get("total_equity"))

    query_params = f"{id}_{query}_{user_id}_{latitude}_{longitude}_{categories_str}_{filters_param}"
    query_hash = create_hash(query_params)
    cached_result = cached_query_results(query_hash)
    if cached_result:
        log.info(f"Cache hit for query hash: {query_hash}")
        return cached_result.get(query_hash, {})

    try:
        params = []
        param_count = 1

        search_latitude = float(latitude) if latitude else user_latitude
        search_longitude = float(longitude) if longitude else user_longitude

        if not id:
            count_query = """
                SELECT COUNT(*)
                FROM rb_master_company rmc /*+ INDEX(rmc idx_rb_master_company_latitude_longitude) */
            """

            if certification or gender or representative_age or unallocated_profit_min or unallocated_profit_max or total_equity_min or total_equity_max:
                if gender or representative_age:
                    count_query += """
                        LEFT JOIN LATERAL (
                            SELECT me.gender
                            FROM smtp_executives me
                            WHERE rmc.business_registration_number = me.business_registration_number
                            AND me.position = '대표이사'
                            LIMIT 1
                        ) me ON true
                    """

                if unallocated_profit_min or unallocated_profit_max or total_equity_min or total_equity_max:
                    count_query += """
                        LEFT JOIN LATERAL (
                            SELECT
                                sfd.total_equity,
                                sfd.retained_earnings
                            FROM smtp_financial_company sfc
                            JOIN smtp_financial_data sfd ON sfd.financial_company_id = sfc.id
                            WHERE sfc.company_name = rmc.company_name
                            ORDER BY sfd.year DESC
                            LIMIT 1
                        ) sfd_latest ON true
                    """

            count_where_clauses = ["rmc.company_type != '개인' AND rmc.latitude IS NOT NULL"]
            count_params = []
            count_param_idx = 1

            if query:
                if len(categories) > 0:
                    search_conditions = []
                    for cat in categories:
                        if cat == "company":
                            search_conditions.append(f"rmc.company_name ILIKE ${count_param_idx}")
                            count_params.append(f"%{query}%")
                            count_param_idx += 1
                        elif cat == "representative":
                            search_conditions.append(f"rmc.representative ILIKE ${count_param_idx}")
                            count_params.append(f"%{query}%")
                            count_param_idx += 1
                        elif cat == "bizNumber":
                            search_conditions.append(f"rmc.business_registration_number ILIKE ${count_param_idx}")
                            count_params.append(f"%{query}%")
                            count_param_idx += 1
                        elif cat == "location":
                            search_conditions.append(f"rmc.address ILIKE ${count_param_idx}")
                            count_params.append(f"%{query}%")
                            count_param_idx += 1

                    if search_conditions:
                        count_where_clauses.append(f"({' OR '.join(search_conditions)})")
                else:
                    count_where_clauses.append(f"""(
                        rmc.company_name ILIKE ${count_param_idx}
                        OR rmc.representative ILIKE ${count_param_idx}
                        OR rmc.address ILIKE ${count_param_idx}
                    )""")
                    count_params.append(f"%{query}%")
                    count_param_idx += 1
            else:
                dist_condition = get_distance_conditions(
                    search_latitude, search_longitude, distance, count_param_idx
                )
                count_where_clauses.append(dist_condition)
                count_params.extend([search_latitude, search_longitude, distance])
                count_param_idx += 3

            numeric_filters = [
                ("employee_count", employee_count_min, employee_count_max),
                ("recent_sales", sales_min, sales_max),
                ("recent_profit", profit_min, profit_max),
                ("net_income", net_profit_min, net_profit_max)
            ]

            for field, min_val, max_val in numeric_filters:
                if min_val not in [None, '']:
                    count_where_clauses.append(f"COALESCE((rmc.{field})::numeric, 0) >= ${count_param_idx}")
                    count_params.append(min_val)
                    count_param_idx += 1

                if max_val not in [None, '']:
                    count_where_clauses.append(f"COALESCE((rmc.{field})::numeric, 0) <= ${count_param_idx}")
                    count_params.append(max_val)
                    count_param_idx += 1

            if establishment_year not in [None, '']:
                count_where_clauses.append(f"SUBSTRING(rmc.establishment_date, 1, 4)::INTEGER >= ${count_param_idx}")
                count_params.append(establishment_year)
                count_param_idx += 1

            if certification:
                cert_conditions = []
                if 'innobiz' in certification:
                    cert_conditions.append("rmc.sme_type @> '[{\"sme_type\": \"기술혁신\"}]'")
                if 'mainbiz' in certification:
                    cert_conditions.append("rmc.sme_type @> '[{\"sme_type\": \"경영혁신\"}]'")
                if 'research_institute' in certification:
                    cert_conditions.append("(rmc.research_info @> '[{\"division\": \"연구소\"}]' OR rmc.research_info @> '[{\"division\": \"전담부서\"}]')")
                if 'venture' in certification:
                    cert_conditions.append(f"rmc.confirming_authority = '벤처기업확인기관'")

                if cert_conditions:
                    count_where_clauses.append("(" + " AND ".join(cert_conditions) + ")")

            if unallocated_profit_min not in [None, '']:
                count_where_clauses.append(f"COALESCE(sfd_latest.retained_earnings::numeric, 0) >= ${count_param_idx}")
                count_params.append(unallocated_profit_min)
                count_param_idx += 1

            if unallocated_profit_max not in [None, '']:
                count_where_clauses.append(f"COALESCE(sfd_latest.retained_earnings::numeric, 0) <= ${count_param_idx}")
                count_params.append(unallocated_profit_max)
                count_param_idx += 1

            if total_equity_min not in [None, '']:
                count_where_clauses.append(f"COALESCE(sfd_latest.total_equity::numeric, 0) >= ${count_param_idx}")
                count_params.append(total_equity_min)
                count_param_idx += 1

            if total_equity_max not in [None, '']:
                count_where_clauses.append(f"COALESCE(sfd_latest.total_equity::numeric, 0) <= ${count_param_idx}")
                count_params.append(total_equity_max)
                count_param_idx += 1

            if gender:
                count_where_clauses.append(f"me.gender = ${count_param_idx}")
                count_params.append(gender)
                count_param_idx += 1

            if representative_age is not None:
                count_where_clauses.append(f"(EXTRACT(YEAR FROM CURRENT_DATE) - rmc.representative_birth::int) >= ${count_param_idx}")
                count_params.append(representative_age)
                count_param_idx += 1

            if included_industries:
                industry_list = included_industries.split(", ")
                placeholders = ", ".join([f"${count_param_idx + i}" for i in range(len(industry_list))])
                count_where_clauses.append(f"rmc.industry IN ({placeholders})")
                count_params.extend(industry_list)
                count_param_idx += len(industry_list)

            if excluded_industries:
                excluded_list = excluded_industries.split(", ")
                placeholders = ", ".join([f"${count_param_idx + i}" for i in range(len(excluded_list))])
                count_where_clauses.append(f"rmc.industry NOT IN ({placeholders})")
                count_params.extend(excluded_list)
                count_param_idx += len(excluded_list)

            count_query += " WHERE " + " AND ".join(count_where_clauses)
            count_executable_query = get_executable_query(count_query, count_params)
            log.info(f"Executing Count Query: {count_executable_query}")

            with get_db() as db:
                count_result = db.execute(text(count_executable_query))
                total_count = count_result.scalar()
        else:
            total_count = 1

        essential_columns = """
            rmc.master_id,
            rmc.company_name,
            rmc.representative,
            rmc.business_registration_number,
            rmc.address,
            rmc.phone_number,
            rmc.industry,
            rmc.establishment_date,
            rmc.employee_count,
            rmc.recent_sales,
            rmc.recent_profit,
            rmc.latitude,
            rmc.longitude
        """

        user_distance_expr = get_distance_expression('rmc.latitude', 'rmc.longitude',
                                                    f"${param_count}", f"${param_count + 1}")

        if id:
            sql_query = f"""
                SELECT
                    rmc.*,
                    cb.id as bookmark_id,
                    cb.user_id as bookmark_user_id,
                    cb.data as files,
                    sfd.total_equity as financial_total_equity,
                    {user_distance_expr} AS distance_from_user
            """
            params.extend([user_latitude, user_longitude])
            param_count += 2
        else:
            sql_query = f"""
                SELECT DISTINCT ON (rmc.master_id)
                    {essential_columns},
                    cb.id as bookmark_id
            """

        if not id:
            search_distance_expr = get_distance_expression('rmc.latitude', 'rmc.longitude',
                                                          f"${param_count}", f"${param_count + 1}")
            sql_query += f", {search_distance_expr} AS distance_from_search"
            params.extend([search_latitude, search_longitude])
            param_count += 2

            user_distance_expr = get_distance_expression('rmc.latitude', 'rmc.longitude',
                                                        f"${param_count}", f"${param_count + 1}")
            sql_query += f", {user_distance_expr} AS distance_from_user"
            params.extend([user_latitude, user_longitude])
            param_count += 2

        params.append(user_id)
        user_id_param = param_count
        param_count += 1

        if id:
            sql_query += f"""
                FROM rb_master_company rmc /*+ INDEX(rmc idx_rb_master_company_id) */
                LEFT JOIN corp_bookmark cb ON cb.company_id::text = rmc.master_id::text AND cb.user_id = ${user_id_param}
                LEFT JOIN LATERAL (
                    SELECT me.*
                    FROM smtp_executives me
                    WHERE rmc.business_registration_number = me.business_registration_number
                    AND me.position = '대표이사'
                    LIMIT 1
                ) me ON true
                LEFT JOIN LATERAL (
                    SELECT sfd.total_equity
                    FROM smtp_financial_company sfc
                    JOIN smtp_financial_data sfd ON sfd.financial_company_id = sfc.id
                    WHERE sfc.company_name = rmc.company_name
                    ORDER BY sfd.year DESC
                    LIMIT 1
                ) sfd ON true
                WHERE rmc.company_type != '개인' AND rmc.latitude IS NOT NULL
            """
        else:
            sql_query += f"""
                FROM rb_master_company rmc /*+ INDEX(rmc idx_rb_master_company_latitude_longitude) */
                LEFT JOIN corp_bookmark cb ON cb.company_id::text = rmc.master_id::text AND cb.user_id = ${user_id_param}
            """

            has_financial_filter = (unallocated_profit_min is not None or unallocated_profit_max is not None
                                  or total_equity_min is not None or total_equity_max is not None)

            has_executive_filter = (gender is not None or representative_age is not None)

            if has_executive_filter:
                sql_query += f"""
                    LEFT JOIN LATERAL (
                        SELECT me.*
                        FROM smtp_executives me
                        WHERE rmc.business_registration_number = me.business_registration_number
                        AND me.position = '대표이사'
                        LIMIT 1
                    ) me ON true
                """

            if has_financial_filter:
                sql_query += f"""
                    LEFT JOIN LATERAL (
                        SELECT
                            sfd.total_equity,
                            sfd.retained_earnings
                        FROM smtp_financial_company sfc
                        JOIN smtp_financial_data sfd ON sfd.financial_company_id = sfc.id
                        WHERE sfc.company_name = rmc.company_name
                        ORDER BY sfd.year DESC
                        LIMIT 1
                    ) sfd_latest ON true
                """

            sql_query += " WHERE rmc.company_type != '개인' AND rmc.latitude IS NOT NULL"

        if id:
            sql_query += f" AND (rmc.master_id = ${param_count} OR rmc.business_registration_number = ${param_count})"
            params.append(float(id))
            param_count += 1
        else:
            if query:
                if len(categories) > 0:
                    conditions = []
                    for cat in categories:
                        if cat == "company":
                            conditions.append(f"rmc.company_name ILIKE ${param_count}")
                            params.append(f"%{query}%")
                            param_count += 1
                        elif cat == "representative":
                            conditions.append(f"rmc.representative ILIKE ${param_count}")
                            params.append(f"%{query}%")
                            param_count += 1
                        elif cat == "bizNumber":
                            conditions.append(f"rmc.business_registration_number ILIKE ${param_count}")
                            params.append(f"%{query}%")
                            param_count += 1
                        elif cat == "location":
                            conditions.append(f"rmc.address ILIKE ${param_count}")
                            params.append(f"%{query}%")
                            param_count += 1

                    if conditions:
                        joined_conditions = " OR ".join(conditions)
                        sql_query += f" AND ({joined_conditions}) "
                else:
                    sql_query += f"""
                        AND (
                            rmc.company_name ILIKE ${param_count}
                            OR rmc.representative ILIKE ${param_count}
                            OR rmc.address ILIKE ${param_count}
                        )
                    """
                    params.append(f"%{query}%")
                    param_count += 1
            else:
                distance_condition = get_distance_conditions(
                    search_latitude, search_longitude, distance, param_count
                )
                sql_query += f" AND {distance_condition}"
                params.extend([search_latitude, search_longitude, float(distance)])
                param_count += 3

            numeric_filters = [
                ("employee_count", employee_count_min, employee_count_max),
                ("recent_sales", sales_min, sales_max),
                ("recent_profit", profit_min, profit_max),
                ("net_income", net_profit_min, net_profit_max)
            ]

            for field, min_val, max_val in numeric_filters:
                if min_val not in [None, '']:
                    sql_query += f" AND COALESCE((rmc.{field})::numeric, 0) >= ${param_count}"
                    params.append(min_val)
                    param_count += 1

                if max_val not in [None, '']:
                    sql_query += f" AND COALESCE((rmc.{field})::numeric, 0) <= ${param_count}"
                    params.append(max_val)
                    param_count += 1

            if establishment_year not in [None, '']:
                sql_query += f" AND SUBSTRING(rmc.establishment_date, 1, 4)::INTEGER >= ${param_count}"
                params.append(establishment_year)
                param_count += 1

            if unallocated_profit_min not in [None, '']:
                sql_query += f" AND COALESCE(sfd_latest.retained_earnings::numeric, 0) >= ${param_count}"
                params.append(unallocated_profit_min)
                param_count += 1

            if unallocated_profit_max not in [None, '']:
                sql_query += f" AND COALESCE(sfd_latest.retained_earnings::numeric, 0) <= ${param_count}"
                params.append(unallocated_profit_max)
                param_count += 1

            if total_equity_min not in [None, '']:
                sql_query += f" AND COALESCE(sfd_latest.total_equity::numeric, 0) >= ${param_count}"
                params.append(total_equity_min)
                param_count += 1

            if total_equity_max not in [None, '']:
                sql_query += f" AND COALESCE(sfd_latest.total_equity::numeric, 0) <= ${param_count}"
                params.append(total_equity_max)
                param_count += 1

            if gender:
                sql_query += f" AND me.gender = ${param_count}"
                params.append(gender)
                param_count += 1

            if representative_age is not None:
                sql_query += f" AND (EXTRACT(YEAR FROM CURRENT_DATE) - rmc.representative_birth::int) >= ${param_count}"
                params.append(representative_age)
                param_count += 1

            if certification:
                conditions = []
                if 'innobiz' in certification:
                    conditions.append("rmc.sme_type @> '[{\"sme_type\": \"기술혁신\"}]'")
                if 'mainbiz' in certification:
                    conditions.append("rmc.sme_type @> '[{\"sme_type\": \"경영혁신\"}]'")
                if 'research_institute' in certification:
                    conditions.append("(rmc.research_info @> '[{\"division\": \"연구소\"}]' OR rmc.research_info @> '[{\"division\": \"전담부서\"}]')")
                if 'venture' in certification:
                    conditions.append(f"rmc.confirming_authority = '벤처기업확인기관'")

                if conditions:
                    sql_query += " AND (" + " AND ".join(conditions) + ")"

            if included_industries:
                industry_list = included_industries.split(", ")
                placeholders = ", ".join([f"${param_count + i}" for i in range(len(industry_list))])
                sql_query += f" AND rmc.industry IN ({placeholders})"
                params.extend(industry_list)
                param_count += len(industry_list)

            if excluded_industries:
                excluded_list = excluded_industries.split(", ")
                placeholders = ", ".join([f"${param_count + i}" for i in range(len(excluded_list))])
                sql_query += f" AND rmc.industry NOT IN ({placeholders})"
                params.extend(excluded_list)
                param_count += len(excluded_list)

        if not id:
            if query:
                # DISTINCT ON 표현식과 ORDER BY 첫 번째 표현식 일치시키기
                sql_query += " ORDER BY rmc.master_id, rmc.company_name ASC"
            else:
                # 서브쿼리를 사용하여 DISTINCT ON과 ORDER BY 문제 해결
                sql_query = f"""
                    WITH distinct_companies AS (
                        {sql_query}
                        ORDER BY rmc.master_id, distance_from_search ASC
                    )
                    SELECT * FROM distinct_companies
                    ORDER BY distance_from_search ASC
                """


        executable_query = get_executable_query(sql_query, params)
        executable_query = '\n'.join(line for line in executable_query.splitlines() if line.strip())
        log.info(f"Executing SQL Query: {executable_query}")

        with get_db() as db:
            result = db.execute(text(executable_query))
            companies = [dict(row._mapping) for row in result.fetchall()]

        response = {
            "success": True,
            "data": companies,
            "total": total_count,
            "query": id or {
                "search": query,
                "filters": {
                    "latitude": latitude,
                    "longitude": longitude,
                    "userLatitude": user_latitude,
                    "userLongitude": user_longitude,
                    "distance": distance,
                },
            },
            "execution_time_ms": round((time.time() - start_time) * 1000, 2)
        }

        cache_result(query_hash, {query_hash: response})

        return response

    except Exception as e:
        log.error(f"Search error: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail={
                "success": False,
                "error": "Search failed",
                "message": str(e)
            }
        )

@router.get("/industries")
async def get_industries(query: str = ""):
    """
    rb_master_company 테이블에서 중복되지 않는 industry 값을 오름차순으로 조회합니다.
    query 파라미터가 전달되면, 해당 문자열을 포함하는 업종만 필터링하여 반환합니다.
    각 항목은 { id: industry, industry: industry } 형태로 반환됩니다.
    """
    try:
        # 캐시 키 생성
        cache_key = f"industries_{create_hash(query or 'all')}"
        cached_data = cached_query_results(cache_key)
        if cached_data:
            return cached_data.get(cache_key, {})

        with get_db() as db:
            base_query = """
                SELECT DISTINCT industry
                FROM rb_master_company /*+ INDEX(rb_master_company idx_rb_master_company_industry) */
                WHERE industry IS NOT NULL AND industry != ''
            """
            params = {}
            if query:
                base_query += " AND industry ILIKE :q"
                params["q"] = f"%{query}%"
            base_query += " ORDER BY industry ASC"

            result = db.execute(text(base_query), params)
            # 각 행의 첫번째 컬럼이 industry 값임
            industries = [row[0] for row in result.fetchall()]

        # 문자열 배열을 객체 배열로 변환
        industries_objs = [{"id": industry, "industry": industry} for industry in industries]

        response = {
            "success": True,
            "industries": industries_objs,
            "total": len(industries_objs)
        }

        # 결과를 캐시에 저장
        cache_result(cache_key, {cache_key: response})

        return response
    except Exception as e:
        log.error("Failed to fetch industries: %s", e)
        raise HTTPException(
            status_code=500,
            detail={
                "success": False,
                "error": "Failed to fetch industries",
                "message": str(e)
            }
        )

@router.get("/{id}/financialData")
async def get_corp_financialData(id: str):
    try:
        cache_key = f"financial_data_{create_hash(id)}"
        cached_data = cached_query_results(cache_key)
        if cached_data:
            return cached_data.get(cache_key, {})

        params = [id]

        sql_query = """
            WITH financial_data AS (
                SELECT
                    sfd.financial_company_id,
                    sfd.year,
                    sfd.revenue,
                    sfd.net_income,
                    sfd.operating_income,
                    sfd.total_assets,
                    sfd.total_liabilities,
                    sfd.total_equity,
                    sfd.capital_stock,
                    sfd.corporate_tax,
                    sfd.current_assets,
                    sfd.quick_assets,
                    sfd.inventory,
                    sfd.non_current_assets,
                    sfd.investment_assets,
                    sfd.tangible_assets,
                    sfd.intangible_assets,
                    sfd.current_liabilities,
                    sfd.non_current_liabilities,
                    sfd.retained_earnings,
                    sfd.profit,
                    sfd.sales_cost,
                    sfd.sales_profit,
                    sfd.sga,
                    sfd.other_income,
                    sfd.other_expenses,
                    sfd.pre_tax_income,
                    rmc.recent_total_assets,
                    rmc.recent_total_equity,
                    ROW_NUMBER() OVER (PARTITION BY sfd.year ORDER BY sfd.financial_company_id) as rn
                FROM rb_master_company rmc /*+ INDEX(rmc idx_rb_master_company_id) */
                JOIN smtp_financial_company sfc ON rmc.company_name = sfc.company_name
                JOIN smtp_financial_data sfd ON sfc.id = sfd.financial_company_id
                WHERE rmc.master_id = $1
            )
            SELECT * FROM financial_data
            WHERE rn = 1
            ORDER BY year DESC
        """

        query = get_executable_query(sql_query, params)

        with get_db() as db:
            log.info(f"Executing Financial Data Query: {query}")
            result = db.execute(text(query))
            financial_data = [dict(row._mapping) for row in result.fetchall()]

        response = {
            "success": True,
            "financial_data": financial_data,
            "total": len(financial_data),
        }

        cache_result(cache_key, {cache_key: response})

        return response
    except Exception as e:
        log.error(f"Financial Data API error: {e}")
        return {
            "success": False,
            "error": "Failed to fetch financial data",
            "message": str(e)
        }

@router.get("/details/{id}")
async def get_corp_details(id: str):
    """
    특정 회사의 상세 정보(연구소 정보, 주주 정보 등)를 가져옵니다.
    """
    try:
        cache_key = f"corp_details_{create_hash(id)}"
        cached_data = cached_query_results(cache_key)
        if cached_data:
            return cached_data.get(cache_key, {})

        params = [id]

        # 필요한 정보만 포함한 간소화된 쿼리
        sql_query = f"""
            SELECT
                rmc.master_id,
                rmc.company_name,
                rmc.is_family_shareholder,
                rmc.is_non_family_shareholder,
                rmc.research_info,
                rmc.venture_confirmation_type,
                rmc.venture_valid_from,
                rmc.venture_valid_until,
                rmc.sme_type
            FROM rb_master_company rmc
            WHERE rmc.master_id = $1
        """

        query = get_executable_query(sql_query, params)

        with get_db() as db:
            log.info(f"Executing Corp Details Query: {query}")
            result = db.execute(text(query))
            company_data = result.fetchone()
            
            if not company_data:
                return {
                    "success": False,
                    "error": "Company not found",
                    "message": f"No company found with ID: {id}"
                }
                
            company_details = dict(company_data._mapping)

        response = {
            "success": True,
            "data": company_details
        }

        cache_result(cache_key, {cache_key: response})

        return response
    except Exception as e:
        log.error(f"Company Details API error: {e}")
        return {
            "success": False,
            "error": "Failed to fetch company details",
            "message": str(e)
        }

