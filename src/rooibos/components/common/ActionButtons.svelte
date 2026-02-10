<!-- src/lib/components/common/ActionButtons.svelte -->
<script lang="ts">
	import { goto } from '$app/navigation';
	import { WEBUI_API_BASE_URL } from '$lib/constants';
	import { user } from '$lib/stores';
	import { selectedCompanyInfo, triggerFolderUpdate } from '$rooibos/stores';
	import { get } from 'svelte/store';
	import { onMount } from 'svelte';
	import DeleteConfirmDialog from '$lib/components/common/ConfirmDialog.svelte';
	import FolderSelect from '$rooibos/components/folder/FolderSelect.svelte';
	import { deleteCompanyBookmark } from '$rooibos/apis/company/company';
	import ChatCategories from '$rooibos/components/chat/ChatCategories.svelte';

	export let companyInfo: any = {};
	export let financialData: any = {};
	export let type: string = 'mycompany';
	export let isShared: boolean = false;

	const currentUser = get(user);

	let showDeleteConfirm = false;
	let showFolderSelect = false;
	let showCategoryModal = false;
	let existingFolders: any[] = [];

	// 컴포넌트 마운트 시 저장된 폴더 정보 로드
	onMount(async () => {
		if (companyInfo && companyInfo.business_registration_number) {
			existingFolders = await getCompanyFolders(companyInfo);
		}
	});

	// 사업자등록번호를 추적하여 변경될 때만 폴더 정보 다시 로드
	let prevBrn = '';
	$: {
		const currentBrn = companyInfo?.business_registration_number || '';
		if (currentBrn && currentBrn !== prevBrn) {
			// 사업자등록번호가 변경된 경우에만 실행
			prevBrn = currentBrn;
			// 비동기 함수를 즉시 실행하는 패턴
			(async () => {
				// 새로운 회사 정보로 폴더 목록 초기화
				existingFolders = [];
				// 그 후 API 호출하여 업데이트
				existingFolders = await getCompanyFolders(companyInfo);
			})();
		} else if (!currentBrn) {
			// 회사 정보가 없으면 빈 배열로 초기화
			prevBrn = '';
			existingFolders = [];
		}
	}

	const addCompany = async (company: any, folderId: string = '') => {
		try {
			const response = await fetch(`${WEBUI_API_BASE_URL}/rooibos/mycompanies/add`, {
				method: 'POST',
				headers: {
					'Content-Type': 'application/json',
					Authorization: `Bearer ${localStorage.token}`
				},
				body: JSON.stringify({
					userId: currentUser?.id,
					companyId: company.master_id,
					business_registration_number: company.business_registration_number,
					folderId: folderId
				})
			});

			const data = await response.json();

			if (data.success) {
				companyInfo.bookmark_id = data.id;
				companyInfo.bookmark_user_id = currentUser?.id;
				return true;
			} else {
				return false;
			}
		} catch (error) {
			return false;
		}
	};

	const confirmDelete = async () => {
		try {
			await deleteCompanyBookmark(companyInfo.bookmark_id);
			companyInfo.bookmark_id = null;
			companyInfo.bookmark_user_id = null;

			triggerFolderUpdate();

			await goto(`/rooibos/folder/${companyInfo.folder_id}/companies`);
		} catch (error) {
			console.error('Error in confirmDelete:', error);
		} finally {
			showDeleteConfirm = false;
		}
	};

	// 회사가 저장된 폴더 목록 가져오기
	const getCompanyFolders = async (company: any) => {
		try {
			const brn = company.business_registration_number;
			if (!brn) {
				return [];
			}

			// 직접 API 응답 구조 확인을 위해 텍스트로 먼저 받기
			// 휴지통에 있는 항목도 가져오기 위해 추가 API 호출
			const response = await fetch(
				`${WEBUI_API_BASE_URL}/rooibos/mycompanies/company/folders/${brn}?user_id=${currentUser?.id}`,
				{
					method: 'GET',
					headers: {
						'Content-Type': 'application/json',
						Authorization: `Bearer ${localStorage.token}`
					}
				}
			);

			// 휴지통에 있는 항목 가져오기
			const trashResponse = await fetch(
				`${WEBUI_API_BASE_URL}/rooibos/folders/trash/companies?userId=${currentUser?.id}`,
				{
					method: 'GET',
					headers: {
						'Content-Type': 'application/json',
						Authorization: `Bearer ${localStorage.token}`
					}
				}
			);

			// 응답 상태 확인
			if (!response.ok) {
				console.error('폴더 목록 조회 API 오류:', response.status, response.statusText);
				return [];
			}

			// 응답 텍스트 확인
			const responseText = await response.text();
			const trashResponseText = await trashResponse.text();

			// 빈 응답 처리
			if ((!responseText || responseText.trim() === '') && (!trashResponseText || trashResponseText.trim() === '')) {
				return [];
			}

			// JSON 파싱 시도
			let result;
			let trashResult;
			try {
				result = responseText && responseText.trim() !== '' ? JSON.parse(responseText) : { success: true, folders: [] };
				trashResult = trashResponseText && trashResponseText.trim() !== '' ? JSON.parse(trashResponseText) : { success: true, data: [] };
			} catch (e) {
				console.error('JSON 파싱 오류:', e);
				return [];
			}

			const trashItems = trashResult.success && trashResult.data ?
				trashResult.data.filter(item => item.business_registration_number === brn) : [];

			const trashFolders = trashItems.map(item => {
				const folderId = item.folder_id || item.id || '';
				const folderName = item.folder_name || '휴지통 항목';

				return {
					id: folderId,
					name: folderName,
					updated_at: item.updated_at || Math.floor(Date.now() / 1000),
					is_deleted: true
				};
			});

			if (result.success && result.folders) {
				if (Array.isArray(result.folders)) {
					const formattedFolders = result.folders.map(folder => {
						return {
							id: folder.id || folder.folder_id || '',
							name: folder.name || folder.folder_name || '',
							updated_at: folder.updated_at || Math.floor(Date.now() / 1000),
							is_deleted: folder.is_deleted || false
						};
					});

					return [...formattedFolders, ...trashFolders];
				} else {
					if (typeof result.folders === 'object' && result.folders !== null) {
						const folderEntries = Object.entries(result.folders);
						const formattedFolders = folderEntries.map(([key, value]) => {
							
							if (typeof value === 'object' && value !== null) {
								return {
									id: value.id || value.folder_id || key,
									name: value.name || value.folder_name || key,
									updated_at: value.updated_at || Math.floor(Date.now() / 1000),
									is_deleted: value.is_deleted || false
								};
							}
							else if (typeof value === 'string') {
								return {
									id: key,
									name: value,
									updated_at: Math.floor(Date.now() / 1000),
									is_deleted: false
								};
							}
							return null;
						}).filter(folder => folder !== null);

						return [...formattedFolders, ...trashFolders];
					}
					return trashFolders;
				}
			} else if (result.bookmarks && Array.isArray(result.bookmarks)) {

				const formattedFolders = result.bookmarks.map(bookmark => {
					return {
						id: bookmark.folder_id || '',
						name: bookmark.folder_name || '',
						updated_at: bookmark.updated_at || Math.floor(Date.now() / 1000),
						is_deleted: bookmark.is_deleted || false
					};
				}).filter(folder => folder.id && folder.name);

				// 휴지통 항목 추가
				return [...formattedFolders, ...trashFolders];
			} else if (result.folders === null) {
				return trashFolders;
			} else if (result.folders === undefined) {
				// 가능한 다른 필드들 확인
				const possibleFields = ['data', 'items', 'bookmarks', 'folder_list', 'folderList'];
				for (const field of possibleFields) {
					if (result[field] && (Array.isArray(result[field]) || typeof result[field] === 'object')) {

						if (Array.isArray(result[field])) {
							const formattedFolders = result[field].map(item => {
								return {
									id: item.id || item.folder_id || '',
									name: item.name || item.folder_name || '',
									updated_at: item.updated_at || Math.floor(Date.now() / 1000),
									is_deleted: item.is_deleted || false
								};
							}).filter(folder => folder.id && folder.name);

							// 휴지통 항목 추가
							return [...formattedFolders, ...trashFolders];
						}
					}
				}

				return trashFolders;
			}

			return [];
		} catch (error) {
			console.error('폴더 목록 조회 오류:', error);
			return [];
		}
	};

	const saveCompany = async (company: any) => {
		existingFolders = await getCompanyFolders(company);
		showFolderSelect = true;
	};

	const handleFolderSelect = async (event: { detail: any }) => {
		const selectedFolder = event.detail;
		let success = false;

		if (selectedFolder && selectedFolder.id) {
			const isAlreadySaved = existingFolders.some(folder => {
				const idMatch = (folder.id || folder.folder_id) === (selectedFolder.id || selectedFolder.folder_id);
				const nameMatch = (folder.name || folder.folder_name) === (selectedFolder.name || selectedFolder.folder_name);
				return idMatch || nameMatch;
			});

			if (isAlreadySaved) {
				return;
			}

			success = await addCompany(companyInfo, selectedFolder.id);
		} else {
			success = await addCompany(companyInfo);
		}

		if (success) {
			triggerFolderUpdate();

			existingFolders = await getCompanyFolders(companyInfo);

			if (selectedFolder && (selectedFolder.id || selectedFolder.folder_id)) {
				const folderExists = existingFolders.some(f => {
					const fId = f.id || f.folder_id || '';
					const selectedId = selectedFolder.id || selectedFolder.folder_id || '';
					return fId === selectedId;
				});

				if (!folderExists) {
					const standardFolder = {
						id: selectedFolder.id || selectedFolder.folder_id || '',
						name: selectedFolder.name || selectedFolder.folder_name || '',
						updated_at: selectedFolder.updated_at || Math.floor(Date.now() / 1000)
					};

					existingFolders = [...existingFolders, standardFolder];
				}
			}

			return;
		}

		showFolderSelect = false;
	};

	const closeFolderSelect = () => {
		showFolderSelect = false;
	};

	const handleFolderCreated = () => {
		triggerFolderUpdate();
	};

	const openAIChat = async (company: any) => {
		if (type == 'mycompany') {
			const response = await fetch(`${WEBUI_API_BASE_URL}/rooibos/mycompanies/${company.bookmark_id}?business_registration_number=${company.business_registration_number}&user_id=${currentUser?.id}`, {
				method: 'GET',
				headers: {
					Accept: 'application/json',
					'Content-Type': 'application/json',
					Authorization: `Bearer ${localStorage.token}`
				}
			});

			const data = await response.json();

			if (data.success !== false && data.bookmark && data.bookmark[0]) {
				const updatedCompany = data.bookmark[0];

				selectedCompanyInfo.set({
					...updatedCompany,
					financialData: financialData,
					files: updatedCompany.files
				});
			} else {
				selectedCompanyInfo.set({
					...company,
					financialData: financialData,
					files: company.files
				});
			}
		} else if (type == 'companylist') {
			const financialResponse = await fetch(
				`${WEBUI_API_BASE_URL}/rooibos/corpsearch/${company.master_id}/financialData`,
				{
					method: 'GET',
					headers: {
						Accept: 'application/json',
						'Content-Type': 'application/json',
						authorization: `Bearer ${localStorage.token}`
					}
				}
			);
			const data = await financialResponse.json();
			financialData = data.financial_data;

			selectedCompanyInfo.set({
				...company,
				financialData: financialData,
				files: company.files
			});
		} else {
			selectedCompanyInfo.set({
				...company,
				financialData: financialData,
				files: company.files
			});
		}

		await goto('/?showCategory=true');
	};

	const handleModelSelect = async (event: { detail: any }) => {
		await goto('/');
	};

	const searchNaver = async (company: any) => {
		await window.open(
			`https://map.naver.com/v5/search/${encodeURIComponent(company.company_name)}`,
			'_blank'
		);
	};
</script>

<div class="flex items-center space-x-1">
	{#if !isShared && type !== 'mycompanyinfo'}
		<button
			class="flex flex-col items-center hover:bg-gray-100 dark:hover:bg-gray-300 rounded-lg"
			on:click={() => saveCompany(companyInfo)}
		>
			<svg
				xmlns="http://www.w3.org/2000/svg"
				class="h-5 w-5 transition-colors duration-200 {existingFolders.length > 0 ? 'text-yellow-500' : 'text-gray-500'}"
				fill="none"
				viewBox="0 0 24 24"
				stroke="currentColor"
			>
				<path
					stroke-linecap="round"
					stroke-linejoin="round"
					stroke-width="2"
					d="M11.049 2.927c.3-.921 1.603-.921 1.902 0l1.519 4.674a1 1 0 00.95.69h4.915c.969 0 1.371 1.24.588 1.81l-3.976 2.888a1 1 0 00-.363 1.118l1.518 4.674c.3.922-.755 1.688-1.538 1.118l-3.976-2.888a1 1 0 00-1.176 0l-3.976 2.888c-.783.57-1.838-.197-1.538-1.118l1.518-4.674a1 1 0 00-.363-1.118l-3.976-2.888c-.784-.57-.38-1.81.588-1.81h4.914a1 1 0 00.951-.69l1.519-4.674z"
				/>
			</svg>
			<span
				class="text-xs mt-1 whitespace-nowrap transition-colors duration-200 {existingFolders.length > 0 ? 'text-yellow-500' : 'text-gray-500'}"
			>
				저장
			</span>
		</button>
	{/if}

	<!-- 새채팅 버튼 -->
	<button
		class="flex flex-col items-center hover:bg-gray-100 dark:hover:bg-gray-300 rounded-lg"
		on:click={() => openAIChat(companyInfo)}
	>
		<svg
			xmlns="http://www.w3.org/2000/svg"
			class="h-5 w-5 text-gray-500"
			fill="none"
			viewBox="0 0 24 24"
			stroke="currentColor"
		>
			<path
				stroke-linecap="round"
				stroke-linejoin="round"
				stroke-width="2"
				d="m16.862 4.487 1.687-1.688a1.875 1.875 0 1 1 2.652 2.652L10.582 16.07a4.5 4.5 0 0 1-1.897 1.13L6 18l.8-2.685a4.5 4.5 0 0 1 1.13-1.897l8.932-8.931Zm0 0L19.5 7.125M18 14v4.75A2.25 2.25 0 0 1 15.75 21H5.25A2.25 2.25 0 0 1 3 18.75V8.25A2.25 2.25 0 0 1 5.25 6H10"
			/>
		</svg>
		<span class="text-xs text-gray-500 mt-1 whitespace-nowrap">새 채팅</span>
	</button>

	<button
		class="flex flex-col items-center hover:bg-gray-100 dark:hover:bg-gray-300 rounded-lg"
		on:click={() => searchNaver(companyInfo)}
	>
		<svg
			xmlns="http://www.w3.org/2000/svg"
			class="h-5 w-5 text-gray-500"
			fill="none"
			viewBox="0 0 24 24"
			stroke="currentColor"
		>
			<path
				stroke-linecap="round"
				stroke-linejoin="round"
				stroke-width="2"
				d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z"
			/>
			<path
				stroke-linecap="round"
				stroke-linejoin="round"
				stroke-width="2"
				d="M15 11a3 3 0 11-6 0 3 3 0 016 0z"
			/>
		</svg>
		<span class="text-xs text-gray-500 mt-1 whitespace-nowrap">지도</span>
	</button>
</div>

<DeleteConfirmDialog
	bind:show={showDeleteConfirm}
	title="나의 고객에서 삭제하시겠습니까?"
	on:confirm={confirmDelete}
/>

{#if showFolderSelect}
	<FolderSelect
		isOpen={showFolderSelect}
		folderType="corp"
		bookmarkId={companyInfo.bookmark_id || ""}
		onClose={closeFolderSelect}
		on:close={handleFolderSelect}
		on:folderCreated={handleFolderCreated}
		existingFolders={existingFolders}
	/>
{/if}

<ChatCategories
	bind:show={showCategoryModal}
	on:select={handleModelSelect}
/>
