<script lang="ts">
	import { onMount, getContext } from 'svelte';
	import { goto } from '$app/navigation';
	import { toast } from 'svelte-sonner';
	import { WEBUI_NAME, user } from '$lib/stores';
	import { 
		getSubscriptionPlans, 
		getUserSubscription, 
		issueBillingKey, 
		createSubscription,
		cancelSubscription,
		executeSubscriptionPayment 
	} from '$rooibos/apis/payments';
	import Footer from '$rooibos/components/common/Footer.svelte';
	import RefundPolicyModal from '$rooibos/components/payments/RefundPolicyModal.svelte';

	const i18n = getContext('i18n');

	// 사용자 권한 확인
	let isAuthorized = false;

	// 구독 상품 목록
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
	let error: string | null = null;
	let showRefundPolicyModal = false;
	let showCancelConfirmModal = false;
	
	// 현재 사용자의 구독 정보
	let currentSubscription: any = null;
	let currentPlan = '1'; // 기본값 (basic 플랜의 실제 ID)

	// 구독 상품 목록 가져오기
	async function loadSubscriptionPlans() {
		try {
			error = null;
			
			const response = await getSubscriptionPlans();
			if (response && response.plans) {
				subscriptionPlans = response.plans;
			}
		} catch (err) {
			console.error('구독 플랜 로드 실패:', err);
			error = '구독 플랜을 불러오는데 실패했습니다.';
			toast.error(error);
		}
	}

	// 현재 사용자의 구독 정보 가져오기
	async function loadUserSubscription() {
		if (!$user?.id) {
			return;
		}

		try {
			const token = localStorage.getItem('token') || '';
			const response = await getUserSubscription(token, $user.id);
			
			console.log('getUserSubscription API 응답:', response);

			if (response && response.isSubscribed && response.subscription) {
				currentSubscription = response.subscription;
				currentPlan = String(response.subscription.plan_id);
				console.log('구독 정보 설정됨:', {
					currentSubscription,
					currentPlan
				});
			} else {
				currentSubscription = null;
				currentPlan = '1';
				console.log('구독 정보 없음 - 기본값 설정:', {
					currentSubscription,
					currentPlan
				});
			}
		} catch (err) {
			console.error('사용자 구독 정보 로드 실패:', err);
			currentSubscription = null;
			currentPlan = '1';
		}
	}

	// 토스 결제 프로세스 시작
	async function startTossPayment(planId: string) {
		// 사용자 정보 확인
		if (!$user) {
			toast.error('로그인이 필요합니다.');
			goto('/auth');
			return;
		}

		try {
			const plan = subscriptionPlans.find(p => p.id === planId);
			if (!plan) {
				throw new Error('선택한 플랜을 찾을 수 없습니다.');
			}

			// 1. 토스 페이먼츠 초기화
			const tossPayments = (window as any).TossPayments;
			if (!tossPayments) {
				throw new Error('토스 페이먼츠 라이브러리가 로드되지 않았습니다.');
			}

			// 테스트 클라이언트 키 사용
			const clientKey = import.meta.env.VITE_TOSS_CLIENT_KEY || 'test_ck_D5GePWvyJnrK0W0k6q8gLzN97Eoqo56A';
			
			// 클라이언트 키 확인 로그
			console.log('사용 중인 토스 클라이언트 키:', clientKey);
			
			// 토스 페이먼츠 객체 생성
			const toss = tossPayments(clientKey);

			// 고객 키 생성 (Rooibos 방식과 동일)
			const customerKey = `customer_${Date.now()}_${Math.random().toString(36).substring(2, 11)}`;
			
			console.log('토스 카드 빌링키 발급 요청:', {
				clientKey,
				planId,
				planName: plan.name,
				customerKey
			});
			
			// 결제창 초기화 (카드 전용)
			const paymentInstance = toss.payment({
				customerKey: customerKey
			});

			// 성공/실패 URL을 현재 페이지로 설정
			const successUrl = new URL(`${window.location.origin}/payments`);
			successUrl.searchParams.append('result', 'success');
			successUrl.searchParams.append('planId', planId);
			successUrl.searchParams.append('planPrice', plan.price.toString());
			successUrl.searchParams.append('planName', plan.name);
			successUrl.searchParams.append('customerKey', customerKey);
			
			const failUrl = new URL(`${window.location.origin}/payments`);
			failUrl.searchParams.append('result', 'fail');
			
			// 카드 빌링키 발급 요청 (카드만 나옴)
			await paymentInstance.requestBillingAuth({
				method: 'CARD',
				successUrl: successUrl.toString(),
				failUrl: failUrl.toString(),
				customerName: $user.name || $user.email || '사용자',
				customerEmail: $user.email || 'test@example.com'
			});

		} catch (err) {
			console.error('토스 결제 시작 실패:', err);
			toast.error(err instanceof Error ? err.message : '결제 시작에 실패했습니다.');
		}
	}

	// 구독/취소 버튼 클릭 처리
	function handleSubscribe(planId: string) {
		const isPlanCurrent = String(planId) === String(currentPlan);
		const hasActive = hasActiveSubscription();

		console.log('handleSubscribe 호출:', {
			planId,
			currentPlan,
			isPlanCurrent,
			hasActive,
			buttonText: getButtonText(planId)
		});

		if (isPlanCurrent && hasActive) {
			// 현재 플랜이고 활성 구독이 있으면 구독 취소
			console.log('구독 취소 실행');
			handleCancelSubscription();
		} else if (isPlanCurrent && !hasActive) {
			// 현재 플랜이지만 활성 구독이 없는 경우
			toast.info('이미 현재 플랜입니다.');
		} else {
			// 다른 플랜이면 구독 시작 또는 플랜 변경
			console.log('구독/플랜변경 실행');
			startTossPayment(planId);
		}
	}

	// 구독 취소 처리
	async function handleCancelSubscription() {
		if (!currentSubscription) {
			toast.error('취소할 구독이 없습니다.');
			return;
		}

		// 모달 표시
		showCancelConfirmModal = true;
	}

	// 구독 취소 확정 처리
	async function confirmCancelSubscription() {
		showCancelConfirmModal = false;
		
		if (!currentSubscription) {
			return;
		}

		try {
			toast.info('구독을 취소하는 중입니다...');
			
			const token = localStorage.getItem('token') || '';
			await cancelSubscription(token, currentSubscription.id.toString());
			
			toast.success('구독이 성공적으로 취소되었습니다.');
			
			// 구독 정보 강제 초기화 (즉시 반영)
			currentSubscription = null;
			currentPlan = '1';
			
			console.log('구독 취소 후 즉시 상태 초기화:', {
				currentSubscription,
				currentPlan
			});
			
			// 강제 리렌더링 트리거
			forceUpdate();
			
			// 구독 정보 새로고침 (백엔드 동기화)
			await loadUserSubscription();
			
			// 한 번 더 강제 업데이트
			forceUpdate();
		} catch (error) {
			console.error('구독 취소 오류:', error);
			toast.error(`구독 취소에 실패했습니다: ${error instanceof Error ? error.message : '알 수 없는 오류'}`);
		}
	}

	// 구독 취소 취소 처리
	function cancelCancelSubscription() {
		showCancelConfirmModal = false;
	}

	// 환불정책 모달 열기/닫기
	function openRefundPolicyModal() {
		showRefundPolicyModal = true;
	}

	function closeRefundPolicyModal() {
		showRefundPolicyModal = false;
	}

	// 가격 포맷팅
	function formatPrice(price: number, currency: string = 'KRW'): string {
		if (currency === 'KRW') {
			return new Intl.NumberFormat('ko-KR', {
				style: 'currency',
				currency: 'KRW'
			}).format(price);
		}
		return new Intl.NumberFormat('en-US', {
			style: 'currency',
			currency: currency
		}).format(price / 100);
	}



	// 활성 구독 여부 확인
	function hasActiveSubscription(): boolean {
		// currentSubscription이 있으면 구독 중
		return !!currentSubscription;
	}

	// 반응형 버튼 텍스트
	$: getButtonText = (planId: string) => {
		console.log('반응형 getButtonText 호출:', {
			planId,
			currentSubscription: !!currentSubscription,
			currentPlan,
			timestamp: new Date().toISOString()
		});
		
		// 구독이 있으면 현재 플랜인지 상관없이 취소 또는 변경
		if (currentSubscription) {
			const isPlanCurrent = String(planId) === String(currentPlan);
			console.log('구독 있음 - isPlanCurrent:', isPlanCurrent);
			return isPlanCurrent ? '구독 취소' : '플랜 변경';
		}		
		
		// basic 플랜(무료)은 현재 플랜 표시
		if (planId === '1' || planId === 'basic') {
			return '현재 플랜';
		}
		
		// 구독이 없으면 구독하기
		console.log('구독 없음 - 구독하기 반환');
		return '구독하기';
	};

	// 반응형 플랜 버튼 비활성화 여부
	$: isButtonDisabled = (planId: string) => {
		// basic 플랜(무료)만 비활성화
		return (planId === '1' || planId === 'basic') && !currentSubscription;
	};

	// 강제 리렌더링 함수
	function forceUpdate() {
		// 배열 재할당으로 반응성 트리거
		subscriptionPlans = [...subscriptionPlans];
		// 추가적인 상태 업데이트
		currentSubscription = currentSubscription;
		currentPlan = currentPlan;
	}

	// 반응형 버튼 스타일 클래스
	$: getButtonClass = (planId: string) => {
		if (currentSubscription) {
			const isPlanCurrent = String(planId) === String(currentPlan);
			return isPlanCurrent 
				? 'border border-gray-300 hover:bg-gray-50'    // 구독 취소
				: 'bg-orange-600 hover:bg-orange-700'; // 플랜 변경은 주황색
		}
		
		// basic 플랜(무료)은 회색
		if (planId === '1' || planId === 'basic') {
			return 'bg-gray-500 cursor-not-allowed';
		}
		
		return 'bg-blue-600 hover:bg-blue-700'; // 구독 가능한 플랜은 파란색
	};

	// 결제 결과 처리 함수
	async function handlePaymentResult() {
		const urlParams = new URLSearchParams(window.location.search);
		const result = urlParams.get('result');
		
		if (result === 'success') {
			// 성공 처리
			const authKey = urlParams.get('authKey');
			const customerKey = urlParams.get('customerKey');
			const planId = urlParams.get('planId');
			const planName = urlParams.get('planName');
			
			if (authKey && customerKey && planId && $user?.id) {
				try {
					toast.info('구독을 생성하는 중입니다...');
					
					const token = localStorage.getItem('token') || '';
					
					// 1. 빌링키 발급 확인
					const billingData = await issueBillingKey(token, {
						authKey: authKey,
						customerKey: customerKey
					});
					console.log('빌링키 발급 결과:', billingData);

					// 2. 구독 생성
					const subscriptionData = await createSubscription(token, {
						user_id: $user.id,
						plan_id: planId,
						status: 'active',
						billing_key: billingData.billingKey || authKey,
						customer_key: customerKey,
						start_date: new Date().toISOString(),
						next_billing_date: new Date(Date.now() + 30 * 24 * 60 * 60 * 1000).toISOString() // 30일 후
					});
					console.log('구독 생성 결과:', subscriptionData);

					// 3. 첫 결제 실행 (테스트 결제내역에 나타나게 하려면)
					try {
						const plan = subscriptionPlans.find(p => p.id === planId);
						if (plan && plan.price > 0) { // 무료 플랜이 아닌 경우만
							toast.info('첫 결제를 진행하는 중입니다...');
							
							const paymentResult = await executeSubscriptionPayment(token, {
								billingKey: billingData.billingKey,
								customerKey: customerKey,
								amount: plan.price,
								orderId: `sub_${Date.now()}`,
								orderName: `${plan.name} 구독 (월간)`,
								customerEmail: $user.email,
								customerName: $user.name || $user.email
							});
							console.log('첫 결제 결과:', paymentResult);
						}
					} catch (paymentError) {
						console.warn('첫 결제 실패 (구독은 생성됨):', paymentError);
						// 첫 결제 실패해도 구독은 생성되었으므로 계속 진행
					}
					
					toast.success(`${planName} 플랜 구독이 완료되었습니다!`);
					
					// URL에서 파라미터 제거 (깔끔하게)
					window.history.replaceState({}, '', '/payments');
					
					// 구독 정보 강제 설정 (즉시 반영)
					currentSubscription = subscriptionData.subscription || {
						id: subscriptionData.id,
						plan_id: planId,
						plan_name: planName,
						status: 'active',
						next_billing_date: new Date(Date.now() + 30 * 24 * 60 * 60 * 1000).toISOString()
					};
					currentPlan = String(planId);
					
					console.log('구독 생성 후 강제 상태 설정:', {
						currentSubscription,
						currentPlan
					});
					
					// 사용자 구독 정보 새로고침 (백엔드 동기화)
					await loadUserSubscription();
					
					// 강제 업데이트
					forceUpdate();
				} catch (error) {
					console.error('구독 처리 오류:', error);
					toast.error(`구독 처리 중 오류가 발생했습니다: ${error instanceof Error ? error.message : '알 수 없는 오류'}`);
					
					// URL에서 파라미터 제거
					window.history.replaceState({}, '', '/payments');
				}
			}
		} else if (result === 'fail') {
			// 실패 처리
			const message = urlParams.get('message');

			toast.error(`결제가 취소되거나 실패했습니다: ${message || '알 수 없는 오류'}`);

			// URL에서 파라미터 제거
			window.history.replaceState({}, '', '/payments');
		}
	}

	onMount(async () => {
		// 로그인된 사용자만 접근 가능
		if ($user) {
			isAuthorized = true;
			
			// 토스 페이먼츠 V2 Standard SDK 로드 (카드 결제 전용)
			if (typeof window !== 'undefined' && !(window as any).TossPayments) {
				const script = document.createElement('script');
				script.src = 'https://js.tosspayments.com/v2/standard';
				script.async = true;
				document.head.appendChild(script);
				
				// 스크립트 로드 완료를 기다림
				await new Promise((resolve) => {
					script.onload = resolve;
				});
			}
			
			// 구독 플랜과 사용자 구독 정보 병렬로 로드
			await Promise.all([
				loadSubscriptionPlans(),
				loadUserSubscription()
			]);
			
			// 모든 로딩 완료
			isLoading = false;
			
			// 결제 결과 확인 및 처리
			await handlePaymentResult();
		} else {
			// 로그인되지 않은 경우 로그인 페이지로 리다이렉트
			goto('/auth');
		}
	});
</script>

<svelte:head>
	<title>결제 관리 • {$WEBUI_NAME}</title>
	<meta name="description" content="구독 및 결제 관리 페이지" />
</svelte:head>

{#if isAuthorized}
	<div class="flex flex-col w-full h-screen max-h-[100dvh] bg-gray-50 dark:bg-gray-900 overflow-hidden">
		<!-- 뒤로가기 버튼 -->
		<div class="absolute top-4 left-4 z-10">
			<button
				on:click={() => history.back()}
				class="flex items-center justify-center w-10 h-10 text-gray-600 dark:text-gray-300 hover:text-gray-900 dark:hover:text-white transition-colors text-lg font-medium"
			>
				←
			</button>
		</div>

		<!-- 메인 콘텐츠 -->
		<div class="flex-1 overflow-y-auto">
			<div class="bg-gray-50 dark:bg-gray-900">
				<!-- 메인 콘텐츠 -->
				<div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 bg-gray-50 dark:bg-gray-900">
					<!-- 페이지 제목 -->
					<div class="text-center mb-8">
						<h1 class="text-2xl font-bold text-gray-900 dark:text-white mb-2">
							플랜 선택
						</h1>
					</div>

					<!-- 현재 구독 정보 표시 -->
					{#if currentSubscription}
						<div class="mb-8 text-center">
							<div class="inline-flex items-center px-4 py-2 bg-blue-100 dark:bg-blue-900 rounded-lg">
								<svg class="w-5 h-5 text-blue-600 dark:text-blue-400 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
									<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"></path>
								</svg>
								<span class="text-blue-800 dark:text-blue-200 font-medium">
									현재 {currentSubscription.plan_name || currentPlan} 플랜을 사용 중입니다
								</span>
							</div>

						</div>
					{/if}
				
				{#if isLoading}
					<div class="flex justify-center items-center py-12">
						<div class="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600"></div>
						<span class="ml-3 text-gray-600 dark:text-gray-300">플랜 정보를 불러오는 중...</span>
					</div>
				{:else if error}
					<div class="text-center py-12">
						<div class="text-red-500 text-lg mb-4">{error}</div>
						<button
							on:click={loadSubscriptionPlans}
							class="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors"
						>
							다시 시도
						</button>
					</div>
				{:else}
					<!-- 플랜 카드 그리드 -->
					<div class="flex flex-wrap justify-center gap-6">
						{#each subscriptionPlans as plan (plan.id)}
							<!-- 구독 중이면 basic 플랜 숨기기 -->
							{#if !(currentSubscription && (plan.id === '1' || plan.id === 'basic'))}
								<div class="border border-gray-200 dark:border-gray-700 p-6 hover:border-blue-300 dark:hover:border-blue-600 transition-colors w-80 max-w-sm rounded-xl bg-white dark:bg-gray-800 {plan.id === currentPlan ? 'ring-2 ring-blue-500' : ''}">
								<!-- 플랜 헤더 -->
								<div class="text-center mb-4">
									<h3 class="text-lg font-semibold text-gray-900 dark:text-white mb-2">
										{plan.name}
									</h3>
									<div class="flex items-baseline justify-center">
										{#if plan.id === '1' || plan.id === 'basic'}
											<span class="text-2xl font-bold text-green-600 dark:text-green-400">
												무료
											</span>
										{:else}
											<span class="text-2xl font-bold text-gray-900 dark:text-white">
												{formatPrice(plan.price, plan.currency)}
											</span>
											{#if plan.interval}
												<span class="text-gray-500 dark:text-gray-400 ml-1">
													/ 월
												</span>
											{/if}
										{/if}
									</div>
								</div>

								<!-- 구독 버튼 -->
								{#if plan.id !== '1' && plan.id !== 'basic'}
									{#if !isLoading}
										<button
											on:click={() => handleSubscribe(plan.id)}
											disabled={isButtonDisabled(plan.id)}
											class="w-full {getButtonClass(plan.id)} {currentSubscription && String(plan.id) === String(currentPlan) ? 'text-gray-700' : 'text-white'} font-medium py-2 px-4 rounded-lg transition-colors text-sm mb-6"
										>
											{getButtonText(plan.id)}
										</button>
									{:else}
										<div class="w-full bg-gray-300 text-gray-600 font-medium py-2 px-4 rounded-lg text-sm mb-6 text-center">
											로딩 중...
										</div>
									{/if}

								{:else}
									<!-- basic 플랜(ID: 1)은 버튼 없이 텍스트만 표시 -->
									<div class="mb-6 text-center">
										<span class="text-sm text-green-600 font-medium">무료로 이용 가능</span>
									</div>
								{/if}

								<!-- 기능 목록 -->
								<ul class="space-y-2 mb-6">
									{#each plan.features as feature}
										<li class="flex items-center text-sm">
											<svg class="w-4 h-4 text-green-500 mr-2 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
												<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7"></path>
											</svg>
											<span class="text-gray-700 dark:text-gray-300">{feature}</span>
										</li>
									{/each}
								</ul>

								</div>
							{/if}
						{/each}

						<!-- 구독 정보 카드 (구독 중일 때만 표시) -->
						{#if currentSubscription && currentSubscription.next_billing_date}
							<div class="border border-gray-200 dark:border-gray-700 p-6 hover:border-blue-300 dark:hover:border-blue-600 transition-colors w-80 max-w-sm rounded-xl bg-white dark:bg-gray-800">
								<!-- 구독 정보 헤더 -->
								<div class="text-center mb-4">
									<h3 class="text-lg font-semibold text-gray-900 dark:text-white mb-2">
										구독 정보
									</h3>
									<div class="flex items-baseline justify-center">
										<span class="text-2xl font-bold text-blue-600 dark:text-blue-400">
											활성
										</span>
									</div>
								</div>

								<!-- 구독 상세 정보 -->
								<div class="space-y-3 mb-6">
									<div class="flex items-center justify-between text-sm">
										<span class="text-gray-600 dark:text-gray-400">현재 플랜</span>
										<span class="font-medium text-gray-900 dark:text-white">
											{currentSubscription.plan_name || '프리미엄'}
										</span>
									</div>
									<div class="flex items-center justify-between text-sm">
										<span class="text-gray-600 dark:text-gray-400">다음 결제일</span>
										<span class="font-medium text-gray-900 dark:text-white">
											{new Date(currentSubscription.next_billing_date).toLocaleDateString('ko-KR')}
										</span>
									</div>
									<div class="flex items-center justify-between text-sm">
										<span class="text-gray-600 dark:text-gray-400">상태</span>
										<span class="inline-flex items-center px-2 py-1 rounded-full text-xs font-medium bg-green-100 text-green-800 dark:bg-green-900 dark:text-green-200">
											{currentSubscription.status === 'active' ? '활성' : currentSubscription.status}
										</span>
									</div>
								</div>

								<!-- 기능 -->
								<ul class="space-y-2 mb-6">
									<li class="flex items-center text-sm">
										<svg class="w-4 h-4 text-green-500 mr-2 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
											<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7"></path>
										</svg>
										<span class="text-gray-700 dark:text-gray-300">자동 갱신</span>
									</li>
									<li class="flex items-center text-sm">
										<svg class="w-4 h-4 text-green-500 mr-2 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
											<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7"></path>
										</svg>
										<span class="text-gray-700 dark:text-gray-300">언제든지 취소 가능</span>
									</li>
								</ul>
							</div>
						{/if}
					</div>

				{/if}
				</div>
				
			</div>
			
		</div>
		
		<!-- 추가 정보 -->
		<div class="text-center bg-gray-50 dark:bg-gray-900 py-4">
			<div class="rounded-lg p-4">
				<button
					on:click={openRefundPolicyModal}
					class="hover:underline text-sm font-medium"
				>
					환불 정책 보기
				</button>
			</div>
		</div>
		
		<!-- 푸터 -->
		<Footer />
	</div>
{:else}
	<div class="min-h-screen flex items-center justify-center bg-gray-50 dark:bg-gray-900">
		<div class="text-center">
			<div class="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600 mx-auto mb-4"></div>
			<p class="text-gray-600 dark:text-gray-300">로그인 확인 중...</p>
		</div>
	</div>
{/if}

<!-- 환불 정책 모달 -->
{#if showRefundPolicyModal}
	<RefundPolicyModal on:close={closeRefundPolicyModal} />
{/if}

<!-- 구독 취소 확인 모달 -->
{#if showCancelConfirmModal}
	<div class="fixed inset-0 z-50 flex items-center justify-center">
		<!-- 배경 오버레이 -->
		<div class="absolute inset-0 backdrop-blur-sm bg-white/30 dark:bg-gray-900/30" on:click={cancelCancelSubscription}></div>
		
		<!-- 모달 컨텐츠 -->
		<div class="relative bg-white dark:bg-gray-800 rounded-lg shadow-xl max-w-md w-full mx-4 p-6">
			<div class="text-center">
				<!-- 아이콘 -->
				<div class="mx-auto flex items-center justify-center h-12 w-12 rounded-full bg-red-100 dark:bg-red-900/20 mb-4">
					<svg class="h-6 w-6 text-red-600 dark:text-red-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
						<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-2.5L13.732 4c-.77-.833-1.964-.833-2.732 0L3.732 16c-.77.833.192 2.5 1.732 2.5z"></path>
					</svg>
				</div>
				
				<!-- 제목 -->
				<h3 class="text-lg font-medium text-gray-900 dark:text-white mb-2">
					구독 취소
				</h3>
				
				<!-- 설명 -->
				<p class="text-sm text-gray-500 dark:text-gray-400 mb-6">
					정말로 구독을 취소하시겠습니까?<br/>
					취소 후에는 프리미엄 기능을 사용할 수 없습니다.
				</p>
				
				<!-- 버튼들 -->
				<div class="flex space-x-3">
					<button
						on:click={cancelCancelSubscription}
						class="flex-1 bg-gray-100 dark:bg-gray-700 text-gray-900 dark:text-gray-300 hover:bg-gray-200 dark:hover:bg-gray-600 font-medium py-2 px-4 rounded-lg transition-colors"
					>
						취소
					</button>
					<button
						on:click={confirmCancelSubscription}
						class="flex-1 bg-red-600 hover:bg-red-700 text-white font-medium py-2 px-4 rounded-lg transition-colors"
					>
						구독 취소
					</button>
				</div>
			</div>
		</div>
	</div>
{/if}
