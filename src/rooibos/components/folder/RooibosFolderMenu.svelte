<script lang="ts">
	import { createEventDispatcher, getContext } from 'svelte';
	import Dropdown from '$lib/components/common/Dropdown.svelte';
	import { DropdownMenu } from 'bits-ui';
	import Tooltip from '$lib/components/common/Tooltip.svelte';
	import { flyAndScale } from '$lib/utils/transitions';
	import { goto } from '$app/navigation';
	import { toast } from 'svelte-sonner';
	import { renameNoteFolder, deleteFolderById, getFolderById } from '$rooibos/apis/folder/folder';
	import { deleteCompanyBookmark } from '$rooibos/apis/company/company';
	import { FolderIcon, Trash2Icon, Share2Icon, Building2Icon, ChevronDownIcon, ChevronRightIcon, UserIcon, BookmarkIcon, PencilIcon, FileUpIcon } from 'lucide-svelte';
	import FolderForm from './FolderForm.svelte';
	import ConfirmDialog from '$lib/components/common/ConfirmDialog.svelte';
	import CompanyForm from './CompanyForm.svelte';
	import ExcelImport from '$rooibos/components/company/ExcelImport.svelte';
	import { WEBUI_API_BASE_URL } from '$lib/constants';
	import { user } from '$lib/stores';
	import { get } from 'svelte/store';
	import { triggerFolderUpdate } from '$rooibos/stores';
	import MyCompanyItemMenu from '$rooibos/components/mycompany/MyCompanyItemMenu.svelte';

	const i18n: { subscribe: any; t: (key: string) => string } = getContext('i18n');
	const dispatch = createEventDispatcher();

	export let folders: Record<string, any> = {};
	export let parentId: string | null = null;

	export let onCompanySelect: ((company: any) => void) | null = null;

	let folderList = [];
	$: folderList = Object.keys(folders)
		.filter((key) => folders[key].parent_id === parentId)
		.sort((a, b) => {
			if (folders[a].isTrash) return 1;
			if (folders[b].isTrash) return -1;

			if (folders[a].isShared) return 1;
			if (folders[b].isShared) return -1;

			return folders[a].name.localeCompare(folders[b].name, undefined, {
				numeric: true,
				sensitivity: 'base'
			});
		});

	let editingFolderId: string | null = null;
	let editedName = '';
	let showManagementForm = false;
	let managementFolderId: string | null = null;
	let showDeleteConfirm = false;
	let deletingFolderId: string | null = null;
	let showCompanyForm = false;
	let currentFolderId: string | null = null;
	let selectedItemType: 'company' | 'customer' | 'collection' | null = null;
	let showInfoDropdown = false;
	let infoDropdownFolderId: string | null = null;
	let mainDropdownShow: Record<string, boolean> = {};
	let showExcelImport = false;

	let expandedFolders: Record<string, boolean> = {};
	let folderCompanies: Record<string, any[]> = {};
	let loadingFolders: Record<string, boolean> = {};

	function handleFolderClick(folder: any) {
		const isTrash =
			folder.id.startsWith('trash-folder-') ||
			folder.name === '휴지통' ||
			folder.isTrash === true;

		const isShared =
			folder.id.startsWith('shared-folder-') ||
			folder.name === '공유 기업' ||
			folder.isShared === true;

		dispatch('folderClick', { folder });

		if (isTrash) {
			goto(`/rooibos/folder/${folder.id}/companies?deleted=true`);
		} else if (isShared) {
			goto(`/rooibos/folder/${folder.id}/companies?shared=true`);
		} else {
			goto(`/rooibos/folder/${folder.id}/companies`);
		}
	}

	async function toggleFolderExpand(e: Event, folderId: string) {
		e.stopPropagation();
		expandedFolders[folderId] = !expandedFolders[folderId];

		if (expandedFolders[folderId]) {
			await loadCompaniesForFolder(folderId);
		}
	}

	async function loadCompaniesForFolder(folderId: string) {
		if (folderCompanies[folderId] && folderCompanies[folderId].length > 0) {
			return;
		}

		// 로딩 상태 설정
		loadingFolders[folderId] = true;
		loadingFolders = { ...loadingFolders };

		try {
			const currentUser = get(user);
			const folder = folders[folderId];

			let isDeleted = "false";
			let isShared = "false";

			// 특별 폴더 확인
			if (folder.isTrash) {
				isDeleted = "true";
			} else if (folder.isShared) {
				isShared = "true";
			}

			const response = await fetch(
				`${WEBUI_API_BASE_URL}/rooibos/folders/${folderId}/companies?userId=${currentUser?.id}&deleted=${isDeleted}&shared=${isShared}`,
				{
					method: 'GET',
					headers: {
						'Content-Type': 'application/json',
						authorization: `Bearer ${localStorage.token}`
					}
				}
			);

			if (!response.ok) {
				throw new Error('기업 목록 로드 실패');
			}

			const data = await response.json();

			folderCompanies[folderId] = data.data || [];
			folderCompanies = { ...folderCompanies };
		} catch (error) {
			folderCompanies[folderId] = [];
			folderCompanies = { ...folderCompanies };
		} finally {
			loadingFolders[folderId] = false;
			loadingFolders = { ...loadingFolders };
		}
	}

	// 기업 항목 클릭 처리
	function handleCompanyClick(company: any) {
		// 기업 ID를 URL에 포함
		const url = `/rooibos/mycompanies/${company.id}`;

		// onCompanySelect 콜백이 있으면 호출
		if (onCompanySelect) {
			onCompanySelect(company);
		}

		// 이벤트 발생 (필요한 경우 상위 컴포넌트에서 처리)
		dispatch('companySelect', { company });

		// 페이지 이동 (메인 컴포넌트에서 ID 변경 감지 및 데이터 로드)
		goto(url);
	}

	// 자식 폴더 여부 확인 함수
	function hasChildren(folderId: string): boolean {
		return folders[folderId]?.childrenIds?.length > 0;
	}

	function startEditing(e: Event, folderId: string) {
		e.stopPropagation();
		editingFolderId = folderId;
		editedName = folders[folderId].name;
	}

	async function submitRename(folderId: string) {
		if (editedName && editedName !== folders[folderId].name) {
			const oldName = folders[folderId].name;
			folders[folderId].name = editedName;
			try {
				await renameNoteFolder(localStorage.token, folderId, editedName);
				dispatch('rename', { folderId, newName: editedName });
			} catch (error) {
				folders[folderId].name = oldName;
				toast.error(`${error}`);
			}
		}
		editingFolderId = null;
	}

	// 폴더 삭제 확인 대화상자 표시
	function showDeleteConfirmDialog(e: Event, folderId: string) {
		e.stopPropagation();
		deletingFolderId = folderId;
		showDeleteConfirm = true;

		// 삭제 확인 전에 폴더 정보를 서버에서 다시 가져와서 최신 상태 확인
		refreshFolderInfo(folderId);
	}

	// 폴더 정보 새로고침 함수
	async function refreshFolderInfo(folderId: string) {
		try {
			const updatedFolder = await getFolderById(localStorage.token, folderId);
			if (updatedFolder) {
				// 서버에서 가져온 최신 정보로 폴더 정보 업데이트
				folders[folderId] = { ...folders[folderId], ...updatedFolder };
			}
		} catch (error) {
			toast.error(`폴더 정보 가져오기 실패: ${error}`);
		}
	}

	// 폴더 삭제 함수
	async function deleteFolder() {
		if (!deletingFolderId) return;

		// 북마크 수 확인
		const folder = folders[deletingFolderId];
		if ((folder.active_bookmark_count && folder.active_bookmark_count > 0) ||
		    (folder.deleted_bookmark_count && folder.deleted_bookmark_count > 0)) {
			// 삭제 대화상자에서 보여주고 사용자가 취소하도록 함
			// 실제 삭제 로직은 실행하지 않음
			showDeleteConfirm = false;
			deletingFolderId = null;
			return;
		}

		try {
			await deleteFolderById(localStorage.token, deletingFolderId);
			delete folders[deletingFolderId];
			dispatch('delete', { folderId: deletingFolderId });
		} catch (error) {
			toast.error(`${error}`);
		} finally {
			deletingFolderId = null;
			showDeleteConfirm = false;
		}
	}

	// 관리 메뉴 열기/닫기
	function openManagement(folderId: string) {
		showManagementForm = true;
		managementFolderId = folderId;
	}

	function closeManagementForm() {
		showManagementForm = false;
		managementFolderId = null;
	}

	// FolderForm에서 업데이트 이벤트 수신
	function handleFolderUpdate(e: CustomEvent) {
		const updatedFolder = e.detail;
		// 업데이트된 폴더 정보를 반영
		folders[updatedFolder.id] = updatedFolder;
		dispatch('update', { folderId: updatedFolder.id, newData: updatedFolder });
	}

	// 기업 추가 모달 열기/닫기
	function openCompanyForm(e: Event, folderId: string, type: 'company' | 'customer' | 'collection' = 'company') {
		e.stopPropagation();
		currentFolderId = folderId;
		selectedItemType = type;
		showCompanyForm = true;
		// 정보 선택 후 드롭다운 닫기
		showInfoDropdown = false;
		// 상위 메뉴도 닫기
		if (mainDropdownShow[folderId]) {
			mainDropdownShow[folderId] = false;
		}
	}

	function closeCompanyForm() {
		showCompanyForm = false;
		currentFolderId = null;
		selectedItemType = null;
	}

	// 정보추가 드롭다운 토글
	function toggleInfoDropdown(e: Event, folderId: string) {
		e.stopPropagation();
		e.preventDefault();
		if (infoDropdownFolderId === folderId) {
			showInfoDropdown = !showInfoDropdown;
		} else {
			infoDropdownFolderId = folderId;
			showInfoDropdown = true;
		}
	}

	// 전파 방지 함수
	function stopEvent(e: Event) {
		e.stopPropagation();
	}

	function handleCompanyAdded(e: CustomEvent) {
		const companyData = e.detail;
		closeCompanyForm();

		if (currentFolderId && expandedFolders[currentFolderId]) {
			delete folderCompanies[currentFolderId];
			loadCompaniesForFolder(currentFolderId);
		}
	}

	function handleMainDropdownChange(e: CustomEvent, folderId: string) {
		mainDropdownShow[folderId] = e.detail;

		if (e.detail === false) {
			showInfoDropdown = false;
		}
	}

	function getEntityIcon(company: any) {
		if (company.entity_type === 'customer') {
			return UserIcon;
		} else if (company.entity_type === 'collection') {
			return BookmarkIcon;
		} else {
			return Building2Icon;
		}
	}

	let activeCompanyMenuId: string | null = null;
	let showCompanyDeleteConfirm = false;
	let deletingCompany: any = null;
	let deletingFolderIdForCompany: string | null = null;
	let deleteCompanyConfirmTitle = "나의 고객에서 삭제하시겠습니까?";

	function showCompanyDeleteConfirmDialog(company: any, folderId: string) {
		deletingCompany = company;
		deletingFolderIdForCompany = folderId;
		showCompanyDeleteConfirm = true;
	}

	async function handleCompanyDelete() {
		if (!deletingCompany || !deletingFolderIdForCompany) return;

		try {
			const result = await deleteCompanyBookmark(deletingCompany.id);

			if (result.success) {
				if (folderCompanies[deletingFolderIdForCompany]) {
					folderCompanies[deletingFolderIdForCompany] = folderCompanies[deletingFolderIdForCompany].filter(item => item.id !== deletingCompany.id);
					folderCompanies = { ...folderCompanies };

					triggerFolderUpdate();

					// 고객 삭제 이벤트 발생
					const deleteEvent = new CustomEvent('company-deleted', {
						detail: {
							companyId: deletingCompany.id
						},
						bubbles: true
					});
					document.dispatchEvent(deleteEvent);
				}
			} else {
				throw new Error(result.error || '고객 삭제 실패');
			}
		} catch (error) {

		} finally {
			showCompanyDeleteConfirm = false;
			deletingCompany = null;
			deletingFolderIdForCompany = null;
		}
	}

	function handleCompanyMoved(company: any, folderId: string) {
		if (folderCompanies[folderId]) {
			folderCompanies[folderId] = folderCompanies[folderId].filter(item => item.id !== company.id);
			folderCompanies = { ...folderCompanies };
		}
	}

	// 전역 이벤트 리스너 설정
	function setupGlobalEventListeners() {
		// 고객 이동 이벤트 리스너
		document.addEventListener('company-moved', (event: any) => {
			const { companyId, targetFolderId } = event.detail;

			// 모든 폴더에서 해당 고객 제거
			Object.keys(folderCompanies).forEach(folderId => {
				if (folderCompanies[folderId]) {
					folderCompanies[folderId] = folderCompanies[folderId].filter(item => item.id !== companyId);
				}
			});

			// 상태 업데이트
			folderCompanies = { ...folderCompanies };

			// 대상 폴더가 있고 현재 열려있는 경우 해당 폴더의 고객 목록 다시 로드
			if (targetFolderId && expandedFolders[targetFolderId]) {
				// 캐시 삭제 후 다시 로드
				delete folderCompanies[targetFolderId];
				loadCompaniesForFolder(targetFolderId);
			}
		});
	}

	// 컴포넌트 초기화 시 이벤트 리스너 설정
	setupGlobalEventListeners();

	// 엑셀 대량 등록 모달 열기/닫기
	function openExcelImport(e: Event, folderId: string) {
		e.stopPropagation();
		currentFolderId = folderId;
		showExcelImport = true;
		// 드롭다운 닫기
		showInfoDropdown = false;
		// 상위 메뉴도 닫기
		if (mainDropdownShow[folderId]) {
			mainDropdownShow[folderId] = false;
		}
	}

	function closeExcelImport() {
		showExcelImport = false;
		currentFolderId = null;
	}

	function handleExcelImported(e: CustomEvent) {
		closeExcelImport();
		
		if (currentFolderId && expandedFolders[currentFolderId]) {
			delete folderCompanies[currentFolderId];
			loadCompaniesForFolder(currentFolderId);
		}
	}
</script>

<ul class="folder-list">
	{#each folderList as folderId (folderId)}
		<li class="folder-item group relative">
			{#if editingFolderId === folderId}
				<div class="flex items-center justify-between hover:bg-gray-100 dark:hover:bg-gray-900 rounded-md py-1 text-sm font-medium">
					<input
						type="text"
						bind:value={editedName}
						class="cursor-text bg-transparent border-b border-dashed focus:outline-none"
						on:blur={() => submitRename(folderId)}
						on:keydown={(e) => {
							if (e.key === 'Enter') {
								try {
									if (e.target instanceof HTMLElement) e.target.blur();
								} catch (error) {
									// 오류 무시
								}
							}
						}}
						autofocus
					/>
				</div>
			{:else}
				<div
					class="flex items-center justify-between hover:bg-gray-100 dark:hover:bg-gray-900 rounded-md py-1 text-sm font-medium cursor-pointer"
					on:click={() => handleFolderClick(folders[folderId])}
				>
					<div class="flex items-center gap-1.5 text-left">
						<!-- 휴지통과 공유 폴더는 펼침/접기 아이콘 표시하지 않음 -->
						{#if !folders[folderId].isTrash && !folders[folderId].isShared}
							<button
								class="w-4 h-4 flex items-center justify-center focus:outline-none"
								on:click={(e) => toggleFolderExpand(e, folderId)}
							>
								{#if expandedFolders[folderId]}
									<ChevronDownIcon size="14" strokeWidth="1.5" />
								{:else}
									<ChevronRightIcon size="14" strokeWidth="1.5" />
								{/if}
							</button>
						{:else}
							<div class="w-4 h-4"></div>
						{/if}

						{#if folders[folderId].isTrash}
							<Trash2Icon size="16" strokeWidth="1.5" />
							{folders[folderId].name}
						{:else if folders[folderId].isShared}
							<Share2Icon size="16" strokeWidth="1.5" />
							{folders[folderId].name}
						{:else}
							<FolderIcon size="16" strokeWidth="1.5" />
							{folders[folderId].name}
						{/if}
					</div>

					<div class="folder-menu flex items-center" on:click|stopPropagation>
						{#if !folders[folderId].isTrash && !folders[folderId].isShared}
							<Dropdown bind:show={mainDropdownShow[folderId]} on:change={(e) => handleMainDropdownChange(e, folderId)}>
								<Tooltip content={$i18n.t('More')}>
									<button class="flex items-center justify-center h-6 w-6">
										<span class="inline-block transform translate-y-[-2px]">...</span>
									</button>
								</Tooltip>
								<div slot="content">
									<DropdownMenu.Content
										class="w-full max-w-[160px] rounded-lg px-1 py-1.5 z-50 bg-white dark:bg-gray-850 dark:text-white shadow-lg"
										sideOffset={-2}
										side="bottom"
										align="start"
										transition={flyAndScale}
									>
										<DropdownMenu.Item
											class="flex gap-2 items-center px-3 py-1.5 text-sm font-medium cursor-pointer hover:bg-gray-50 dark:hover:bg-gray-800 rounded-md"
											on:click={(e) => startEditing(e, folderId)}
										>
											<PencilIcon strokeWidth="2" />
											<div class="flex items-center">{$i18n.t('이름변경')}</div>
										</DropdownMenu.Item>
										<DropdownMenu.Item
											class="flex gap-2 items-center px-3 py-1.5 text-sm font-medium cursor-pointer hover:bg-gray-50 dark:hover:bg-gray-800 rounded-md relative"
											on:click={(e) => toggleInfoDropdown(e, folderId)}
										>
											<Building2Icon strokeWidth="2" />
											<div class="flex items-center">{$i18n.t('정보추가')}</div>

											{#if showInfoDropdown && infoDropdownFolderId === folderId}
												<div
													class="absolute left-full top-0 ml-1 w-36 bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-md shadow-lg z-50"
													on:click|stopPropagation
												>
													<button
														class="w-full text-left px-3 py-2 text-sm hover:bg-gray-50 dark:hover:bg-gray-700"
														on:click|stopPropagation={(e) => openCompanyForm(e, folderId, 'company')}
													>
														기업
													</button>
													<button
														class="w-full text-left px-3 py-2 text-sm hover:bg-gray-50 dark:hover:bg-gray-700"
														on:click|stopPropagation={(e) => openCompanyForm(e, folderId, 'customer')}
													>
														고객
													</button>
													<button
														class="w-full text-left px-3 py-2 text-sm hover:bg-gray-50 dark:hover:bg-gray-700"
														on:click|stopPropagation={(e) => openCompanyForm(e, folderId, 'collection')}
													>
														콜렉션
													</button>
													<div class="border-t border-gray-200 dark:border-gray-700 my-1"></div>
													<button
														class="w-full text-left px-3 py-2 text-sm hover:bg-gray-50 dark:hover:bg-gray-700 flex items-center"
														on:click|stopPropagation={(e) => openExcelImport(e, folderId)}
													>
														<FileUpIcon size="14" class="mr-1" /> 엑셀등록
													</button>
												</div>
											{/if}
										</DropdownMenu.Item>
										<DropdownMenu.Item
											class="flex gap-2 items-center px-3 py-1.5 text-sm font-medium cursor-pointer hover:bg-gray-50 dark:hover:bg-gray-800 rounded-md"
											on:click={(e) => showDeleteConfirmDialog(e, folderId)}
										>
											<Trash2Icon strokeWidth="2" />
											<div class="flex items-center">{$i18n.t('폴더삭제')}</div>
										</DropdownMenu.Item>
										<!-- 관리 메뉴 항목 추가 -->
										<!-- <DropdownMenu.Item
											class="flex gap-2 items-center px-3 py-1.5 text-sm cursor-pointer hover:bg-gray-50 dark:hover:bg-gray-800 rounded-md"
											on:click={(e) => { e.stopPropagation(); openManagement(folderId); }}
										>
											<Cog6 strokeWidth="2" />
											<div class="flex items-center">{$i18n.t('폴더관리')}</div>
										</DropdownMenu.Item> -->
									</DropdownMenu.Content>
								</div>
							</Dropdown>
						{/if}
					</div>
				</div>
			{/if}

			<!-- 폴더 내용 표시 (기업 목록 및 자식 폴더) -->
			{#if expandedFolders[folderId]}
				<!-- 기업 목록 표시 -->
				{#if loadingFolders[folderId]}
					<div class="pl-6 py-1 text-sm text-gray-500">
						로딩 중...
					</div>
				{:else if folderCompanies[folderId] && folderCompanies[folderId].length > 0}
					<ul class="company-list">
						{#each folderCompanies[folderId] as company}
							<li
								class="pl-8 pr-2 py-1 text-sm hover:bg-gray-100 dark:hover:bg-gray-900 rounded-md cursor-pointer"
								on:click={() => handleCompanyClick(company)}
							>
								<div class="flex items-center gap-1.5 truncate">
									<svelte:component this={getEntityIcon(company)} size="14" strokeWidth="1.5" />
									<span class="truncate">{company.company_name}</span>
								</div>

								<!-- 이동/삭제 메뉴 (오른쪽 정렬) -->
								<div class="company-menu" on:click|stopPropagation>
									<MyCompanyItemMenu
										bookmark={company}
										on:delete={() => showCompanyDeleteConfirmDialog(company, folderId)}
										on:moved={(e) => handleCompanyMoved(company, folderId)}
										currentFolderId={folderId}
									/>
								</div>
							</li>
						{/each}
					</ul>
				{:else if folderCompanies[folderId] && folderCompanies[folderId].length === 0}
					<div class="pl-6 py-1 text-sm text-gray-500">
						항목이 없습니다
					</div>
				{/if}

				<!-- 재귀 렌더링: 자식 폴더가 있으면 -->
				{#if hasChildren(folderId)}
					<svelte:self {folders} parentId={folderId} on:folderClick />
				{/if}
			{:else if hasChildren(folderId)}
				<!-- 접혀있을 때 자식 폴더 재귀 렌더링 -->
				<svelte:self {folders} parentId={folderId} on:folderClick />
			{/if}
		</li>
	{/each}
</ul>

<!-- 관리 메뉴를 위한 FolderForm (간단한 인라인 모달 형태) -->
{#if showManagementForm && managementFolderId}
	<FolderForm
		folder={folders[managementFolderId]}
		on:close={closeManagementForm}
		on:update={handleFolderUpdate}
	/>
{/if}

<!-- 삭제 확인 대화상자 -->
{#if showDeleteConfirm && deletingFolderId}
	<ConfirmDialog
		bind:show={showDeleteConfirm}
		title={$i18n.t('폴더 삭제')}
		on:confirm={deleteFolder}
	>
		<div class="text-sm text-gray-700 dark:text-gray-300 flex-1">
			{#if folders[deletingFolderId].active_bookmark_count > 0 || folders[deletingFolderId].deleted_bookmark_count > 0}
				<div class="mb-2">{$i18n.t('이 폴더에는 다음과 같은 기업이 포함되어 있습니다:')}</div>
				{#if folders[deletingFolderId].active_bookmark_count > 0}
					<div class="ml-2 mb-1">· {$i18n.t('활성화된 기업')}: {folders[deletingFolderId].active_bookmark_count}개</div>
				{/if}
				{#if folders[deletingFolderId].deleted_bookmark_count > 0}
					<div class="ml-2 mb-1">· {$i18n.t('휴지통의 기업')}: {folders[deletingFolderId].deleted_bookmark_count}개</div>
				{/if}
				<div class="mt-2 text-red-500">{$i18n.t('폴더를 삭제하기 전에 나의 고객에서 제거해주세요.')}</div>
			{:else}
				<div>{$i18n.t('이 작업은 "{{NAME}}" 폴더를 삭제합니다.', {
					NAME: folders[deletingFolderId].name
				})}</div>
			{/if}
		</div>
	</ConfirmDialog>
{/if}

<!-- 기업 추가 모달 -->
{#if showCompanyForm && currentFolderId}
	<CompanyForm
		show={showCompanyForm}
		folderId={currentFolderId}
		initialItemType={selectedItemType}
		hideTypeTabs={true}
		on:close={closeCompanyForm}
		on:added={handleCompanyAdded}
	/>
{/if}

<!-- 엑셀 대량 등록 모달 -->
{#if showExcelImport && currentFolderId}
	<ExcelImport
		show={showExcelImport}
		folderId={currentFolderId}
		on:close={closeExcelImport}
		on:imported={handleExcelImported}
	/>
{/if}

<!-- 고객 삭제 확인 대화상자 -->
{#if showCompanyDeleteConfirm && deletingCompany}
	<ConfirmDialog
		bind:show={showCompanyDeleteConfirm}
		title={deleteCompanyConfirmTitle}
		on:confirm={handleCompanyDelete}
	>
		<div class="text-sm text-gray-700 dark:text-gray-300 flex-1">
			<div>{$i18n.t('이 작업은 "{{NAME}}" 고객을 삭제합니다.', {
				NAME: deletingCompany.company_name
			})}</div>
		</div>
	</ConfirmDialog>
{/if}

<style>
	.folder-list {
		padding-left: 1.2rem;
	}
	.folder-item {
		margin-bottom: 0.1rem;
	}
	.company-list {
		margin-top: 0.1rem;
		margin-bottom: 0.2rem;
	}
	.company-list li {
		position: relative;
		display: flex;
		justify-content: space-between;
	}
	/* 각 항목별로 마우스 오버 시 해당 항목의 메뉴만 표시 */
	.company-list li .company-menu {
		visibility: hidden;
	}
	.company-list li:hover .company-menu {
		visibility: visible;
	}
	/* 폴더 메뉴 스타일 */
	.folder-menu {
		visibility: hidden;
	}
	.folder-item:hover .folder-menu {
		visibility: visible;
	}
</style>

<svelte:window on:click={stopEvent} />
