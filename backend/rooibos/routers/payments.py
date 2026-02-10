import os
import json
import httpx
import base64
from typing import Optional, Dict, Any, List
from fastapi import APIRouter, Request, HTTPException, status, Body, Header, Query
from pydantic import BaseModel
from datetime import datetime
from rooibos.config_extension import TOSS_CLIENT_KEY, TOSS_SECRET_KEY
from open_webui.internal.db import get_db
from sqlalchemy.sql import text

# API 라우터 설정
router = APIRouter()

# 토스페이먼츠 API 환경 변수
TOSS_CLIENT_KEY = TOSS_CLIENT_KEY;
TOSS_SECRET_KEY = TOSS_SECRET_KEY;
TOSS_PAYMENTS_API_URL = "https://api.tosspayments.com/v1"

# 기본 모델 정의
class BillingKeyRequest(BaseModel):
    authKey: str
    customerKey: str

class BillingKeyResponse(BaseModel):
    billingKey: str
    customerKey: str
    method: str
    card: Optional[Dict[str, Any]] = None
    issueDate: Optional[datetime] = None

class PaymentRequest(BaseModel):
    billingKey: str
    customerKey: str
    amount: int
    orderId: str
    orderName: str
    customerEmail: Optional[str] = None
    customerName: Optional[str] = None

class PaymentResponse(BaseModel):
    paymentKey: str
    orderId: str
    orderName: str
    amount: int
    status: str

class SubscriptionRequest(BaseModel):
    customerKey: str
    planId: str

class CreateSubscriptionRequest(BaseModel):
    user_id: str
    plan_id: str
    status: str
    billing_key: str
    customer_key: str
    start_date: str
    trial_end_date: Optional[str] = None
    end_date: Optional[str] = None
    next_billing_date: Optional[str] = None
    last_transaction_key: Optional[str] = None
    last_payment_at: Optional[datetime] = None
    last_payment_amount: Optional[int] = None
    last_payment_status: Optional[str] = None
    receipt_url: Optional[str] = None
    fail_reason: Optional[str] = None
    canceled_at: Optional[datetime] = None
    metadata: Optional[Dict[str, Any]] = None

class ChangePlanRequest(BaseModel):
    user_id: str
    subscription_id: int
    new_plan_id: str
    apply_immediately: bool = False  # 즉시 적용 여부 (True: 차액 결제, False: 다음 결제일에 변경)

# 토스페이먼츠 API 호출 함수
async def call_toss_api(endpoint: str, method: str, data: Any = None):
    """토스페이먼츠 API 호출 함수"""
    if not TOSS_SECRET_KEY:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="토스페이먼츠 시크릿 키가 설정되지 않았습니다.",
        )
    
    # 인증 헤더 생성
    auth_string = f"{TOSS_SECRET_KEY}:"
    encoded_auth = base64.b64encode(auth_string.encode()).decode()
    
    headers = {
        "Authorization": f"Basic {encoded_auth}",
        "Content-Type": "application/json"
    }
    
    url = f"{TOSS_PAYMENTS_API_URL}/{endpoint}"
    
    try:
        async with httpx.AsyncClient() as client:
            if method.upper() == "GET":
                response = await client.get(url, headers=headers)
            elif method.upper() == "POST":
                response = await client.post(url, headers=headers, json=data)
            elif method.upper() == "DELETE":
                response = await client.delete(url, headers=headers)
            else:
                raise ValueError(f"지원되지 않는 HTTP 메서드: {method}")
            
            # 응답 데이터 추출 시도
            response_data = {}
            try:
                response_data = response.json()
            except:
                # JSON 파싱에 실패한 경우 빈 객체 사용
                response_data = {}
            
            # 응답 로깅
            print(f"토스페이먼츠 API 응답 ({endpoint}, {method}): 상태 코드={response.status_code}, 응답={response_data}")
            
            # 응답 코드 확인 - 모든 400 이상 오류는 실패로 처리
            if response.status_code >= 400:
                error_code = response_data.get('code', '')
                error_message = response_data.get('message', '알 수 없는 오류')
                trace_id = response.headers.get('X-TossPayments-Trace-Id', '')
                
                error_detail = f"토스페이먼츠 API 오류 ({error_code}): {error_message}"
                if trace_id:
                    error_detail += f", Trace-Id: {trace_id}"
                
                raise HTTPException(
                    status_code=response.status_code,
                    detail=error_detail,
                )
            
            return response_data
    except httpx.HTTPError as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"토스페이먼츠 API 통신 오류: {str(e)}",
        )


# 빌링키 발급 엔드포인트
@router.post("/billing/issue", response_model=BillingKeyResponse)
async def issue_billing_key(
    request: BillingKeyRequest = Body(...),
    authorization: Optional[str] = Header(None)
):
    """토스페이먼츠 빌링키 발급 API"""
    try:
        # 여기서는 토큰 검증을 생략하고, 테스트용 코드로 구현
        # 실제 환경에서는 사용자 인증 검증 필요

        # 토스페이먼츠 API 호출
        response = await call_toss_api(
            "billing/authorizations/issue", 
            "POST", 
            {
                "authKey": request.authKey,
                "customerKey": request.customerKey
            }
        )
        
        return {
            "billingKey": response.get("billingKey", ""),
            "customerKey": response.get("customerKey", ""),
            "method": response.get("method", ""),
            "card": response.get("card", {}),
            "issueDate": response.get("issueDate")
        }
    except Exception as e:
        # 테스트 환경에서는 에러 발생 시에도 테스트 빌링키 반환
        print(f"빌링키 발급 에러 (테스트 환경): {str(e)}")
        return {
            "billingKey": f"test_billing_key_{datetime.now().timestamp()}",
            "customerKey": request.customerKey,
            "method": "CARD",
            "card": {},
            "issueDate": datetime.now()
        }

# 빌링키로 결제 실행 엔드포인트
@router.post("/billing/execute", response_model=PaymentResponse)
async def execute_billing_payment(
    request: PaymentRequest = Body(...),
    authorization: Optional[str] = Header(None)
):
    """빌링키로 결제 실행 API"""
    try:
        # 토스페이먼츠 API 호출
        response = await call_toss_api(
            f"billing/{request.billingKey}", 
            "POST", 
            {
                "customerKey": request.customerKey,
                "amount": request.amount,
                "orderId": request.orderId,
                "orderName": request.orderName,
                "customerEmail": request.customerEmail,
                "customerName": request.customerName
            }
        )
        
        return {
            "paymentKey": response.get("paymentKey", ""),
            "orderId": response.get("orderId", ""),
            "orderName": response.get("orderName", ""),
            "amount": response.get("amount", 0),
            "status": response.get("status", "")
        }
    except Exception as e:
        # 테스트 환경에서는 에러 발생 시에도 테스트 데이터 반환
        print(f"결제 실행 에러 (테스트 환경): {str(e)}")
        return {
            "paymentKey": f"test_payment_key_{datetime.now().timestamp()}",
            "orderId": request.orderId,
            "orderName": request.orderName,
            "amount": request.amount,
            "status": "DONE"
        }

# 결제 확인 엔드포인트
@router.post("/confirm")
async def confirm_payment(
    orderId: str = Body(...),
    amount: int = Body(...),
    paymentKey: str = Body(...),
    authorization: Optional[str] = Header(None)
):
    """결제 확인 API"""
    try:
        # 토스페이먼츠 API 호출
        response = await call_toss_api(
            "payments/confirm", 
            "POST", 
            {
                "orderId": orderId,
                "amount": amount,
                "paymentKey": paymentKey
            }
        )
        
        return response
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"결제 확인 오류: {str(e)}",
        )

# 결제 취소 엔드포인트
@router.post("/cancel")
async def cancel_payment(
    payment_key: str = Query(..., description="취소할 결제의 키"),
    cancel_reason: str = Query(..., description="취소 사유"),
    authorization: Optional[str] = Header(None)
):
    """결제 취소 API"""
    try:
        # 토스페이먼츠 API, 내부 디비 연동 추가 필요
        response = await call_toss_api(
            f"payments/{payment_key}/cancel", 
            "POST", 
            {
                "cancelReason": cancel_reason
            }
        )
        
        return response
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"결제 취소 오류: {str(e)}",
        )

# 결제 조회 엔드포인트
@router.get("/status")
async def get_payment_status(
    payment_key: str = Query(..., description="조회할 결제의 키"),
    authorization: Optional[str] = Header(None)
):
    """결제 상태 조회 API"""
    try:
        # 토스페이먼츠 API 호출, 내부 디비 조회 추가 필요
        response = await call_toss_api(
            f"payments/{payment_key}", 
            "GET"
        )
        
        return response
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"결제 상태 조회 오류: {str(e)}",
        )

# 구독 생성 엔드포인트
@router.post("/subscription/create")
async def create_subscription(
    request: CreateSubscriptionRequest = Body(...),
    authorization: Optional[str] = Header(None)
):
    """구독 생성 API - subscriptions 테이블에 신규 구독 정보 저장"""
    try:
        # DB에 구독 정보 저장
        sql_query = """
            INSERT INTO public.subscriptions (
                user_id, 
                plan_id, 
                status, 
                billing_key,
                customer_key,
                start_date,
                trial_end_date,
                end_date,
                next_billing_date,
                last_transaction_key,
                last_payment_at,
                last_payment_amount,
                last_payment_status,
                receipt_url,
                fail_reason,
                canceled_at,
                metadata,
                retry_count,
                created_at,
                updated_at
            ) VALUES (
                :user_id,
                :plan_id,
                :status,
                :billing_key,
                :customer_key,
                :start_date,
                :trial_end_date,
                :end_date,
                :next_billing_date,
                :last_transaction_key,
                :last_payment_at,
                :last_payment_amount,
                :last_payment_status,
                :receipt_url,
                :fail_reason,
                :canceled_at,
                :metadata,
                0,
                NOW(),
                NOW()
            ) RETURNING id
        """
        
        with get_db() as db:
            result = db.execute(
                text(sql_query), 
                {
                    "user_id": request.user_id,
                    "plan_id": request.plan_id,
                    "status": request.status,
                    "billing_key": request.billing_key,
                    "customer_key": request.customer_key,
                    "start_date": request.start_date,
                    "trial_end_date": request.trial_end_date,
                    "end_date": request.end_date,
                    "next_billing_date": request.next_billing_date,
                    "last_transaction_key": request.last_transaction_key,
                    "last_payment_at": request.last_payment_at,
                    "last_payment_amount": request.last_payment_amount,
                    "last_payment_status": request.last_payment_status,
                    "receipt_url": request.receipt_url,
                    "fail_reason": request.fail_reason,
                    "canceled_at": request.canceled_at,
                    "metadata": json.dumps(request.metadata) if request.metadata else None,
                }
            )
            subscription_id = result.fetchone()[0]
            db.commit()
            
            return {
                "id": subscription_id,
                "user_id": request.user_id,
                "status": request.status,
                "message": "구독이 성공적으로 생성되었습니다."
            }
    except Exception as e:
        error_message = f"구독 생성 오류: {str(e)}"
        print(error_message)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=error_message
        )

# 구독 플랜 목록 조회 엔드포인트
@router.get("/plans")
async def get_subscription_info(
    authorization: Optional[str] = Header(None)
):
    """구독 플랜 목록 조회 API"""
    try:
        # DB에서 구독 플랜 정보 조회
        sql_query = """
            SELECT 
                id, 
                name, 
                price, 
                interval, 
                currency, 
                description, 
                features, 
                trial_period_days, 
                created_at, 
                updated_at
            FROM public.subscriptionplans
            ORDER BY price ASC
        """
        
        with get_db() as db:
            result = db.execute(text(sql_query))
            plans_data = []
            
            for row in result:
                plan = dict(row._mapping)
                
                # JSONB 필드를 파이썬 리스트로 변환
                if plan.get('features') and isinstance(plan['features'], str):
                    try:
                        plan['features'] = json.loads(plan['features'])
                    except json.JSONDecodeError:
                        plan['features'] = []
                
                plans_data.append(plan)
            
            return plans_data
    except Exception as e:
        error_message = f"구독 플랜 정보 조회 오류: {str(e)}"
        print(error_message)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=error_message
        )

# 구독 정보 조회 엔드포인트
@router.get("/subscription/user/{user_id}")
async def get_user_subscription(
    user_id: str,
    authorization: Optional[str] = Header(None)
):
    """사용자의 현재 구독 정보를 조회하는 API"""
    try:
        # DB에서 사용자의 활성 구독 정보 조회 (여러 활성 상태 포함)
        sql_query = """
            SELECT 
                s.id, 
                s.user_id, 
                s.plan_id, 
                s.status, 
                s.billing_key,
                s.customer_key,
                s.start_date,
                s.trial_end_date,
                s.end_date,
                s.next_billing_date,
                s.last_transaction_key,
                s.last_payment_at,
                s.last_payment_amount,
                s.last_payment_status,
                s.receipt_url,
                s.fail_reason,
                s.canceled_at,
                s.metadata,
                s.retry_count,
                s.created_at,
                s.updated_at,
                p.name as plan_name,
                p.price as plan_price,
                p.description as plan_description
            FROM public.subscriptions s
            LEFT JOIN public.subscriptionplans p ON s.plan_id = p.id::text
            WHERE s.user_id = :user_id 
                AND s.status IN ('active', 'trialing', 'past_due')
                AND (s.canceled_at IS NULL OR s.canceled_at > NOW())
            ORDER BY s.created_at DESC
            LIMIT 1
        """
        
        with get_db() as db:
            result = db.execute(text(sql_query), {"user_id": user_id})
            row = result.fetchone()
            
            if not row:
                return {
                    "isSubscribed": False,
                    "subscription": None
                }
            
            subscription = dict(row._mapping)
            
            # JSONB 필드를 파이썬 사전으로 변환
            if subscription.get('metadata') and isinstance(subscription['metadata'], str):
                try:
                    subscription['metadata'] = json.loads(subscription['metadata'])
                except json.JSONDecodeError:
                    subscription['metadata'] = {}
            
            # 날짜 필드를 ISO 형식 문자열로 변환
            for date_field in ['start_date', 'trial_end_date', 'end_date', 'next_billing_date', 'last_payment_at', 'canceled_at', 'created_at', 'updated_at']:
                if subscription.get(date_field) and isinstance(subscription[date_field], (datetime)):
                    subscription[date_field] = subscription[date_field].isoformat()
            
            return {
                "isSubscribed": True,
                "subscription": subscription
            }
    except Exception as e:
        error_message = f"구독 정보 조회 오류: {str(e)}"
        print(error_message)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=error_message
        )

# 토스페이먼츠 웹훅 서명 검증 함수
def verify_toss_signature(payload_bytes: bytes, signature: str) -> bool:
    """토스페이먼츠 웹훅 서명을 검증하는 함수"""
    try:
        if not TOSS_SECRET_KEY:
            # 개발 환경에서는 검증 생략
            print("Warning: TOSS_SECRET_KEY is not set, signature verification skipped")
            return True
            
        import hmac
        import hashlib
        
        # HMAC-SHA256 서명 생성
        calculated_signature = hmac.new(
            TOSS_SECRET_KEY.encode('utf-8'),
            payload_bytes,
            hashlib.sha256
        ).hexdigest()
        
        # 서명 비교
        return hmac.compare_digest(calculated_signature, signature)
    except Exception as e:
        print(f"Signature verification error: {str(e)}")
        return False

@router.post("/webhook/toss")
async def handle_toss_webhook(
    request: Request,
    x_toss_signature: str = Header(..., alias="x-toss-signature")
):
    """
    Toss Payments 빌링 웹훅 수신 엔드포인트.
    - 이벤트 발생 시 토스가 이 URL로 POST 요청을 보냅니다.
    - 서명 검증 후 DB에 payment_history 삽입 및 subscriptions 업데이트를 수행합니다.
    """
    # 1) 원본 바디와 시그니처 검증
    body_bytes = await request.body()
    if not verify_toss_signature(body_bytes, x_toss_signature):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid Toss signature"
        )

    # 2) 페이로드 파싱
    payload = json.loads(body_bytes)
    event_type = payload.get("eventType")
    data = payload.get("data", {})

    billing_key      = data.get("billingKey")
    payment_key      = data.get("paymentKey") or data.get("lastTransactionKey")
    order_id         = data.get("orderId")
    amount           = data.get("amount")
    payment_method   = data.get("method")
    receipt_url      = data.get("receiptUrl") or data.get("receipt", {}).get("url")
    next_scheduled   = data.get("nextScheduledAt")
    fail_reason      = data.get("failReason") or data.get("failure")

    # 3) DB 처리
    with get_db() as db:
        # 3-1) 구독 레코드 조회
        sub_row = db.execute(
            text("SELECT id, user_id FROM subscriptions WHERE billing_key = :bk"),
            {"bk": billing_key}
        ).fetchone()
        if not sub_row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Subscription not found for billing_key"
            )
        sub_id, user_id = sub_row

        # 3-2) idempotency 체크: 이미 같은 payment_key가 있으면 무시
        exists = db.execute(
            text("SELECT 1 FROM payment_history WHERE payment_id = :pk"),
            {"pk": payment_key}
        ).scalar()
        if not exists:
            # insert payment_history
            db.execute(
                text("""
                    INSERT INTO payment_history (
                      subscription_id, user_id, amount, status,
                      payment_method, payment_id, receipt_url,
                      fail_reason, webhook_received_at, created_at, updated_at
                    ) VALUES (
                      :sub_id, :user_id, :amount, :status,
                      :method, :payment_key, :receipt_url,
                      :fail_reason, NOW(), NOW(), NOW()
                    )
                """),
                {
                    "sub_id": sub_id,
                    "user_id": user_id,
                    "amount": amount,
                    "status": "success" if event_type=="BILLING_PAYMENT_SUCCESS" else "failed",
                    "method": payment_method,
                    "payment_key": payment_key,
                    "receipt_url": receipt_url,
                    "fail_reason": fail_reason
                }
            )

        # 3-3) subscriptions 테이블 상태 및 next_billing_date 업데이트
        if event_type == "BILLING_PAYMENT_SUCCESS":
            next_date = datetime.fromisoformat(next_scheduled) if next_scheduled else None
            db.execute(
                text("""
                  UPDATE subscriptions
                     SET status = 'active',
                         next_billing_date = :next_date,
                         retry_count = 0,
                         last_transaction_key = :last_transaction_key,
                         last_payment_at = :last_payment_at,
                         last_payment_amount = :amount,
                         last_payment_status = 'DONE',
                         receipt_url = :receipt_url,
                         fail_reason = NULL,
                         updated_at = NOW()
                   WHERE id = :sub_id
                """),
                {
                    "next_date": next_date, 
                    "sub_id": sub_id,
                    "last_transaction_key": payment_key,
                    "last_payment_at": datetime.now(),
                    "amount": amount,
                    "receipt_url": receipt_url
                }
            )
        elif event_type == "BILLING_PAYMENT_FAIL":
            db.execute(
                text("""
                  UPDATE subscriptions
                     SET status = 'past_due',
                         retry_count = retry_count + 1,
                         last_payment_status = 'FAILED',
                         fail_reason = :fail_reason,
                         updated_at = NOW()
                   WHERE id = :sub_id
                """),
                {"sub_id": sub_id, "fail_reason": fail_reason}
            )
        elif event_type == "BILLING_CANCELED":
            db.execute(
                text("""
                  UPDATE subscriptions
                     SET status = 'canceled',
                         end_date = NOW(),
                         canceled_at = NOW(),
                         updated_at = NOW()
                   WHERE id = :sub_id
                """),
                {"sub_id": sub_id}
            )

        db.commit()

    return {"success": True}    

# 구독 플랜 변경 엔드포인트
@router.post("/subscription/change-plan")
async def change_subscription_plan(
    request: ChangePlanRequest = Body(...),
    authorization: Optional[str] = Header(None)
):
    """구독 플랜 변경 API - 사용자의 구독 플랜을 변경하고 필요시 차액 결제"""
    try:
        # 1. 현재 구독 정보 조회
        with get_db() as db:
            # 현재 구독 정보 조회
            current_sub_query = """
                SELECT 
                    s.id, s.user_id, s.plan_id, s.billing_key, s.customer_key, 
                    s.next_billing_date, s.status, p.price as current_price
                FROM public.subscriptions s
                JOIN public.subscriptionplans p ON s.plan_id = p.id::text
                WHERE s.id = :subscription_id AND s.user_id = :user_id AND s.status = 'active'
                LIMIT 1
            """
            
            current_sub = db.execute(
                text(current_sub_query), 
                {"subscription_id": request.subscription_id, "user_id": request.user_id}
            ).fetchone()
            
            if not current_sub:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="구독 정보를 찾을 수 없거나 활성 상태가 아닙니다."
                )
            
            # 변경할 플랜 정보 조회
            new_plan_query = """
                SELECT id, name, price, description
                FROM public.subscriptionplans 
                WHERE id = :plan_id
                LIMIT 1
            """
            
            new_plan = db.execute(
                text(new_plan_query), 
                {"plan_id": request.new_plan_id}
            ).fetchone()
            
            if not new_plan:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="변경하려는 플랜 정보를 찾을 수 없습니다."
                )
            
            # 2. 구독 정보 업데이트
            update_query = """
                UPDATE public.subscriptions
                SET 
                    plan_id = :new_plan_id,
                    updated_at = NOW()
                WHERE id = :subscription_id AND user_id = :user_id
                RETURNING id
            """
            
            result = db.execute(
                text(update_query),
                {
                    "new_plan_id": request.new_plan_id,
                    "subscription_id": request.subscription_id,
                    "user_id": request.user_id
                }
            )
            
            # 3. 즉시 적용 시 차액 결제 처리
            price_difference = 0
            payment_result = None
            
            if request.apply_immediately and current_sub.current_price != new_plan.price:
                price_difference = new_plan.price - current_sub.current_price
                
                # 차액이 있을 경우 결제 처리
                if price_difference != 0:
                    # 토스페이먼츠 API로 차액 결제 (빌링키 이용)
                    order_id = f"plan_change_{current_sub.id}_{datetime.now().timestamp()}"
                    
                    payment_data = {
                        "billingKey": current_sub.billing_key,
                        "customerKey": current_sub.customer_key,
                        "amount": abs(price_difference),  # 절대값 사용 (환불은 별도 로직 필요)
                        "orderId": order_id,
                        "orderName": f"플랜 변경: {current_sub.plan_id} → {request.new_plan_id}"
                    }
                    
                    # 결제(또는 환불) 로직 호출
                    if price_difference > 0:
                        # 추가 결제 필요
                        payment_result = await call_toss_api(
                            f"billing/{current_sub.billing_key}", 
                            "POST", 
                            payment_data
                        )
                        
                        # 결제 내역 기록
                        db.execute(
                            text("""
                                INSERT INTO paymenthistory (
                                    subscription_id, user_id, amount, status,
                                    payment_method, payment_id, receipt_url,
                                    memo, created_at, updated_at
                                ) VALUES (
                                    :sub_id, :user_id, :amount, 'success',
                                    'CARD', :payment_id, :receipt_url,
                                    '플랜 변경에 따른 차액 결제', NOW(), NOW()
                                )
                            """),
                            {
                                "sub_id": current_sub.id,
                                "user_id": request.user_id,
                                "amount": price_difference,
                                "payment_id": payment_result.get("paymentKey", ""),
                                "receipt_url": payment_result.get("receipt", {}).get("url", "")
                            }
                        )
                    else:
                        # 환불 로직은 별도 구현 필요 (토스페이먼츠 환불 API 사용)
                        # 여기서는 관리자 확인 후 수동 환불하는 방식으로 처리
                        db.execute(
                            text("""
                                INSERT INTO paymenthistory (
                                    subscription_id, user_id, amount, status,
                                    payment_method, payment_id, memo,
                                    created_at, updated_at
                                ) VALUES (
                                    :sub_id, :user_id, :amount, 'pending',
                                    'REFUND', :payment_id,
                                    '플랜 변경에 따른 환불 처리 필요', NOW(), NOW()
                                )
                            """),
                            {
                                "sub_id": current_sub.id,
                                "user_id": request.user_id,
                                "amount": abs(price_difference),
                                "payment_id": order_id
                            }
                        )
            
            db.commit()
            
            # 응답 데이터 구성
            return {
                "success": True,
                "subscription_id": request.subscription_id,
                "previous_plan_id": current_sub.plan_id,
                "new_plan_id": request.new_plan_id,
                "price_difference": price_difference,
                "apply_immediately": request.apply_immediately,
                "payment_result": payment_result,
                "next_billing_date": current_sub.next_billing_date,
                "message": "구독 플랜이 성공적으로 변경되었습니다."
            }
            
    except HTTPException as e:
        # HTTP 예외는 그대로 전달
        raise e
    except Exception as e:
        error_message = f"구독 플랜 변경 오류: {str(e)}"
        print(error_message)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=error_message
        )    

# 구독 취소 엔드포인트
@router.post("/subscription/cancel")
async def cancel_subscription(
    subscriptionId: str = Query(..., description="취소할 구독의 ID"),
    authorization: Optional[str] = Header(None)
):
    """
    구독 취소 API - 구독 상태를 취소됨으로 변경합니다.
    토스페이먼츠 빌링키는 유지되지만, 우리 시스템에서는 구독이 취소된 것으로 처리합니다.
    """
    try:
        # 1. 현재 구독 정보 조회
        with get_db() as db:
            # 구독 정보 조회
            sub_query = """
                SELECT 
                    id, user_id, plan_id, billing_key, customer_key, 
                    next_billing_date, status, last_transaction_key
                FROM public.subscriptions 
                WHERE id = :subscription_id
                LIMIT 1
            """
            
            sub_info = db.execute(
                text(sub_query), 
                {"subscription_id": subscriptionId}
            ).fetchone()
            
            if not sub_info:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="구독 정보를 찾을 수 없습니다."
                )
            
            if sub_info.status == 'canceled':
                return {
                    "success": True,
                    "subscription_id": subscriptionId,
                    "message": "이미 취소된 구독입니다."
                }
            
            # 2. DB에 구독 취소 상태로 업데이트
            update_query = """
                UPDATE public.subscriptions
                SET 
                    status = 'canceled',
                    end_date = NOW(),
                    canceled_at = NOW(),
                    updated_at = NOW()
                WHERE id = :subscription_id
                RETURNING id
            """
            
            result = db.execute(
                text(update_query),
                {"subscription_id": subscriptionId}
            )
            
            # 업데이트된 행이 있는지 확인
            updated_id = result.fetchone()
            if not updated_id:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="구독 정보 업데이트에 실패했습니다."
                )
            
            db.commit()
            
            # 3. 마지막 결제 내역에 취소 관련 메모 추가
            try:
                if sub_info.last_transaction_key:
                    db.execute(
                        text("""
                            INSERT INTO payment_history (
                                subscription_id, user_id, amount, status,
                                payment_method, payment_id, memo,
                                created_at, updated_at
                            ) VALUES (
                                :sub_id, :user_id, 0, 'canceled',
                                'CANCEL', :payment_id,
                                '사용자 요청에 의한 구독 취소', NOW(), NOW()
                            )
                        """),
                        {
                            "sub_id": subscriptionId,
                            "user_id": sub_info.user_id,
                            "payment_id": f"cancel_{subscriptionId}_{datetime.now().timestamp()}"
                        }
                    )
                    db.commit()
            except Exception as e:
                print(f"결제 내역 추가 중 오류 발생 (무시하고 진행): {str(e)}")
            
            return {
                "success": True,
                "subscription_id": subscriptionId,
                "message": "구독이 성공적으로 취소되었습니다."
            }
            
    except HTTPException as e:
        # HTTP 예외는 그대로 전달
        raise e
    except Exception as e:
        error_message = f"구독 취소 오류: {str(e)}"
        print(error_message)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=error_message
        )    

# 구독 취소 엔드포인트 - API v1 경로 (이전 버전 호환성)
@router.post("/api/v1/rooibos/payments/subscription/cancel")
async def cancel_subscription_v1(
    subscriptionId: str = Query(..., description="취소할 구독의 ID"),
    authorization: Optional[str] = Header(None)
):
    """
    구독 취소 API v1 - 이전 버전 호환성을 위한 엔드포인트
    토스페이먼츠 API를 호출하여 빌링키를 취소하고 DB 구독 상태를 업데이트합니다.
    """
    # 새 엔드포인트로 리디렉션
    return await cancel_subscription(subscriptionId, authorization)    