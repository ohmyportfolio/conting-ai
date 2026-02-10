<!-- companydetail.svelte -->
<script lang="ts">
	import { MapPin, Briefcase, Microscope, Award, Users, DollarSign, Save } from 'lucide-svelte';
	import { WEBUI_API_BASE_URL } from '$lib/constants';
	import { formatBusinessNumber, formatCorporateNumber } from '../common/helper';
	import { toast } from 'svelte-sonner';
	import { onMount } from 'svelte';

	export let company: any;
	export let financialData: any = null;
	export let isPrivateCompany = false;
	export let entityType = 'COMPANY';

	// 콜렉션 데이터 추가
	let collectionData: any = {
		name: '',
		description: '',
		category: '',
		date: '',
		tags: '',
		memo: ''
	};

	// 편집 가능한 데이터 객체 생성
	interface EditableData {
		representative?: string;
		address?: string;
		cri_company_size?: string;
		phone_number?: string;
		establishment_date?: string;
		employee_count?: number;
		fiscal_month?: number;
		main_bank?: string;
		website?: string;
		email?: string;
		[key: string]: any;
	}

	let editableData: EditableData = {};
	let isSaving = false;

	// 가족 정보 관련 변수
	interface FamilyMember {
		name: string;
		relation: string;
		birth_date: string;
		memo: string;
	}

	let familyMembers: FamilyMember[] = [];
	let years: string[] = [];

	// 가족 구성원 추가 함수
	function addFamilyMember() {
		familyMembers = [...familyMembers, { name: '', relation: '', birth_date: '', memo: '' }];
	}

	// 가족 구성원 삭제 함수
	function removeFamilyMember(index: number) {
		familyMembers = familyMembers.filter((_, i) => i !== index);
	}

	// 컴포넌트 마운트 시 초기화
	onMount(() => {
		// 초기 데이터 설정
		editableData = { ...company };

		// 가족 정보 초기화
		if (company && company.family_info && entityType === 'CUSTOMER') {
			try {
				let parsedFamilyInfo;

				// 가족 정보가 문자열로 저장되어 있을 경우 파싱
				if (typeof company.family_info === 'string') {
					parsedFamilyInfo = JSON.parse(company.family_info);
				} else {
					// 이미 객체인 경우
					parsedFamilyInfo = company.family_info;
				}

				// 가족 정보 배열 추출
				if (parsedFamilyInfo && parsedFamilyInfo.members) {
					familyMembers = Array.isArray(parsedFamilyInfo.members) 
						? parsedFamilyInfo.members 
						: [];
				} else {
					familyMembers = [];
				}
			} catch (error) {
				familyMembers = [];
			}
		} else {
			familyMembers = [];
		}

		// 콜렉션 정보 초기화
		if (company && company.collection && entityType === 'COLLECTION') {
			try {
				let parsedCollection;

				// 콜렉션 정보가 문자열로 저장되어 있을 경우 파싱
				if (typeof company.collection === 'string') {
					parsedCollection = JSON.parse(company.collection);
				} else {
					// 이미 객체인 경우
					parsedCollection = company.collection;
				}

				// 콜렉션 데이터 설정
				if (parsedCollection) {
					collectionData = {
						name: parsedCollection.name || '',
						description: parsedCollection.description || '',
						category: parsedCollection.category || '',
						date: parsedCollection.date || '',
						tags: parsedCollection.tags || '',
						memo: parsedCollection.memo || ''
					};
				}
			} catch (error) {
				console.error('콜렉션 정보 파싱 오류:', error);
			}
		}
	});

	// 데이터 저장 함수
	export async function saveData() {
		isSaving = true;

		try {
			// 날짜 형식 처리
			let processedData = { ...editableData };

			// 설립일 데이터가 있고 하이픈이 포함된 형식이면 숫자만 있는 형식으로 변환
			if (processedData.establishment_date && processedData.establishment_date.includes('-')) {
				// YYYY-MM-DD 형식에서 하이픈 제거
				processedData.establishment_date = processedData.establishment_date.replace(/-/g, '');
			}

			// CUSTOMER 타입인 경우 가족 정보 추가
			if (entityType === 'CUSTOMER' && familyMembers.length > 0) {
				// 빈 값이 아닌 가족 정보만 필터링
				const validFamilyMembers = familyMembers.filter(member => 
					member.name.trim() !== '' || 
					member.relation.trim() !== '' || 
					member.birth_date.trim() !== '' || 
					member.memo.trim() !== ''
				);
				
				if (validFamilyMembers.length > 0) {
					// company_data에 family_info 직접 추가
					processedData.family_info = validFamilyMembers;
				}
			}

			// CUSTOMER 타입인 경우 representative가 변경되면 company_name도 함께 업데이트
			if (entityType === 'CUSTOMER' && processedData.representative) {
				processedData.company_name = processedData.representative;
			}

			// 사업자 등록 번호와 법인등록번호는 수정하지 않음
			const companyData = {
				...processedData,
				business_registration_number: company.business_registration_number,
				corporate_number: company.corporate_number,
				smtp_id: company.master_id || company.smtp_id || '' // smtp_id 필드 추가
			};

			// 사용자 ID 가져오기
			const userStr = localStorage.getItem('user');
			let userId = null;
			try {
				const currentUser = JSON.parse(userStr || '{}');
				userId = currentUser?.id;
			} catch(e) {
				console.error('사용자 정보 파싱 오류:', e);
			}

			if (!userId) {
				userId = company.bookmark_user_id || 'temp-user-id';
			}

			// 요청 페이로드 구성
			const requestPayload: any = {
				company_data: companyData,
				business_registration_number: company.business_registration_number,
				entity_type: entityType || 'COMPANY',
				user_id: userId
			};

			// COLLECTION 타입인 경우 콜렉션 정보 추가
			if (entityType === 'COLLECTION') {
				requestPayload.collection = collectionData;
			}

			// API 호출 로직
			const response = await fetch(`${WEBUI_API_BASE_URL}/rooibos/mycompanies/company/update`, {
				method: 'PUT',
				headers: {
					'Content-Type': 'application/json',
					'Authorization': `Bearer ${localStorage.token}`
				},
				body: JSON.stringify(requestPayload)
			});

			const result = await response.json();

			if (!result.success) {
				throw new Error(result.message || '저장 실패');
			}

			company = { ...companyData };
			editableData = { ...companyData };
		} catch (error: any) {
			toast.error('저장 중 오류가 발생했습니다: ' + (error.message || '알 수 없는 오류'));
		} finally {
			isSaving = false;
		}
	}

	const hasBasicInfo = (c: any) =>
		c.business_registration_number ||
		c.corporate_number ||
		c.representative ||
		c.address ||
		c.cri_company_size ||
		c.phone_number ||
		c.establishment_date ||
		c.employee_count ||
		c.fiscal_month ||
		c.main_bank ||
		c.website ||
		c.email;

	const hasIndustryInfo = (c: any) => c.industry || c.main_product;

	const hasLabInfo = (c: any) => c.research_info;

	const hasCertificationInfo = (c: any) => c.sme_type;

	const hasVentureInfo = (c: any) => c.venture_confirmation_type || c.venture_valid_from;

	const hasShareholderInfo = (c: any) =>
		c.is_family_shareholder === 'Y' || c.is_non_family_shareholder === 'Y';

	function formatDate(dateStr: any) {
		if (!dateStr) return '';
		// 숫자만 있는 형식(YYYYMMDD)을 YYYY-MM-DD 형식으로 변환
		return String(dateStr).replace(/(\d{4})(\d{2})(\d{2})/, '$1-$2-$3');
	}

	// HTML date input 형식(YYYY-MM-DD)으로 변환하는 함수
	function formatDateForInput(dateStr: string | number | null | undefined) {
		if (!dateStr) return '';

		// 이미 하이픈이 포함된 형식이면 그대로 반환
		if (String(dateStr).includes('-')) {
			return dateStr;
		}

		// 숫자만 있는 형식(YYYYMMDD)을 YYYY-MM-DD 형식으로 변환
		const formatted = String(dateStr).replace(/(\d{4})(\d{2})(\d{2})/, '$1-$2-$3');
		return formatted;
	}

	$: years =
		financialData && Array.isArray(financialData)
			? [...new Set(financialData.map((d: any) => String(d.year)))].sort().reverse()
			: [];

	// onMount 훅을 사용하여 초기화
	onMount(() => {
		// 초기 데이터 설정
		if (company) {
			// 날짜 형식 변환 처리
			const formattedCompany = { ...company };

			// 설립일 데이터가 있으면 HTML date input 형식으로 변환
			if (formattedCompany.establishment_date) {
				formattedCompany.establishment_date = formatDateForInput(formattedCompany.establishment_date);
			}
			
			editableData = formattedCompany;

			const idToUse = isPrivateCompany
				? (company.smtp_id || company.master_id || company.business_registration_number)
				: (company.master_id || company.business_registration_number);

			if (idToUse) {
				fetchFinancialData(idToUse);
			} else {
				console.warn('재무 데이터를 가져올 ID가 없습니다.');
			}
			
		}
	});

	// 이미 로드 중인지 확인하기 위한 플래그
	let isLoadingFinancialData = false;

	async function fetchFinancialData(master_id: string) {
		// 이미 로드 중이면 중복 호출 방지
		if (isLoadingFinancialData) return;

		isLoadingFinancialData = true;

		// PRIVATE- 또는 SMTP- 접두사 제거
		let cleanMasterId = master_id;
		if (typeof master_id === 'string') {
			// PRIVATE- 접두사 처리
			if (master_id.includes('PRIVATE-')) {
				// PRIVATE- 접두사와 그 뒤에 있을 수 있는 타임스탬프 제거
				const parts = master_id.split('_');
				if (parts.length > 1) {
					cleanMasterId = parts[parts.length - 1]; // 마지막 부분(실제 사업자번호)만 사용
				} else {
					// PRIVATE- 접두사만 제거
					cleanMasterId = master_id.replace('PRIVATE-', '');
				}
			}
			// SMTP- 접두사 처리
			else if (master_id.includes('SMTP-')) {
				cleanMasterId = master_id.replace('SMTP-', '');
			}
		}

		try {
			const financialResponse = await fetch(
				`${WEBUI_API_BASE_URL}/rooibos/corpsearch/${cleanMasterId}/financialData`,
				{
					method: 'GET',
					headers: {
						Accept: 'application/json',
						'Content-Type': 'application/json',
						authorization: `Bearer ${localStorage.token}`
					}
				}
			);

			if (!financialResponse.ok) {
				throw new Error(`API 응답 오류: ${financialResponse.status}`);
			}

			const data = await financialResponse.json();

			if (data && data.financial_data) {
				// 데이터 설정
				financialData = data.financial_data;

				// years 변수 업데이트 - 타입 명시적 변환
				const yearSet = new Set<string>();
				financialData.forEach((d: any) => {
					if (d.year) yearSet.add(String(d.year));
				});
				years = Array.from(yearSet).sort().reverse();

			} else {
				financialData = [];
				years = [];
			}
		} catch (error) {
			financialData = [];
			years = [];
		} finally {
			isLoadingFinancialData = false;
		}
	}
</script>

<div class="company-info-wrapper active flex flex-col w-full overflow-hidden">
	<div class="flex-1 px-4 pb-16">
		{#if isPrivateCompany}
			<!-- 저장 버튼 제거 -->
		{/if}
		<div class="space-y-6 mt-2">
			{#if entityType === 'COLLECTION'}
				<!-- 콜렉션 정보 표시 -->
				<div id="collection-info" class="space-y-2 border-gray-100 pb-4 text-gray-900 dark:text-gray-500">
					<h3 class="text-sm font-semibold text-gray-400 flex items-center gap-2">
						<MapPin size={16} class="text-blue-500" />
						콜렉션 정보
					</h3>
					<div class="space-y-1">
						{#if isPrivateCompany}
							<!-- 편집 가능한 입력 필드 -->
							<div class="grid grid-cols-2 gap-3 p-3">
								<div class="space-y-1 col-span-2">
									<label class="block text-sm font-medium text-gray-700 dark:text-gray-300">콜렉션 이름</label>
									<input
										type="text"
										bind:value={collectionData.name}
										class="w-full px-3 py-1.5 border-b border-gray-300 focus:outline-none focus:ring-0 focus:border-b-blue-500"
									/>
								</div>
								
								<div class="space-y-1 col-span-2">
									<label class="block text-sm font-medium text-gray-700 dark:text-gray-300">설명/개요</label>
									<textarea
										bind:value={collectionData.description}
										class="w-full px-3 py-1.5 border-b border-gray-300 focus:outline-none focus:ring-0 focus:border-b-blue-500"
										rows="2"
									></textarea>
								</div>
								
								<div class="space-y-1">
									<label class="block text-sm font-medium text-gray-700 dark:text-gray-300">카테고리</label>
									<input
										type="text"
										bind:value={collectionData.category}
										class="w-full px-3 py-1.5 border-b border-gray-300 focus:outline-none focus:ring-0 focus:border-b-blue-500"
									/>
								</div>
								
								<div class="space-y-1">
									<label class="block text-sm font-medium text-gray-700 dark:text-gray-300">날짜</label>
									<input
										type="date"
										bind:value={collectionData.date}
										class="w-full px-3 py-1.5 border-b border-gray-300 focus:outline-none focus:ring-0 focus:border-b-blue-500"
									/>
								</div>
								
								<div class="space-y-1 col-span-2">
									<label class="block text-sm font-medium text-gray-700 dark:text-gray-300">태그 (쉼표로 구분)</label>
									<input
										type="text"
										bind:value={collectionData.tags}
										class="w-full px-3 py-1.5 border-b border-gray-300 focus:outline-none focus:ring-0 focus:border-b-blue-500"
										placeholder="예: 문서, 계약서, 중요"
									/>
								</div>
								
								<div class="space-y-1 col-span-2">
									<label class="block text-sm font-medium text-gray-700 dark:text-gray-300">메모/추가 정보</label>
									<textarea
										bind:value={collectionData.memo}
										class="w-full px-3 py-1.5 border-b border-gray-300 focus:outline-none focus:ring-0 focus:border-b-blue-500"
										rows="3"
									></textarea>
								</div>
							</div>
						{:else}
							<!-- 읽기 전용 표시 -->
							{#if collectionData.name}
								<p class="text-sm flex items-center justify-between">
									<span>콜렉션 이름</span>
									<span>{collectionData.name}</span>
								</p>
							{/if}
							{#if collectionData.description}
								<p class="text-sm flex items-center justify-between">
									<span>설명/개요</span>
									<span>{collectionData.description}</span>
								</p>
							{/if}
							{#if collectionData.category}
								<p class="text-sm flex items-center justify-between">
									<span>카테고리</span>
									<span>{collectionData.category}</span>
								</p>
							{/if}
							{#if collectionData.date}
								<p class="text-sm flex items-center justify-between">
									<span>날짜</span>
									<span>{collectionData.date}</span>
								</p>
							{/if}
							{#if collectionData.tags}
								<p class="text-sm flex items-center justify-between">
									<span>태그</span>
									<span>{collectionData.tags}</span>
								</p>
							{/if}
							{#if collectionData.memo}
								<p class="text-sm flex items-center justify-between">
									<span>메모/추가 정보</span>
									<span>{collectionData.memo}</span>
								</p>
							{/if}
						{/if}
					</div>
				</div>
			{:else}
				<!-- 기본 정보 표시 -->
				<div id="basic" class="space-y-2 border-gray-100 pb-4 text-gray-900 dark:text-gray-500">
					<h3 class="text-sm font-semibold text-gray-400 flex items-center gap-2">
						<MapPin size={16} class="text-blue-500" />
						기본 정보
					</h3>
					<div class="space-y-1">
						{#if isPrivateCompany}
							<!-- 편집 가능한 입력 필드 -->
							<div class="grid grid-cols-1 sm:grid-cols-2 gap-3 p-3">
								{#if entityType === 'COMPANY' && company.business_registration_number && company.corporate_number}
									<div class="space-y-1">
										<label class="block text-sm font-medium text-gray-700 dark:text-gray-300">사업자 등록 번호</label>
										<p class="px-3 py-1.5">{formatBusinessNumber(company.business_registration_number)}</p>
									</div>
									<div class="space-y-1">
										<label class="block text-sm font-medium text-gray-700 dark:text-gray-300">법인등록번호</label>
										<p class="px-3 py-1.5">{formatCorporateNumber(company.corporate_number)}</p>
									</div>
								{:else}
									{#if company.business_registration_number && (entityType !== 'CUSTOMER')}
										<div class="space-y-1">
											<label class="block text-sm font-medium text-gray-700 dark:text-gray-300">사업자 등록 번호</label>
											<p class="px-3 py-1.5">{formatBusinessNumber(company.business_registration_number)}</p>
										</div>
									{/if}
									{#if company.corporate_number}
										<div class="space-y-1">
											<label class="block text-sm font-medium text-gray-700 dark:text-gray-300">법인등록번호</label>
											<p class="px-3 py-1.5">{formatCorporateNumber(company.corporate_number)}</p>
										</div>
									{/if}
								{/if}
								
								{#if entityType === 'COMPANY'}
									<div class="space-y-1">
										<label class="block text-sm font-medium text-gray-700 dark:text-gray-300">대표이사</label>
										<input
											type="text"
											bind:value={editableData.representative}
											class="w-full px-3 py-1.5 border-b border-gray-300 focus:outline-none focus:ring-0 focus:border-b-blue-500"
										/>
									</div>
									<div class="space-y-1">
										<label class="block text-sm font-medium text-gray-700 dark:text-gray-300">설립일</label>
										<input
											type="date"
											bind:value={editableData.establishment_date}
											class="w-full px-3 py-1.5 border-b border-gray-300 focus:outline-none focus:ring-0 focus:border-b-blue-500"
										/>
										{#if company.establishment_date && !editableData.establishment_date}
											<p class="text-xs text-red-500 mt-1">원본 데이터: {formatDate(company.establishment_date)}</p>
										{/if}
									</div>
									<div class="space-y-1 col-span-1 sm:col-span-2">
										<label class="block text-sm font-medium text-gray-700 dark:text-gray-300">주소</label>
										<input
											type="text"
											bind:value={editableData.address}
											class="w-full px-3 py-1.5 border-b border-gray-300 focus:outline-none focus:ring-0 focus:border-b-blue-500"
										/>
									</div>
									<div class="space-y-1">
										<label class="block text-sm font-medium text-gray-700 dark:text-gray-300">전화번호</label>
										<input
											type="text"
											bind:value={editableData.phone_number}
											class="w-full px-3 py-1.5 border-b border-gray-300 focus:outline-none focus:ring-0 focus:border-b-blue-500"
										/>
									</div>
									<div class="space-y-1">
										<label class="block text-sm font-medium text-gray-700 dark:text-gray-300">이메일</label>
										<input
											type="email"
											bind:value={editableData.email}
											class="w-full px-3 py-1.5 border-b border-gray-300 focus:outline-none focus:ring-0 focus:border-b-blue-500"
										/>
									</div>
									<div class="space-y-1">
										<label class="block text-sm font-medium text-gray-700 dark:text-gray-300">임직원 수</label>
										<input
											type="number"
											bind:value={editableData.employee_count}
											class="w-full px-3 py-1.5 border-b border-gray-300 focus:outline-none focus:ring-0 focus:border-b-blue-500"
										/>
									</div>
									<div class="space-y-1">
										<label class="block text-sm font-medium text-gray-700 dark:text-gray-300">웹사이트</label>
										<input
											type="text"
											bind:value={editableData.website}
											class="w-full px-3 py-1.5 border-b border-gray-300 focus:outline-none focus:ring-0 focus:border-b-blue-500"
										/>
									</div>
								{:else}
									{#if company.representative}
										<div class="space-y-1">
											<label class="block text-sm font-medium text-gray-700 dark:text-gray-300">{entityType === 'CUSTOMER' ? '성명' : '대표이사'}</label>
											<input
												type="text"
												bind:value={editableData.representative}
												class="w-full px-3 py-1.5 border-b border-gray-300 focus:outline-none focus:ring-0 focus:border-b-blue-500"
											/>
										</div>
									{/if}
									{#if company.address}
										<div class="space-y-1">
											<label class="block text-sm font-medium text-gray-700 dark:text-gray-300">주소</label>
											<input
												type="text"
												bind:value={editableData.address}
												class="w-full px-3 py-1.5 border-b border-gray-300 focus:outline-none focus:ring-0 focus:border-b-blue-500"
											/>
										</div>
									{/if}
									{#if company.cri_company_size}
										<div class="space-y-1">
											<label class="block text-sm font-medium text-gray-700 dark:text-gray-300">기업규모</label>
											<input
												type="text"
												bind:value={editableData.cri_company_size}
												class="w-full px-3 py-1.5 border-b border-gray-300 focus:outline-none focus:ring-0 focus:border-b-blue-500"
											/>
										</div>
									{/if}
									{#if company.phone_number}
										<div class="space-y-1">
											<label class="block text-sm font-medium text-gray-700 dark:text-gray-300">전화번호</label>
											<input
												type="text"
												bind:value={editableData.phone_number}
												class="w-full px-3 py-1.5 border-b border-gray-300 focus:outline-none focus:ring-0 focus:border-b-blue-500"
											/>
										</div>
									{/if}
									{#if company.establishment_date}
										<div class="space-y-1">
											<label class="block text-sm font-medium text-gray-700 dark:text-gray-300">설립일</label>
											<input
												type="date"
												bind:value={editableData.establishment_date}
												class="w-full px-3 py-1.5 border-b border-gray-300 focus:outline-none focus:ring-0 focus:border-b-blue-500"
											/>
											{#if company.establishment_date && !editableData.establishment_date}
												<p class="text-xs text-red-500 mt-1">원본 데이터: {formatDate(company.establishment_date)}</p>
											{/if}
										</div>
									{/if}
									{#if company.employee_count}
										<div class="space-y-1">
											<label class="block text-sm font-medium text-gray-700 dark:text-gray-300">임직원 수</label>
											<input
												type="number"
												bind:value={editableData.employee_count}
												class="w-full px-3 py-1.5 border-b border-gray-300 focus:outline-none focus:ring-0 focus:border-b-blue-500"
											/>
										</div>
									{/if}
									{#if company.fiscal_month}
										<div class="space-y-1">
											<label class="block text-sm font-medium text-gray-700 dark:text-gray-300">결산월</label>
											<input
												type="number"
												bind:value={editableData.fiscal_month}
												class="w-full px-3 py-1.5 border-b border-gray-300 focus:outline-none focus:ring-0 focus:border-b-blue-500"
											/>
										</div>
									{/if}
									{#if company.main_bank}
										<div class="space-y-1">
											<label class="block text-sm font-medium text-gray-700 dark:text-gray-300">주거래은행</label>
											<input
												type="text"
												bind:value={editableData.main_bank}
												class="w-full px-3 py-1.5 border-b border-gray-300 focus:outline-none focus:ring-0 focus:border-b-blue-500"
											/>
										</div>
									{/if}
									{#if company.website}
										<div class="space-y-1">
											<label class="block text-sm font-medium text-gray-700 dark:text-gray-300">웹사이트</label>
											<input
												type="text"
												bind:value={editableData.website}
												class="w-full px-3 py-1.5 border-b border-gray-300 focus:outline-none focus:ring-0 focus:border-b-blue-500"
											/>
										</div>
									{/if}
									{#if entityType === 'CUSTOMER' && company.email}
										<div class="space-y-1">
											<label class="block text-sm font-medium text-gray-700 dark:text-gray-300">이메일</label>
											<input
												type="email"
												bind:value={editableData.email}
												class="w-full px-3 py-1.5 border-b border-gray-300 focus:outline-none focus:ring-0 focus:border-b-blue-500"
											/>
										</div>
									{/if}
								{/if}
							</div>
							
							{#if entityType === 'CUSTOMER' && isPrivateCompany}
								<!-- 가족 정보 입력 (편집 모드) -->
								<div class="mt-4 border-t border-gray-100 pt-4">
									<div class="flex justify-between items-center mb-2">
										<h4 class="text-sm font-medium text-gray-700 dark:text-gray-300">가족 정보</h4>
										<button
											type="button"
											class="flex items-center gap-1 text-xs text-blue-500 hover:text-blue-600"
											on:click={addFamilyMember}
										>
											<span class="text-blue-500">+</span>
											가족 추가
										</button>
									</div>
									{#each familyMembers as member, index}
										<div class="mb-4 pb-4 {index < familyMembers.length - 1 ? 'border-b border-gray-100' : ''} relative border border-gray-100 rounded-md p-4">
											<div class="absolute top-2 right-2">
												<button
													type="button"
													class="text-xs text-red-500 hover:text-red-600"
													on:click={() => removeFamilyMember(index)}
												>
													삭제
												</button>
											</div>
											<div class="grid grid-cols-1 sm:grid-cols-2 gap-3 mt-4">
												<div class="space-y-1">
													<label class="block text-xs font-medium text-gray-700 dark:text-gray-300">이름</label>
													<input
														type="text"
														bind:value={member.name}
														class="w-full px-3 py-1.5 border-b border-gray-300 focus:outline-none focus:ring-0 focus:border-b-blue-500"
													/>
												</div>
												<div class="space-y-1">
													<label class="block text-xs font-medium text-gray-700 dark:text-gray-300">관계</label>
													<input
														type="text" 
														bind:value={member.relation}
														class="w-full px-3 py-1.5 border-b border-gray-300 focus:outline-none focus:ring-0 focus:border-b-blue-500"
													/>
												</div>
												<div class="space-y-1">
													<label class="block text-xs font-medium text-gray-700 dark:text-gray-300">생년월일</label>
													<input
														type="date"
														bind:value={member.birth_date}
														class="w-full px-3 py-1.5 border-b border-gray-300 focus:outline-none focus:ring-0 focus:border-b-blue-500"
													/>
												</div>
												<div class="space-y-1">
													<label class="block text-xs font-medium text-gray-700 dark:text-gray-300">메모</label>
													<input
														type="text"
														bind:value={member.memo}
														class="w-full px-3 py-1.5 border-b border-gray-300 focus:outline-none focus:ring-0 focus:border-b-blue-500"
													/>
												</div>
											</div>
										</div>
									{/each}
									{#if familyMembers.length === 0}
										<p class="text-sm text-gray-500 mt-2">가족 정보가 없습니다. 추가 버튼을 클릭하여 가족을 추가해주세요.</p>
									{/if}
								</div>
							{/if}
						{:else}
							<!-- 읽기 전용 표시 -->
							{#if entityType === 'COMPANY' && company.business_registration_number && company.corporate_number}
								<p class="text-sm flex flex-wrap items-center justify-between mx-4 my-2">
									<span>사업자 등록 번호 : {formatBusinessNumber(company.business_registration_number)}</span>
									<span>법인등록번호 : {formatCorporateNumber(company.corporate_number)}</span>
								</p>
							{:else}
								{#if company.business_registration_number && (entityType !== 'CUSTOMER')}
									<p class="text-sm flex items-center justify-between">
										<span>사업자 등록 번호</span>
										<span>{formatBusinessNumber(company.business_registration_number)}</span>
									</p>
								{/if}
								{#if company.corporate_number}
									<p class="text-sm flex items-center justify-between">
										<span>법인등록번호</span>
										<span>{formatCorporateNumber(company.corporate_number)}</span>
									</p>
								{/if}
							{/if}
							{#if company.representative}
								<p class="text-sm flex items-center justify-between">
									<span>{entityType === 'CUSTOMER' ? '성명' : '대표이사'}</span>
									<span>
										{company.representative}
										{company.birth_year ? `(${company.birth_year})` : ''}
									</span>
								</p>
							{/if}
							{#if company.address}
								<p class="text-sm flex items-center justify-between">
									<span>주소</span>
									<span>{company.address}</span>
								</p>
							{/if}
							{#if company.cri_company_size}
								<p class="text-sm flex items-center justify-between">
									<span>기업규모</span>
									<span>{company.cri_company_size}</span>
								</p>
							{/if}
							{#if company.phone_number}
								<p class="text-sm flex items-center justify-between">
									<span>전화번호</span>
									<span>{company.phone_number}</span>
								</p>
							{/if}
							{#if company.establishment_date}
								<p class="text-sm flex items-center justify-between">
									<span>설립일</span>
									<span>{formatDate(company.establishment_date)}</span>
								</p>
							{/if}
							{#if company.employee_count}
								<p class="text-sm flex items-center justify-between">
									<span>임직원 수</span>
									<span>{company.employee_count}명</span>
								</p>
							{/if}
							{#if company.fiscal_month}
								<p class="text-sm flex items-center justify-between">
									<span>결산월</span>
									<span>{company.fiscal_month}월</span>
								</p>
							{/if}
							{#if company.main_bank}
								<p class="text-sm flex items-center justify-between">
									<span>주거래은행</span>
									<span>{company.main_bank}</span>
								</p>
							{/if}
							{#if company.website}
								<p class="text-sm flex items-center justify-between">
									<span>웹사이트</span>
									<a
										href={company.website.startsWith('http')
											? company.website
											: `https://${company.website}`}
										target="_blank"
										rel="noopener noreferrer"
										class="text-blue-500 underline"
									>
										{company.website.startsWith('http')
											? company.website
											: `https://${company.website}`}
									</a>
								</p>
							{/if}
							{#if company.email && entityType === 'CUSTOMER'}
								<p class="text-sm flex items-center justify-between">
									<span>이메일</span>
									<span>{company.email}</span>
								</p>
							{/if}

							<!-- 가족 정보 표시 (읽기 전용) -->
							{#if entityType === 'CUSTOMER' && familyMembers.length > 0}
								<div class="mt-3 border-t border-gray-100 pt-3">
									<h4 class="text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">가족 정보</h4>
									{#each familyMembers as member, index}
										<div class="mb-2 pb-2 {index < familyMembers.length - 1 ? 'border-b border-gray-100' : ''}">
											<p class="text-sm flex items-center justify-between">
												<span>이름</span>
												<span>{member.name || '-'}</span>
											</p>
											<p class="text-sm flex items-center justify-between">
												<span>관계</span>
												<span>{member.relation || '-'}</span>
											</p>
											{#if member.birth_date}
												<p class="text-sm flex items-center justify-between">
													<span>생년월일</span>
													<span>{member.birth_date}</span>
												</p>
											{/if}
											{#if member.memo}
												<p class="text-sm flex items-center justify-between">
													<span>메모</span>
													<span>{member.memo}</span>
												</p>
											{/if}
										</div>
									{/each}
								</div>
							{/if}
						{/if}
					</div>
				</div>
			{/if}

			{#if hasIndustryInfo(company)}
				<div
					id="industry"
					class="space-y-2 border-gray-100 text-gray-900 dark:text-gray-400"
				>
					<h3 class="text-sm font-semibold text-gray-400 flex items-center gap-2">
						<Briefcase size={16} class="text-blue-500" />
						업종 정보
					</h3>
					<div class="space-y-1">
						{#if isPrivateCompany && entityType === 'COMPANY'}
							<!-- 편집 가능한 입력 필드 -->
							<div class="grid grid-cols-1 gap-3 p-3">
								{#if company.industry}
									<div class="space-y-1">
										<label class="block text-sm font-medium text-gray-700 dark:text-gray-300">업종</label>
										<input
											type="text"
											bind:value={editableData.industry}
											class="w-full px-3 py-1.5 border-b border-gray-300 focus:outline-none focus:ring-0 focus:border-b-blue-500"
										/>
									</div>
								{/if}
								{#if company.main_product}
									<div class="space-y-1">
										<label class="block text-sm font-medium text-gray-700 dark:text-gray-300">주요상품</label>
										<input
											type="text"
											bind:value={editableData.main_product}
											class="w-full px-3 py-1.5 border-b border-gray-300 focus:outline-none focus:ring-0 focus:border-b-blue-500"
										/>
									</div>
								{/if}
							</div>
						{:else}
							<!-- 읽기 전용 표시 -->
							{#if company.industry}
								<p class="text-sm flex items-center justify-between">
									<span>업종</span>
									<span>{company.industry}</span>
								</p>
							{/if}
							{#if company.main_product}
								<p class="text-sm flex items-center justify-between">
									<span>주요상품</span>
									<span>{company.main_product}</span>
								</p>
							{/if}
						{/if}
					</div>
				</div>
			{/if}

			{#if hasLabInfo(company)}
				<div
					id="lab"
					class="space-y-2 border-t border-gray-100 pt-6 text-gray-900 dark:text-gray-400"
				>
					<h3 class="text-sm font-semibold text-gray-400 flex items-center gap-2">
						<Microscope size={16} class="text-indigo-500" />
						연구소 정보
					</h3>
					<div class="space-y-1">
						{#if company.research_info}
							{#each company.research_info as info}
								<p class="text-sm flex items-center justify-between">
									<span>구분</span>
									<span>{info.division}</span>
								</p>
								<p class="text-sm flex items-center justify-between">
									<span>연구소명</span>
									<span>{info.lab_name}</span>
								</p>
								<p class="text-sm flex items-center justify-between">
									<span>연구분야</span>
									<span>{info.research_field}</span>
								</p>
								<p class="text-sm flex items-center justify-between">
									<span>최초인정일</span>
									<span>{info.first_approval_date}</span>
								</p>
								<p class="text-sm flex items-center justify-between">
									<span>연구소 위치</span>
									<span>{info.lab_location}</span>
								</p>
							{/each}
						{/if}
					</div>
				</div>
			{/if}

			{#if hasCertificationInfo(company)}
				<div
					id="certification"
					class="space-y-2 border-t border-gray-100 pt-6 text-gray-900 dark:text-gray-400"
				>
					<h3 class="text-sm font-semibold text-gray-400 flex items-center gap-2">
						<Award size={16} class="text-purple-500" />
						인증 정보
					</h3>
					<div class="space-y-1">
						{#if company.sme_type}
							{#each company.sme_type as sm}
								<p class="text-sm flex items-center justify-between">
									<span>인증 유형</span>
									<span>{sm.sme_type}</span>
								</p>
								<p class="text-sm flex items-center justify-between">
									<span>인증 만료일</span>
									<span>{sm.certificate_expiry_date}</span>
								</p>
							{/each}
						{/if}
					</div>
				</div>
			{/if}

			{#if hasVentureInfo(company)}
				<div
					id="certification"
					class="space-y-2 border-t border-gray-100 pt-6 text-gray-900 dark:text-gray-400"
				>
					<h3 class="text-sm font-semibold text-gray-400 flex items-center gap-2">
						<Award size={16} class="text-purple-500" />
						벤처기업 정보
					</h3>
					<div class="space-y-1">
						{#if company.venture_confirmation_type}
							<p class="text-sm flex items-center justify-between">
								<span>벤처기업 인증</span>
								<span>{company.venture_confirmation_type}</span>
							</p>
						{/if}
						{#if company.venture_valid_from || company.venture_valid_until || company.confirming_authority || company.new_reconfirmation_code}
							<p class="text-sm flex items-center justify-between">
								<span>벤처 유효기간</span>
								<span>{company.venture_valid_from} ~ {company.venture_valid_until}</span>
							</p>
							<p class="text-sm flex items-center justify-between">
								<span>확인기관</span>
								<span>{company.confirming_authority}</span>
							</p>
							<p class="text-sm flex items-center justify-between">
								<span>재확인코드</span>
								<span>{company.new_reconfirmation_code}</span>
							</p>
						{/if}
					</div>
				</div>
			{/if}

			{#if hasShareholderInfo(company)}
				<div id="shareholders" class="space-y-2 border-t border-gray-100 pt-6">
					<h3 class="text-sm font-semibold text-gray-400 flex items-center gap-2">
						<Users size={16} class="text-yellow-500" />
						주주 정보
					</h3>
					<div class="space-y-1 text-gray-900 dark:text-gray-400">
						<!-- 항상 읽기 전용 표시 -->
						<p class="text-sm flex items-center justify-between">
							<span>가족주주</span>
							<span>{company.is_family_shareholder === 'Y' ? '있음' : '없음'}</span>
						</p>

						<p class="text-sm flex items-center justify-between">
							<span>외부주주</span>
							<span>{company.is_non_family_shareholder === 'Y' ? '있음' : '없음'}</span>
						</p>
					</div>
				</div>
			{/if}

			{#if financialData && Array.isArray(financialData) && financialData.length > 0}
				<div class="space-y-4 border-t border-gray-100 pt-6">
					<!-- 손익계산서 -->
					<div class="space-y-2">
						<h3 class="text-sm font-semibold text-gray-400 flex items-center gap-2">
							<DollarSign size={16} class="text-green-500" />
							재무분석 <span class="inline-block text-xs text-gray-500">단위: 백만원</span>
						</h3>
						<table class="w-full text-sm">
							<thead>
								<tr class="border-b border-gray-300 text-gray-900 dark:text-gray-400">
									<th class="text-left px-2 font-medium py-2">손익계산서</th>
									{#each years as year}
										<th class="w-1/5 text-right px-2 py-2 font-medium whitespace-nowrap"
											>{year}년</th
										>
									{/each}
								</tr>
							</thead>
							<tbody class="text-gray-900 dark:text-gray-500">
								{#each [{ name: '매출액', key: 'revenue' }, { name: '매출원가', key: 'sales_cost' }, { name: '매출총이익', key: 'sales_profit' }, { name: '판매관리비', key: 'sga' }, { name: '영업이익', key: 'operating_income' }, { name: '기타수익', key: 'other_income' }, { name: '기타비용', key: 'other_expenses' }, { name: '세전이익', key: 'pre_tax_income' }, { name: '법인세', key: 'corporate_tax' }, { name: '당기순이익', key: 'net_income' }] as metric}
									<tr class="border-b border-gray-100 hover:bg-gray-100 dark:hover:bg-gray-800">
										<td class="w-1/3 px-2 py-2 font-medium">{metric.name}</td>
										{#each years as year}
											{@const yearData = financialData.find((d) => String(d.year) === year)}
											<td class="w-1/5 text-right px-2 py-2">
												{#if yearData && yearData[metric.key] != null}
													<span
														class="{yearData[metric.key] < 0
															? 'text-red-500'
															: ''} whitespace-nowrap"
													>
														{new Intl.NumberFormat('ko-KR').format(yearData[metric.key])}
													</span>
												{:else}
													-
												{/if}
											</td>
										{/each}
									</tr>
								{/each}
							</tbody>
						</table>
					</div>
					<!-- 재무상태표 -->
					<div class="space-y-2">
						<table class="w-full text-sm">
							<thead>
								<tr class="border-b border-gray-200 text-gray-900 dark:text-gray-400">
									<th class="text-left px-2 font-medium py-2">재무상태표</th>
									{#each years as year}
										<th class="w-1/5 text-right px-2 py-2 font-medium whitespace-nowrap"
											>{year}년</th
										>
									{/each}
								</tr>
							</thead>
							<tbody class="text-gray-900 dark:text-gray-500">
								<!-- 자산 부분 -->
								<tr class="text-gray-900 dark:text-gray-400">
									<td colspan={years.length + 1} class="px-2 py-1 font-semibold">자산</td>
								</tr>
								{#each [
									{ name: '총자산', key: 'total_assets' },
									{ name: '유동자산', key: 'current_assets' },
									{ name: '• 당좌자산', key: 'quick_assets' },
									{ name: '• 재고자산', key: 'inventory' },
									{ name: '비유동자산', key: 'non_current_assets' },
									{ name: '• 투자자산', key: 'investment_assets' },
									{ name: '• 유형자산', key: 'tangible_assets' },
									{ name: '• 무형자산', key: 'intangible_assets' }
								] as metric}
									<tr class="border-b border-gray-200 hover:bg-gray-100 dark:hover:bg-gray-800">
										<td class="w-1/3 px-2 py-2 font-medium">{metric.name}</td>
										{#each years as year}
											{@const yearData = financialData.find((d) => String(d.year) === year)}
											<td class="w-1/5 text-right px-2 py-2">
												{#if yearData && yearData[metric.key] != null}
													<span class="whitespace-nowrap">
														{new Intl.NumberFormat('ko-KR').format(yearData[metric.key])}
													</span>
												{:else}
													-
												{/if}
											</td>
										{/each}
									</tr>
								{/each}
								<!-- 부채와 자본 부분 -->
								<tr class="hover:bg-gray-100 dark:hover:bg-gray-800">
									<td
										colspan={years.length + 1}
										class="px-2 py-1 font-semibold text-gray-900 dark:text-gray-400">부채와 자본</td
									>
								</tr>
								{#each [
									{ name: '유동부채', key: 'current_liabilities' },
									{ name: '비유동부채', key: 'non_current_liabilities' },
									{ name: '자본금', key: 'capital_stock' },
									{ name: '총이익잉여금', key: 'retained_earnings' },
									{ name: '총자본', key: 'total_equity' }
								] as metric}
									<tr class="border-b border-gray-200 hover:bg-gray-100 dark:hover:bg-gray-800">
										<td class="w-1/3 px-2 py-2 font-medium">{metric.name}</td>
										{#each years as year}
											{@const yearData = financialData.find((d) => String(d.year) === year)}
											<td class="w-1/5 text-right px-2 py-2">
												{#if yearData && yearData[metric.key] != null}
													<span class="whitespace-nowrap">
														{new Intl.NumberFormat('ko-KR').format(yearData[metric.key])}
													</span>
												{:else}
													-
												{/if}
											</td>
										{/each}
									</tr>
								{/each}
							</tbody>
						</table>
					</div>
				</div>
			{/if}
		</div>
	</div>
</div>
<style>
	.company-info-wrapper p.text-sm.flex.items-center.justify-between {
		display: flex !important;
		align-items: center;
		justify-content: space-between;
		margin-bottom: 0.5rem;
		margin-left: 1rem;
		margin-right: 1rem;
	}
  </style>
