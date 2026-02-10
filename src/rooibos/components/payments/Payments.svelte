<script lang="ts">
	import { getContext } from 'svelte';
	import { createEventDispatcher } from 'svelte';
	import { toast } from 'svelte-sonner';
	import { settings, user, config } from '$lib/stores';
	import { onMount } from 'svelte';
	import type { TossPaymentsConfig, PaymentInfo } from '../../stores';
	import { WEBUI_API_BASE_URL } from '$lib/constants';
	import { getUserSubscription, cancelSubscription as apiCancelSubscription, changePlanSubscription } from '../../apis/payments';

	const i18n = getContext('i18n'); // i18n 컨텍스트
	const dispatch = createEventDispatcher();

	// export let saveSettings;

	// 토스페이먼츠 키 (환경 변수에서 가져옴)
	let TOSS_CLIENT_KEY = import.meta.env.VITE_TOSS_CLIENT_KEY || '';
	let TOSS_SECRET_KEY = import.meta.env.VITE_TOSS_SECRET_KEY || '';
	let TOSS_SECURITY_KEY = import.meta.env.VITE_TOSS_SECURITY_KEY || '';

	// 구독 플랜 정보
	let subscriptionPlans: Array<{
		id: string;
		name: string;
		price: number;
		interval?: string;
		currency?: string;
		description: string;
		features: string[];
		trial_period_days?: number;
	}> = [];
	let isLoading = true;

	// 사용자 정보
	let customerName = '';
	let customerEmail = '';
	let selectedPlan: any = null;
	let isSubscribed = false;
	let billingKey = '';
	let tossPayments: any;
	let payment: any;

	// 사용자 구독 정보
	let userSubscription: any = null;
	let activePlanId: string = '';

	// 모달 상태 관리
	let showChangePlanModal = false;
	let showCancelSubscriptionModal = false;
	let modalLoading = false;
	let subscriptionToCancel: any = null;

	// 테스트 토큰 생성 (실제 환경에서는 사용자 토큰 사용)
	const token = 'test_token_' + Date.now();

	// 구독 플랜 정보 가져오기
	async function fetchSubscriptionPlans() {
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
			subscriptionPlans = data.map((plan: any) => ({
				id: plan.id.toString(),
				name: plan.name,
				price: plan.price,
				interval: plan.interval || '월',
				currency: plan.currency || 'KRW',
				description: plan.description || '',
				features: plan.features || [],
				trial_period_days: plan.trial_period_days || 0
			}));

			// 기본 선택 플랜 설정
			selectedPlan = subscriptionPlans[0];
			isLoading = false;
		} catch (error) {
			toast.error('구독 플랜 정보를 가져오는데 실패했습니다: ' + (error instanceof Error ? error.message : String(error)));
			subscriptionPlans = [];
			isLoading = false;
		}
	}

	// 사용자 구독 정보 가져오기
	async function fetchUserSubscription() {
		if (!$user?.id) return;

		try {
			const result = await getUserSubscription(token, $user.id);
			
			if (result.isSubscribed && result.subscription) {
				userSubscription = result.subscription;
				isSubscribed = true;
				activePlanId = userSubscription.plan_id;
				
				// 사용자가 구독 중인 플랜 선택
				if (subscriptionPlans.length > 0 && activePlanId) {
					const activePlan = subscriptionPlans.find(plan => plan.id === activePlanId);
					if (activePlan) {
						selectedPlan = activePlan;
					}
				}
				
				console.log('사용자 구독 정보:', userSubscription);
			} else {
				isSubscribed = false;
				userSubscription = null;
			}
		} catch (error) {
			console.error('사용자 구독 정보 조회 실패:', error);
			isSubscribed = false;
			userSubscription = null;
		}
	}

	// 토스페이먼츠 SDK 로드
	async function loadTossPaymentsSDK() {
		if (typeof window !== 'undefined') {
			// 환경 변수에서 키 값 가져오기
			TOSS_CLIENT_KEY = import.meta.env.VITE_TOSS_CLIENT_KEY || '';

			if (!TOSS_CLIENT_KEY) {
				console.error('Toss Client Key is not set');
				return null;
			}

			const script = document.createElement('script');
			script.src = 'https://js.tosspayments.com/v2/standard';
			script.async = true;
			document.body.appendChild(script);

			return new Promise((resolve) => {
				script.onload = () => {
					if (window.TossPayments) {
						tossPayments = window.TossPayments(TOSS_CLIENT_KEY);
						resolve(tossPayments);
					}
				};
			});
		}
	}

	// 빌링키 발급 요청
	async function requestBillingAuth() {
		if (!customerName || !customerEmail) {
			toast.error('이름과 이메일을 입력해주세요');
			return;
		}

		if (!selectedPlan) {
			toast.error('구독 플랜을 선택해주세요');
			return;
		}

		if (!tossPayments) {
			await loadTossPaymentsSDK();
		}

		// 현재 로그인한 사용자 정보가 있으면 사용
		if ($user && !customerName) {
			customerName = $user.name || '';
		}
		
		if ($user && !customerEmail) {
			customerEmail = $user.email || '';
		}

		const customerKey = generateCustomerKey();

		try {
			// 결제창 초기화
			const paymentInstance = tossPayments.payment({
				customerKey: customerKey
			});

			// 성공 URL에 선택한 플랜 정보 추가
			const successUrl = new URL(`${window.location.origin}/rooibos/billing/success`);
			successUrl.searchParams.append('planId', selectedPlan.id);
			successUrl.searchParams.append('planPrice', selectedPlan.price);
			successUrl.searchParams.append('planName', selectedPlan.name);

			// 빌링키 발급 요청
			await paymentInstance.requestBillingAuth({
				method: 'CARD',
				successUrl: successUrl.toString(),
				failUrl: `${window.location.origin}/rooibos/billing/fail`,
				customerName: customerName,
				customerEmail: customerEmail
			});
		} catch (error) {
			console.error('Billing auth error:', error);
		}
	}

	// 고객 키 생성
	function generateCustomerKey() {
		return `customer_${Date.now()}_${Math.random().toString(36).substring(2, 11)}`;
	}

	// 구독 취소 함수
	async function cancelSubscription() {
		if (!userSubscription || !$user?.id) {
			toast.error('취소할 구독 정보가 없습니다');
			return;
		}

		// 취소 확인 모달 표시
		subscriptionToCancel = userSubscription;
		showCancelSubscriptionModal = true;
	}

	// 구독 취소 확인 처리
	async function confirmCancelSubscription() {
		if (!subscriptionToCancel) {
			closeCancelModal();
			return;
		}

		modalLoading = true;

		try {
			const response = await apiCancelSubscription(token, subscriptionToCancel.id);
			toast.success('구독이 성공적으로 취소되었습니다');
			isSubscribed = false;
			userSubscription = null;
			activePlanId = '';
			
			// 스토어 업데이트
			if ($settings?.payments) {
				const updatedSettings = {
					...$settings,
					payments: {
						...$settings.payments,
						isSubscribed: false
					}
				};
				await settings.set(updatedSettings);
			}
		} catch (error) {
			console.error('구독 취소 실패:', error);
			toast.error('구독 취소에 실패했습니다: ' + (error instanceof Error ? error.message : String(error)));
		} finally {
			modalLoading = false;
			closeCancelModal();
		}
	}

	// 취소 모달 닫기
	function closeCancelModal() {
		showCancelSubscriptionModal = false;
		subscriptionToCancel = null;
	}

	// 모달 닫기
	function closeModal() {
		showChangePlanModal = false;
	}

	// 구독 플랜 변경 함수
	async function changePlan() {
		if (!userSubscription || !$user?.id) {
			toast.error('변경할 구독 정보가 없습니다');
			return;
		}

		if (!selectedPlan) {
			toast.error('변경할 플랜을 선택해주세요');
			return;
		}

		// 이미 같은 플랜을 사용 중인 경우
		if (selectedPlan.id === activePlanId) {
			toast.info('이미 해당 플랜을 사용 중입니다');
			return;
		}

		// 모달 표시
		showChangePlanModal = true;
	}

	// 플랜 변경 확인 처리
	async function confirmChangePlan(applyImmediately: boolean) {
		modalLoading = true;
		
		try {
			const changePlanData = {
				user_id: $user?.id,
				subscription_id: userSubscription.id,
				new_plan_id: selectedPlan.id,
				apply_immediately: applyImmediately
			};

			const response = await changePlanSubscription(token, changePlanData);
			
			if (response.success) {
				toast.success('구독 플랜이 성공적으로 변경되었습니다');
				activePlanId = selectedPlan.id;
				
				// 차액 결제가 발생한 경우 추가 안내
				if (applyImmediately && response.price_difference !== 0) {
					if (response.price_difference > 0) {
						toast.info(`플랜 업그레이드에 따른 차액 ${response.price_difference.toLocaleString()}원이 결제되었습니다`);
					} else {
						toast.info('플랜 다운그레이드에 따른 차액 환불은 관리자 확인 후 처리됩니다');
					}
				}
				
				// 구독 정보 새로고침
				await fetchUserSubscription();
			} else {
				toast.error('플랜 변경 중 오류가 발생했습니다');
			}
		} catch (error) {
			console.error('구독 플랜 변경 실패:', error);
			toast.error('구독 플랜 변경에 실패했습니다: ' + (error instanceof Error ? error.message : String(error)));
		} finally {
			modalLoading = false;
			showChangePlanModal = false;
		}
	}

	// 컴포넌트 마운트 시 설정 로드
	onMount(async () => {
		console.log('Toss Keys:', {
			clientKey: TOSS_CLIENT_KEY,
			secretKey: TOSS_SECRET_KEY ? '***' : 'not set',
			securityKey: TOSS_SECURITY_KEY ? '***' : 'not set'
		});

		// 구독 플랜 정보 가져오기
		await fetchSubscriptionPlans();
		
		// 사용자 구독 정보 가져오기
		await fetchUserSubscription();

		if ($settings?.payments) {
			if (!customerName) customerName = $settings.payments.customerName || '';
			if (!customerEmail) customerEmail = $settings.payments.customerEmail || '';
			if (!isSubscribed) isSubscribed = $settings.payments.isSubscribed || false;
			if (!billingKey) billingKey = $settings.payments.billingKey || '';

					if (!activePlanId && $settings?.payments?.selectedPlanId) {
			const storedPlan = subscriptionPlans.find((plan) => plan.id === $settings.payments?.selectedPlanId);
			if (storedPlan && !selectedPlan) {
				selectedPlan = storedPlan;
			}
		}
		}

		// 로그인한 사용자 정보가 있으면 사용
		if ($user) {
			if (!customerName) customerName = $user.name || '';
			if (!customerEmail) customerEmail = $user.email || '';
		}

		await loadTossPaymentsSDK();
	});
</script>

<div class="p-8 max-w-3xl mx-auto">
	<h1 class="text-2xl font-bold mb-6">구독하기</h1>

	<!-- 1. 정기결제 상품 -->
	<section id="products" class="mb-8">
		<h2 class="text-xl font-semibold mb-4">정기결제 상품</h2>
		
		{#if isLoading}
			<div class="flex justify-center items-center p-10">
				<div class="animate-spin rounded-full h-10 w-10 border-b-2 border-blue-500"></div>
			</div>
		{:else}
			<!-- 사용자 정보 입력 -->
			<div class="mb-6 p-4 border rounded-lg bg-gray-50 dark:bg-gray-800">
				<h3 class="text-lg font-semibold mb-3">결제 정보</h3>
				<div class="grid grid-cols-1 md:grid-cols-2 gap-4">
					<div>
						<label for="customerName" class="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
							이름
						</label>
						<input
							type="text"
							id="customerName"
							bind:value={customerName}
							class="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
							placeholder="이름을 입력하세요"
						/>
					</div>
					<div>
						<label for="customerEmail" class="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
							이메일
						</label>
						<input
							type="email"
							id="customerEmail"
							bind:value={customerEmail}
							class="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
							placeholder="이메일을 입력하세요"
						/>
					</div>
				</div>
			</div>

			<!-- 구독 플랜 -->
			{#each subscriptionPlans as plan}
				<div class="border p-6 rounded-lg mb-4 hover:shadow-md transition-shadow
					{selectedPlan && selectedPlan.id === plan.id
						? 'border-blue-500 bg-blue-50 dark:bg-blue-900/20'
						: 'border-gray-200 dark:border-gray-700'}"
					on:click={() => (selectedPlan = plan)}
					role="button"
					tabindex="0"
					on:keydown={(e) => e.key === 'Enter' && (selectedPlan = plan)}
				>
					<div class="flex justify-between items-start mb-3">
						<div>
							<h3 class="text-xl font-semibold">{plan.name}</h3>
							<p class="text-2xl font-bold text-blue-600 mt-1">₩{plan.price.toLocaleString()} / {plan.interval || '월'}</p>
						</div>
						{#if isSubscribed && activePlanId === plan.id}
							<span class="px-3 py-1 bg-green-100 text-green-800 dark:bg-green-900 dark:text-green-100 rounded-full text-sm font-medium">
								사용 중
							</span>
						{/if}
					</div>
					
					<p class="text-gray-600 dark:text-gray-400 mb-4">{plan.description}</p>
					
					<!-- 기능 목록 -->
					{#if plan.features && plan.features.length > 0}
						<ul class="mb-4 space-y-2">
							{#each plan.features as feature}
								<li class="flex items-start">
									<svg class="h-5 w-5 text-green-500 mr-2 flex-shrink-0 mt-0.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
										<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7"></path>
									</svg>
									<span class="text-sm">{feature}</span>
								</li>
							{/each}
						</ul>
					{/if}

					<!-- 버튼 영역 -->
					<div class="flex gap-2">
						{#if !isSubscribed}
							{#if selectedPlan && selectedPlan.id === plan.id}
								<button
									on:click|stopPropagation={requestBillingAuth}
									class="px-6 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500 transition-colors font-medium"
								>
									구독하기
								</button>
							{/if}
						{:else if activePlanId === plan.id}
							<button
								on:click|stopPropagation={cancelSubscription}
								class="px-6 py-2 bg-red-600 text-white rounded-md hover:bg-red-700 focus:outline-none focus:ring-2 focus:ring-red-500 transition-colors font-medium"
							>
								구독 취소
							</button>
						{:else if selectedPlan && selectedPlan.id === plan.id}
							<button
								on:click|stopPropagation={changePlan}
								class="px-6 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500 transition-colors font-medium"
							>
								플랜 변경
							</button>
						{/if}
					</div>
				</div>
			{/each}
		{/if}
	</section>

	<!-- 2. 환불정책 -->
	<section id="refund-policy" class="mb-8">
		<h2 class="text-xl font-semibold mb-4">환불정책</h2>
		<div class="bg-gray-50 dark:bg-gray-800 p-4 rounded-lg">
			<p class="text-gray-700 dark:text-gray-300 mb-2">
				구독 취소 시 잔여 기간에 대해 일할 계산하여 환불해 드립니다.
			</p>
			<ul class="list-disc list-inside text-sm text-gray-600 dark:text-gray-400 space-y-1">
				<li>환불 신청: 고객센터를 통해 언제든 가능</li>
				<li>환불 처리: 신청일로부터 3-5 영업일 내 처리</li>
				<li>부분 환불: 사용하지 않은 기간에 대해서만 환불</li>
				<li>환불 수수료: 없음 (단, 결제 수수료는 제외)</li>
			</ul>
		</div>
	</section>

	<!-- 3. 상품/서비스 상세 -->
	<section id="details" class="mb-8">
		<h2 class="text-xl font-semibold mb-4">상품/서비스 상세</h2>
		<div class="bg-gray-50 dark:bg-gray-800 p-4 rounded-lg">
			<ul class="list-disc list-inside text-gray-700 dark:text-gray-300 space-y-2">
				<li>첫 제공: 결제일 기준 즉시 서비스 이용 가능</li>
				<li>최대 서비스 기간: 12개월</li>
				<li>단건 결제 최대 금액: ₹99,000</li>
				<li>자동 갱신: 매월 자동으로 결제 진행</li>
				<li>서비스 지원: 24시간 고객 지원</li>
				<li>데이터 보안: 금융권 수준의 보안 시스템 적용</li>
			</ul>
		</div>
	</section>

	<!-- 4. 사업자정보 (Footer) -->
	<footer class="mt-12 pt-6 border-t border-gray-200 dark:border-gray-700 text-sm text-gray-600 dark:text-gray-400">
		<div class="space-y-1">
			<div><strong>상호명:</strong> 주식회사 제이와이티에이아이(JYT AI Inc.)</div>
			<div><strong>대표자명:</strong> 홍길동</div>
			<div><strong>사업자등록번호:</strong> 123-45-67890</div>
			<div><strong>통신판매업 신고번호:</strong> 제2025-서울강남-00001호</div>
			<div><strong>주소:</strong> 서울특별시 강남구 테헤란로 131, 14층 (역삼동, 한국지식재산센터)</div>
			<div><strong>고객센터:</strong> 1544-7772</div>
			<div class="mt-3 pt-3 border-t border-gray-100 dark:border-gray-600">
				<p>&copy; 2025 JYT AI Inc. All rights reserved.</p>
			</div>
		</div>
	</footer>
</div>

<!-- 구독 플랜 취소 확인 모달 -->
{#if showCancelSubscriptionModal}
<div class="fixed inset-0 flex items-center justify-center z-50 p-4">
	<!-- 배경 레이어 - 회색 투명 배경 -->
	<div 
		class="fixed inset-0 bg-gray-500 bg-opacity-30 backdrop-blur-sm" 
		on:click={closeCancelModal}
		aria-hidden="true"
	></div>
	
	<div class="bg-white dark:bg-gray-800 rounded-lg max-w-md w-full p-6 shadow-xl relative z-10">
		<!-- X 닫기 버튼 추가 -->
		<button 
			on:click={closeCancelModal}
			class="absolute top-4 right-4 text-gray-500 hover:text-gray-700 dark:text-gray-400 dark:hover:text-gray-200 focus:outline-none"
			aria-label="닫기"
		>
			<svg xmlns="http://www.w3.org/2000/svg" class="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
				<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" />
			</svg>
		</button>
		
		<h3 class="text-xl font-semibold mb-4 text-gray-900 dark:text-white">구독 취소 확인</h3>
		<div class="p-4 mb-6 bg-yellow-50 dark:bg-yellow-900/20 border border-yellow-200 dark:border-yellow-800 rounded-lg">
			<p class="text-yellow-800 dark:text-yellow-300 text-sm font-medium">
				<svg xmlns="http://www.w3.org/2000/svg" class="h-5 w-5 inline-block mr-2 -mt-1" viewBox="0 0 20 20" fill="currentColor">
					<path fill-rule="evenodd" d="M8.257 3.099c.765-1.36 2.722-1.36 3.486 0l5.58 9.92c.75 1.334-.213 2.98-1.742 2.98H4.42c-1.53 0-2.493-1.646-1.743-2.98l5.58-9.92zM11 13a1 1 0 11-2 0 1 1 0 012 0zm-1-8a1 1 0 00-1 1v3a1 1 0 002 0V6a1 1 0 00-1-1z" clip-rule="evenodd" />
				</svg>
				구독을 취소하시겠습니까?
			</p>
		</div>
		
		<div class="space-y-4">
			<div class="flex justify-between p-3 border rounded-lg bg-gray-50 dark:bg-gray-700 dark:border-gray-600">
				<span class="font-medium">현재 플랜</span>
				<span>{subscriptionToCancel?.plan_name || '-'} (₩{subscriptionToCancel?.plan_price?.toLocaleString() || '0'}/월)</span>
			</div>
		</div>
		
		<div class="mt-6 grid grid-cols-2 gap-4">
			<button
				on:click={confirmCancelSubscription}
				disabled={modalLoading}
				class="px-4 py-2 bg-red-600 text-white rounded-md hover:bg-red-700 focus:outline-none focus:ring-2 focus:ring-red-500 focus:ring-offset-2 disabled:opacity-50 disabled:cursor-not-allowed"
			>
				{#if modalLoading}
					<span class="inline-block w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin mr-2"></span>
				{/if}
				구독 취소
			</button>
			
			<button
				on:click={closeCancelModal}
				disabled={modalLoading}
				class="px-4 py-2 border border-gray-300 text-gray-700 dark:text-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 rounded-md hover:bg-gray-50 dark:hover:bg-gray-600 focus:outline-none focus:ring-2 focus:ring-gray-400 focus:ring-offset-2 disabled:opacity-50 disabled:cursor-not-allowed"
			>
				취소
			</button>
		</div>
	</div>
</div>
{/if}

<!-- 플랜 변경 확인 모달 -->
{#if showChangePlanModal}
<div class="fixed inset-0 flex items-center justify-center z-50 p-4">
	<!-- 배경 레이어 - 회색 투명 배경 (검정색 대신) -->
	<div 
		class="fixed inset-0 bg-gray-500 bg-opacity-30 backdrop-blur-sm" 
		on:click={closeModal}
		aria-hidden="true"
	></div>
	
	<div class="bg-white dark:bg-gray-800 rounded-lg max-w-md w-full p-6 shadow-xl relative z-10">
		<!-- X 닫기 버튼 추가 -->
		<button 
			on:click={closeModal}
			class="absolute top-4 right-4 text-gray-500 hover:text-gray-700 dark:text-gray-400 dark:hover:text-gray-200 focus:outline-none"
			aria-label="닫기"
		>
			<svg xmlns="http://www.w3.org/2000/svg" class="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
				<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" />
			</svg>
		</button>
		
		<h3 class="text-xl font-semibold mb-4 text-gray-900 dark:text-white">플랜 변경 확인</h3>
		<p class="text-gray-700 dark:text-gray-300 mb-6">
			「{userSubscription?.plan_name || '현재 플랜'}」에서「{selectedPlan?.name || '새 플랜'}」으로 변경하시겠습니까?
		</p>
		
		<div class="space-y-4">
			<div class="flex justify-between p-3 border rounded-lg bg-gray-50 dark:bg-gray-700 dark:border-gray-600">
				<span class="font-medium">현재 플랜</span>
				<span>{userSubscription?.plan_name || '-'} (₩{userSubscription?.plan_price?.toLocaleString() || '0'}/월)</span>
			</div>
			<div class="flex justify-between p-3 border rounded-lg bg-blue-50 dark:bg-blue-900/20 border-blue-200 dark:border-blue-800">
				<span class="font-medium">새 플랜</span>
				<span>{selectedPlan?.name || '-'} (₩{selectedPlan?.price?.toLocaleString() || '0'}/월)</span>
			</div>
			
			{#if selectedPlan?.price > userSubscription?.plan_price}
				<div class="p-3 bg-yellow-50 border border-yellow-200 rounded-lg text-sm text-yellow-800 dark:bg-yellow-900/20 dark:border-yellow-800 dark:text-yellow-300">
					<strong>알림:</strong> 플랜 변경 시 가격 차액 ₩{(selectedPlan?.price - userSubscription?.plan_price)?.toLocaleString() || '0'}이 즉시 결제됩니다.
				</div>
			{/if}
		</div>
		
		<div class="mt-6 grid grid-cols-2 gap-4">
			<button
				on:click={() => confirmChangePlan(true)}
				disabled={modalLoading}
				class="px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 disabled:opacity-50 disabled:cursor-not-allowed"
			>
				{#if modalLoading}
					<span class="inline-block w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin mr-2"></span>
				{/if}
				예
			</button>
			
			<button
				on:click={closeModal}
				disabled={modalLoading}
				class="px-4 py-2 border border-gray-300 text-gray-700 dark:text-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 rounded-md hover:bg-gray-50 dark:hover:bg-gray-600 focus:outline-none focus:ring-2 focus:ring-gray-400 focus:ring-offset-2 disabled:opacity-50 disabled:cursor-not-allowed"
			>
				아니오
			</button>
		</div>
	</div>
</div>
{/if}
