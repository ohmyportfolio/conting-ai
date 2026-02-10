// 토스페이먼츠 및 페이플 결제 API 모듈

import { WEBUI_API_BASE_URL } from "$lib/constants";
import { config } from "$lib/stores";
import { get } from "svelte/store";

// 토스페이먼츠 키 (환경 변수에서 가져옴)
let TOSS_CLIENT_KEY = '';
let TOSS_SECRET_KEY = '';
let TOSS_SECURITY_KEY = '';

// 페이플 키 (환경 변수에서 가져옴)
let PAYPLE_CLIENT_KEY = '';
let PAYPLE_CUST_KEY = '';

// 환경 변수에서 키 값 가져오기
try {
  const configValue = get(config);
  let TOSS_CLIENT_KEY = import.meta.env.VITE_TOSS_CLIENT_KEY || '';
	let TOSS_SECRET_KEY = import.meta.env.VITE_TOSS_SECRET_KEY || '';
	let TOSS_SECURITY_KEY = import.meta.env.VITE_TOSS_SECURITY_KEY || '';
  
  // 페이플 키 가져오기
  let PAYPLE_CLIENT_KEY = import.meta.env.VITE_PAYPLE_CLIENT_KEY || 'test_DF55F29DA654A8CBC0F0A9DD4B556486'; // 테스트 키
  let PAYPLE_CUST_KEY = import.meta.env.VITE_PAYPLE_CUST_KEY || 'abcd1234567890'; // 테스트 키

  console.log('Toss Keys (API):', {
    clientKey: TOSS_CLIENT_KEY,
    secretKey: TOSS_SECRET_KEY ? '***' : 'not set',
    securityKey: TOSS_SECURITY_KEY ? '***' : 'not set'
  });
  
  console.log('Payple Keys (API):', {
    clientKey: PAYPLE_CLIENT_KEY,
    custKey: PAYPLE_CUST_KEY ? '***' : 'not set'
  });
} catch (error) {
  console.error('Failed to get payment gateway keys from config:', error);
}

// 결제 초기화 함수
export async function initializePayment(token: string, paymentData: any) {
  try {
    const response = await fetch(`${WEBUI_API_BASE_URL}/payments/initialize`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`
      },
      body: JSON.stringify(paymentData)
    });

    if (!response.ok) {
      throw new Error('Payment initialization failed');
    }

    return await response.json();
  } catch (error) {
    console.error('Payment initialization error:', error);
    throw error;
  }
}

// 결제 상태 확인 함수
export async function checkPaymentStatus(token: string, paymentKey: string) {
  try {
    const response = await fetch(`${WEBUI_API_BASE_URL}/payments/status?paymentKey=${paymentKey}`, {
      method: 'GET',
      headers: {
        Authorization: `Bearer ${token}`
      }
    });

    if (!response.ok) {
      throw new Error('Payment status check failed');
    }

    return await response.json();
  } catch (error) {
    console.error('Payment status check error:', error);
    throw error;
  }
}

// 결제 승인 함수
export async function confirmPayment(token: string, paymentData: any) {
  try {
    const response = await fetch(`${WEBUI_API_BASE_URL}/payments/confirm`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`
      },
      body: JSON.stringify(paymentData)
    });

    if (!response.ok) {
      throw new Error('Payment confirmation failed');
    }

    return await response.json();
  } catch (error) {
    console.error('Payment confirmation error:', error);
    throw error;
  }
}

// 빌링키 발급 함수
export async function issueBillingKey(token: string, billingData: any) {
  try {
    const response = await fetch(`${WEBUI_API_BASE_URL}/rooibos/payments/billing/issue`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`
      },
      body: JSON.stringify(billingData)
    });

    if (!response.ok) {
      throw new Error('Billing key issuance failed');
    }

    return await response.json();
  } catch (error) {
    console.error('Billing key issuance error:', error);
    throw error;
  }
}

// 빌링키로 결제 실행 함수
export async function executeSubscriptionPayment(token: string, subscriptionData: any) {
  try {
    const response = await fetch(`${WEBUI_API_BASE_URL}/rooibos/payments/billing/execute`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`
      },
      body: JSON.stringify(subscriptionData)
    });

    if (!response.ok) {
      throw new Error('Subscription payment execution failed');
    }

    return await response.json();
  } catch (error) {
    console.error('Subscription payment execution error:', error);
    throw error;
  }
}

// 구독 생성 함수
export async function createSubscription(token: string, subscriptionData: any) {
  try {
    const response = await fetch(`${WEBUI_API_BASE_URL}/rooibos/payments/subscription/create`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`
      },
      body: JSON.stringify(subscriptionData)
    });

    if (!response.ok) {
      throw new Error('Subscription creation failed');
    }

    return await response.json();
  } catch (error) {
    console.error('Subscription creation error:', error);
    throw error;
  }
}

// 결제 취소 함수
export async function cancelPayment(token: string, cancelData: any) {
  try {
    const response = await fetch(`${WEBUI_API_BASE_URL}/api/v1/rooibos/payments/cancel`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`
      },
      body: JSON.stringify(cancelData)
    });

    if (!response.ok) {
      throw new Error('Payment cancellation failed');
    }

    return await response.json();
  } catch (error) {
    console.error('Payment cancellation error:', error);
    throw error;
  }
}

// 결제 내역 조회 함수
export async function getPaymentHistory(token: string) {
  try {
    const response = await fetch(`${WEBUI_API_BASE_URL}/api/v1/rooibos/payments/history`, {
      method: 'GET',
      headers: {
        Authorization: `Bearer ${token}`
      }
    });

    if (!response.ok) {
      throw new Error('Payment history retrieval failed');
    }

    return await response.json();
  } catch (error) {
    console.error('Payment history retrieval error:', error);
    throw error;
  }
}

// 구독 정보 조회 함수
export async function getSubscriptionInfo(token: string) {
  try {
    const response = await fetch(`${WEBUI_API_BASE_URL}/api/v1/rooibos/payments/subscription`, {
      method: 'GET',
      headers: {
        Authorization: `Bearer ${token}`
      }
    });

    if (!response.ok) {
      throw new Error('Subscription info retrieval failed');
    }

    return await response.json();
  } catch (error) {
    console.error('Subscription info retrieval error:', error);
    throw error;
  }
}

// 특정 사용자의 구독 정보 조회 함수
export async function getUserSubscription(token: string, userId: string) {
  try {
    const response = await fetch(`${WEBUI_API_BASE_URL}/rooibos/payments/subscription/user/${userId}`, {
      method: 'GET',
      headers: {
        Authorization: `Bearer ${token}`
      }
    });

    if (!response.ok) {
      throw new Error('User subscription info retrieval failed');
    }

    return await response.json();
  } catch (error) {
    console.error('User subscription info retrieval error:', error);
    // 오류 발생 시 기본값 반환
    return {
      isSubscribed: false,
      subscription: null
    };
  }
}

// 구독 취소 함수
export async function cancelSubscription(token: string, subscriptionId: string) {
  try {
    const response = await fetch(`${WEBUI_API_BASE_URL}/rooibos/payments/subscription/cancel?subscriptionId=${subscriptionId}`, {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${token}`
      }
    });

    if (!response.ok) {
      throw new Error('Subscription cancellation failed');
    }

    return await response.json();
  } catch (error) {
    console.error('Subscription cancellation error:', error);
    throw error;
  }
}

// 플랜 변경 함수
export async function changePlanSubscription(token: string, changePlanData: any) {
  try {
    const response = await fetch(`${WEBUI_API_BASE_URL}/rooibos/payments/subscription/change-plan`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`
      },
      body: JSON.stringify(changePlanData)
    });

    if (!response.ok) {
      throw new Error('Subscription plan change failed');
    }

    return await response.json();
  } catch (error) {
    console.error('Subscription plan change error:', error);
    throw error;
  }
}

// 직접 토스페이먼츠 API 호출 (프론트엔드에서 사용하지 않는 것이 좋음)
export async function callTossPaymentsAPI(endpoint: string, method: string, data: any) {
  try {
    // 환경 변수에서 키 값 다시 가져오기 (최신 값 보장)
    const configValue = get(config);
    const secretKey = configValue?.TOSS_SECRET_KEY || TOSS_SECRET_KEY || '';

    if (!secretKey) {
      throw new Error('Toss Secret Key is not set');
    }

    const url = `https://api.tosspayments.com/v1/${endpoint}`;
    const encodedSecretKey = btoa(`${secretKey}:`);

    const response = await fetch(url, {
      method,
      headers: {
        'Authorization': `Basic ${encodedSecretKey}`,
        'Content-Type': 'application/json'
      },
      body: method !== 'GET' ? JSON.stringify(data) : undefined
    });

    return await response.json();
  } catch (error) {
    console.error('Toss Payments API call error:', error);
    throw error;
  }
}

// ===================== 페이플 결제 API 함수 =====================

// 페이플 파트너 인증 함수
export async function paypleAuth() {
  try {
    // 페이플 파트너 인증 요청
    const authData = {
      cst_id: 'test', // 테스트 환경에서는 'test'
      custKey: PAYPLE_CUST_KEY,
      PCD_PAY_TYPE: 'card',
      PCD_SIMPLE_FLAG: 'Y'
    };

    // 서버를 통한 인증 요청 (CORS 문제 방지)
    const response = await fetch(`${WEBUI_API_BASE_URL}/rooibos/payments/payple/auth`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Referer': window.location.origin // 도메인 검증을 위한 Referer 설정
      },
      body: JSON.stringify(authData)
    });

    if (!response.ok) {
      const errorData = await response.json().catch(() => ({detail: '페이플 인증 실패'}));
      throw new Error(errorData.detail || '페이플 인증 실패');
    }

    return await response.json();
  } catch (error) {
    console.error('Payple auth error:', error);
    throw error;
  }
}

// 페이플 빌링키 발급 요청 함수
export async function paypleRequestBillingKey(customerData: any, successUrl: string, failUrl: string) {
  try {
    // 빌링키 발급 요청 데이터
    const billingKeyData = {
      PCD_PAY_TYPE: 'card',
      PCD_PAY_WORK: 'AUTH',
      PCD_CARD_VER: '01', // 정기결제용
      PCD_PAY_GOODS: customerData.goodsName || '구독 서비스',
      PCD_PAY_TOTAL: customerData.planPrice || 1000,
      PCD_PAYER_NAME: customerData.customerName,
      PCD_PAYER_EMAIL: customerData.customerEmail,
      PCD_RST_URL: successUrl,
      PCD_FAIL_URL: failUrl
    };

    // 서버를 통한 빌링키 발급 요청
    const response = await fetch(`${WEBUI_API_BASE_URL}/rooibos/payments/payple/billing/request`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify(billingKeyData)
    });

    if (!response.ok) {
      const errorData = await response.json().catch(() => ({detail: '빌링키 발급 요청 실패'}));
      throw new Error(errorData.detail || '빌링키 발급 요청 실패');
    }

    return await response.json();
  } catch (error) {
    console.error('Payple billing key request error:', error);
    throw error;
  }
}

// 페이플 빌링키로 결제 실행 함수
export async function paypleExecutePaymentWithBillingKey(token: string, paymentData: any) {
  try {
    // 빌링키로 결제 실행 요청
    const response = await fetch(`${WEBUI_API_BASE_URL}/rooibos/payments/payple/billing/payment`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`
      },
      body: JSON.stringify(paymentData)
    });

    if (!response.ok) {
      const errorData = await response.json().catch(() => ({detail: '빌링키 결제 실패'}));
      throw new Error(errorData.detail || '빌링키 결제 실패');
    }

    return await response.json();
  } catch (error) {
    console.error('Payple payment execution error:', error);
    throw error;
  }
}

// 페이플로 구독 생성 함수
export async function createPaypleSubscription(token: string, subscriptionData: any) {
  try {
    const response = await fetch(`${WEBUI_API_BASE_URL}/rooibos/payments/payple/subscription/create`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`
      },
      body: JSON.stringify(subscriptionData)
    });

    if (!response.ok) {
      const errorData = await response.json().catch(() => ({detail: '구독 생성 실패'}));
      throw new Error(errorData.detail || '구독 생성 실패');
    }

    return await response.json();
  } catch (error) {
    console.error('Payple subscription creation error:', error);
    throw error;
  }
}

// 페이플 구독 취소 함수
export async function cancelPaypleSubscription(token: string, subscriptionId: string) {
  try {
    const response = await fetch(`${WEBUI_API_BASE_URL}/rooibos/payments/payple/subscription/cancel?subscriptionId=${subscriptionId}`, {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${token}`
      }
    });

    if (!response.ok) {
      const errorData = await response.json().catch(() => ({detail: '구독 취소 실패'}));
      throw new Error(errorData.detail || '구독 취소 실패');
    }

    return await response.json();
  } catch (error) {
    console.error('Payple subscription cancellation error:', error);
    throw error;
  }
}

// 페이플 결제 내역 조회 함수
export async function getPayplePaymentHistory(token: string, userId: string) {
  try {
    const response = await fetch(`${WEBUI_API_BASE_URL}/rooibos/payments/payple/history?userId=${userId}`, {
      method: 'GET',
      headers: {
        Authorization: `Bearer ${token}`
      }
    });

    if (!response.ok) {
      const errorData = await response.json().catch(() => ({detail: '결제 내역 조회 실패'}));
      throw new Error(errorData.detail || '결제 내역 조회 실패');
    }

    return await response.json();
  } catch (error) {
    console.error('Payple payment history retrieval error:', error);
    throw error;
  }
}

// 구독 플랜 목록 조회 함수
export async function getSubscriptionPlans() {
  try {
    const response = await fetch(`${WEBUI_API_BASE_URL}/rooibos/payments/plans`, {
      method: 'GET',
      headers: {
        'Content-Type': 'application/json'
      }
    });

    if (!response.ok) {
      const errorData = await response.json().catch(() => ({detail: '구독 플랜 정보를 가져오는데 실패했습니다.'}));
      throw new Error(errorData.detail || '구독 플랜 정보를 가져오는데 실패했습니다.');
    }

    const data = await response.json();
    return {
      plans: data.map((plan: any) => ({
        id: plan.id.toString(),
        name: plan.name,
        price: plan.price,
        interval: plan.interval || 'Monthly',
        currency: plan.currency || 'KRW',
        description: plan.description || '',
        features: plan.features || [],
        trial_period_days: plan.trial_period_days || 0
      }))
    };
  } catch (error) {
    console.error('Subscription plans retrieval error:', error);
    // API 실패 시 기본 플랜 반환
    return {
      plans: [
        {
          id: 'basic',
          name: 'Basic Plan',
          price: 9900,
          interval: 'Monthly',
          currency: 'KRW',
          description: '개인 사용자를 위한 기본 플랜입니다.',
          features: [
            '월 100회 AI 대화',
            '기본 템플릿 사용',
            '이메일 지원',
            '모바일 앱 접근'
          ],
          trial_period_days: 7
        },
        {
          id: 'pro',
          name: 'Pro Plan',
          price: 29900,
          interval: 'Monthly',
          currency: 'KRW',
          description: '전문가를 위한 고급 플랜입니다.',
          features: [
            '무제한 AI 대화',
            '모든 템플릿 사용',
            '우선 지원',
            '고급 분석 도구',
            '팀 협업 기능',
            'API 접근'
          ],
          trial_period_days: 14
        },
        {
          id: 'enterprise',
          name: 'Enterprise Plan',
          price: 99900,
          interval: 'Monthly',
          currency: 'KRW',
          description: '기업을 위한 엔터프라이즈 플랜입니다.',
          features: [
            '무제한 AI 대화',
            '커스텀 템플릿',
            '전담 지원',
            '고급 보안',
            'SSO 연동',
            '온프레미스 배포',
            '24/7 지원'
          ],
          trial_period_days: 30
        }
      ]
    };
  }
}

// 특정 구독 플랜 조회 함수
export async function getSubscriptionPlan(planId: string) {
  try {
    const response = await fetch(`${WEBUI_API_BASE_URL}/rooibos/payments/plans/${planId}`, {
      method: 'GET',
      headers: {
        'Content-Type': 'application/json'
      }
    });

    if (!response.ok) {
      // API가 없는 경우 기본 플랜 데이터 반환
      const defaultPlans = {
        basic: {
          id: 'basic',
          name: 'Basic Plan',
          price: 9900,
          interval: 'Monthly',
          currency: 'KRW',
          description: '개인 사용자를 위한 기본 플랜입니다.',
          detailed_description: `
            Basic Plan은 개인 사용자가 AI 서비스를 시작하기에 완벽한 플랜입니다.
            월 100회의 AI 대화를 통해 다양한 작업을 수행할 수 있으며,
            기본 템플릿을 사용하여 효율적으로 작업할 수 있습니다.
          `,
          features: [
            '월 100회 AI 대화',
            '기본 템플릿 사용',
            '이메일 지원',
            '모바일 앱 접근'
          ],
          trial_period_days: 7,
          refund_policy: '구독 후 7일 이내 전액 환불 가능',
          billing_terms: '매월 자동 결제되며, 언제든지 취소 가능합니다.'
        },
        pro: {
          id: 'pro',
          name: 'Pro Plan',
          price: 29900,
          interval: 'Monthly',
          currency: 'KRW',
          description: '전문가를 위한 고급 플랜입니다.',
          detailed_description: `
            Pro Plan은 전문가와 파워 유저를 위한 고급 플랜입니다.
            무제한 AI 대화와 모든 템플릿 사용이 가능하며,
            팀 협업 기능과 API 접근까지 제공됩니다.
          `,
          features: [
            '무제한 AI 대화',
            '모든 템플릿 사용',
            '우선 지원',
            '고급 분석 도구',
            '팀 협업 기능',
            'API 접근'
          ],
          trial_period_days: 14,
          refund_policy: '구독 후 14일 이내 전액 환불 가능',
          billing_terms: '매월 자동 결제되며, 언제든지 취소 가능합니다.'
        },
        enterprise: {
          id: 'enterprise',
          name: 'Enterprise Plan',
          price: 99900,
          interval: 'Monthly',
          currency: 'KRW',
          description: '기업을 위한 엔터프라이즈 플랜입니다.',
          detailed_description: `
            Enterprise Plan은 대규모 기업과 조직을 위한 최고급 플랜입니다.
            커스텀 템플릿, 전담 지원, 고급 보안 기능을 제공하며,
            온프레미스 배포와 24/7 지원까지 포함됩니다.
          `,
          features: [
            '무제한 AI 대화',
            '커스텀 템플릿',
            '전담 지원',
            '고급 보안',
            'SSO 연동',
            '온프레미스 배포',
            '24/7 지원'
          ],
          trial_period_days: 30,
          refund_policy: '구독 후 30일 이내 전액 환불 가능',
          billing_terms: '매월 자동 결제되며, 언제든지 취소 가능합니다.'
        }
      };

      const plan = defaultPlans[planId as keyof typeof defaultPlans];
      if (!plan) {
        throw new Error('존재하지 않는 플랜입니다.');
      }

      return { plan };
    }

    const data = await response.json();
    return {
      plan: {
        id: data.id.toString(),
        name: data.name,
        price: data.price,
        interval: data.interval || 'Monthly',
        currency: data.currency || 'KRW',
        description: data.description || '',
        detailed_description: data.detailed_description || '',
        features: data.features || [],
        trial_period_days: data.trial_period_days || 0,
        refund_policy: data.refund_policy || '',
        billing_terms: data.billing_terms || ''
      }
    };
  } catch (error) {
    console.error('Subscription plan retrieval error:', error);
    throw error;
  }
}
