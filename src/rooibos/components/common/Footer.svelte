<script lang="ts">
	import { getContext } from 'svelte';
	import { WEBUI_NAME } from '$lib/stores';

	const i18n = getContext('i18n');

	// 사업자 정보
	const businessInfo = {
		companyName: '제이와이티에이아이',
		companyNameEn: 'JYT AI Inc.',
		ceo: '김상백',
		businessNumber: '249-88-02955',
		address: '서울특별시 강남구 테헤란로 503, 1415호(삼성동)',
		phone: '010-8957-2147',
		email: 'support@jytai.com'
	};

	// 현재 연도
	const currentYear = new Date().getFullYear();
</script>

<footer class="bg-white dark:bg-gray-800 border-gray-200 dark:border-gray-700">
	<div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-3">
		<!-- 사업자 정보 -->
		<div class="text-center space-y-2">
			<!-- 사업자 등록 정보 -->
			<div class="text-sm text-gray-500 dark:text-gray-400 space-y-1">
				<div class="flex flex-wrap justify-center gap-x-4 gap-y-1">
					<span>상호명: {businessInfo.companyName}({businessInfo.companyNameEn})</span>
					<span>대표자: {businessInfo.ceo}</span>
					<span>사업자등록번호: {businessInfo.businessNumber}</span>
				</div>
				<div class="flex flex-wrap justify-center gap-x-4 gap-y-1">
					<span>주소: {businessInfo.address}</span>
					<span>연락처: {businessInfo.phone}</span>
					<span>이메일: {businessInfo.email}</span>
				</div>
			</div>
			
		</div>
	</div>
</footer> 