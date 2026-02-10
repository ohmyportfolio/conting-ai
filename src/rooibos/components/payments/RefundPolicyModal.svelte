<script lang="ts">
	import { createEventDispatcher, getContext } from 'svelte';
	import { fade } from 'svelte/transition';
	import { flyAndScale } from '$lib/utils/transitions';
	import { X } from 'lucide-svelte';

	const dispatch = createEventDispatcher<{
		close: void;
	}>();

	const i18n = getContext('i18n');

	function closeModal() {
		dispatch('close');
	}

	// 환불정책 데이터
	const refundPolicy = {
		title: '환불·해지 규정',
		sections: [
			{
				title: '1. 환불 정책 개요',
				content: [
					'JYT AI Inc.는 고객의 권익 보호를 위해 공정하고 투명한 환불 정책을 운영합니다.',
					'본 환불 정책은 전자상거래 등에서의 소비자보호에 관한 법률 및 관련 법령에 따라 제정되었습니다.',
					'구독 서비스의 특성상 일부 제한사항이 있을 수 있으며, 자세한 내용은 아래와 같습니다.'
				]
			},
			{
				title: '2. 환불 가능 기간',
				content: [
					'• Basic Plan: 구독 시작일로부터 7일 이내 전액 환불',
					'• Pro Plan: 구독 시작일로부터 14일 이내 전액 환불',
					'• 무료 체험 기간 중에는 언제든지 취소 가능하며, 요금이 청구되지 않습니다.'
				]
			},
			{
				title: '3. 환불 조건',
				content: [
					'• 서비스를 과도하게 사용하지 않은 경우 (월 한도의 80% 이하 사용)',
					'• 약관 위반이나 부정 사용이 없는 경우',
					'• 환불 요청 시 사용 내역 및 사유를 제출해야 합니다.',
					'• 프로모션이나 할인을 적용받은 경우 실제 결제 금액 기준으로 환불됩니다.'
				]
			},
			{
				title: '4. 환불 절차',
				content: [
					'1. 고객센터(1544-7772) 또는 이메일(support@jytai.com)로 환불 요청',
					'2. 환불 사유 및 관련 정보 제출',
					'3. 환불 승인 여부 검토 (영업일 기준 3일 이내)',
					'4. 승인 시 결제 수단으로 환불 처리 (영업일 기준 5-7일 소요)',
					'5. 환불 완료 알림 발송'
				]
			},
			{
				title: '5. 부분 환불',
				content: [
					'• 월 중간에 해지하는 경우 사용하지 않은 기간에 대해 일할 계산하여 부분 환불',
					'• 연간 구독의 경우 사용하지 않은 개월 수에 대해 월 단위로 환불',
					'• 부분 환불 시 초기 할인 혜택은 재계산되어 차감될 수 있습니다.'
				]
			},
			{
				title: '6. 환불 불가 사항',
				content: [
					'• 환불 가능 기간이 경과한 경우',
					'• 서비스를 과도하게 사용한 경우 (월 한도의 80% 초과)',
					'• 약관 위반으로 인한 계정 정지/해지의 경우',
					'• 고객의 귀책사유로 인한 서비스 이용 불가의 경우',
					'• 무료 크레딧이나 프로모션 혜택을 사용한 경우'
				]
			},
			{
				title: '7. 자동 갱신 및 해지',
				content: [
					'• 구독은 매월/매년 자동으로 갱신됩니다.',
					'• 자동 갱신을 원하지 않는 경우 갱신일 최소 24시간 전에 해지 요청',
					'• 해지 후에도 현재 결제 기간 종료일까지 서비스 이용 가능',
					'• 해지는 계정 설정에서 직접 처리하거나 고객센터를 통해 요청 가능'
				]
			},
			{
				title: '8. 분쟁 해결',
				content: [
					'• 환불 관련 분쟁 발생 시 우선 고객센터를 통한 협의 진행',
					'• 협의가 어려운 경우 소비자분쟁조정위원회 또는 관련 기관에 조정 신청 가능',
					'• 법적 분쟁 시 서울중앙지방법원을 관할 법원으로 합니다.'
				]
			}
		],
		contact: {
			phone: '1544-7772',
			email: 'support@jytai.com',
			hours: '평일 09:00 - 18:00 (주말 및 공휴일 제외)'
		}
	};
</script>

<div
	class="fixed inset-0 z-50 flex items-center justify-center bg-black bg-opacity-50 backdrop-blur-sm"
	transition:fade={{ duration: 200 }}
	on:click={closeModal}
	on:keydown={(e) => e.key === 'Escape' && closeModal()}
	role="dialog"
	aria-modal="true"
	aria-labelledby="refund-policy-title"
>
	<div
		class="relative w-full max-w-4xl max-h-[90vh] mx-4 bg-white dark:bg-gray-800 rounded-xl shadow-2xl overflow-hidden"
		transition:flyAndScale={{ duration: 200 }}
		on:click|stopPropagation
		on:keydown|stopPropagation
	>
		<!-- 헤더 -->
		<div class="sticky top-0 bg-white dark:bg-gray-800 border-b border-gray-200 dark:border-gray-700 px-6 py-4 flex items-center justify-between">
			<div>
				<h2 id="refund-policy-title" class="text-xl font-semibold text-gray-900 dark:text-white">
					{refundPolicy.title}
				</h2>
			</div>
			<button
				on:click={closeModal}
				class="p-2 hover:bg-gray-100 dark:hover:bg-gray-700 rounded-lg transition-colors"
				aria-label="닫기"
			>
				<X class="w-5 h-5 text-gray-500 dark:text-gray-400" />
			</button>
		</div>

		<!-- 내용 -->
		<div class="overflow-y-auto max-h-[calc(90vh-120px)] px-6 py-4">
			<div class="space-y-6">
				{#each refundPolicy.sections as section}
					<div class="border-b border-gray-100 dark:border-gray-700 pb-6 last:border-b-0">
						<h3 class="text-lg font-medium text-gray-900 dark:text-white mb-3">
							{section.title}
						</h3>
						<div class="space-y-2">
							{#each section.content as item}
								<p class="text-gray-700 dark:text-gray-300 leading-relaxed">
									{item}
								</p>
							{/each}
						</div>
					</div>
				{/each}

				<!-- 연락처 정보 -->
				<div class="bg-blue-50 dark:bg-blue-900/20 rounded-lg p-4 border border-blue-200 dark:border-blue-800">
					<h3 class="text-lg font-medium text-blue-900 dark:text-blue-100 mb-3">
						문의 및 지원
					</h3>
					<div class="space-y-2 text-blue-800 dark:text-blue-200">
						<p>
							<strong>전화:</strong> 
							<a href="tel:{refundPolicy.contact.phone}" class="hover:underline">
								{refundPolicy.contact.phone}
							</a>
						</p>
						<p>
							<strong>이메일:</strong> 
							<a href="mailto:{refundPolicy.contact.email}" class="hover:underline">
								{refundPolicy.contact.email}
							</a>
						</p>
						<p>
							<strong>운영시간:</strong> {refundPolicy.contact.hours}
						</p>
					</div>
				</div>

				<!-- 법적 고지 -->
				<div class="bg-gray-50 dark:bg-gray-700/50 rounded-lg p-4 text-sm text-gray-600 dark:text-gray-400">
					<p class="font-medium mb-2">법적 고지</p>
					<p>
						본 환불 정책은 전자상거래 등에서의 소비자보호에 관한 법률, 약관의 규제에 관한 법률 등 관련 법령에 따라 작성되었습니다. 
						법령과 상충하는 내용이 있을 경우 관련 법령이 우선 적용됩니다.
					</p>
				</div>
			</div>
		</div>

		<!-- 푸터 -->
		<div class="sticky bottom-0 bg-white dark:bg-gray-800 border-t border-gray-200 dark:border-gray-700 px-6 py-4">
			<div class="flex justify-end space-x-3">
				<button
					on:click={closeModal}
					class="px-4 py-2 text-gray-700 dark:text-gray-300 bg-gray-100 dark:bg-gray-700 hover:bg-gray-200 dark:hover:bg-gray-600 rounded-lg transition-colors"
				>
					닫기
				</button>
			</div>
		</div>
	</div>
</div> 