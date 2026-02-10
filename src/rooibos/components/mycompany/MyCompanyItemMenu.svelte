<script lang="ts">
	import { DropdownMenu } from 'bits-ui';
	import { flyAndScale } from '$lib/utils/transitions';
	import { getContext, createEventDispatcher } from 'svelte';
	import Dropdown from '$lib/components/common/Dropdown.svelte';
	import GarbageBin from '$lib/components/icons/GarbageBin.svelte';
	import Tooltip from '$lib/components/common/Tooltip.svelte';
	import EllipsisHorizontal from '$lib/components/icons/EllipsisHorizontal.svelte';
	import FolderSelect from '$rooibos/components/folder/FolderSelect.svelte';
	import { selectedCompanyInfo, triggerFolderUpdate } from '$rooibos/stores/index.js';
	import { goto } from '$app/navigation';
	import { WEBUI_API_BASE_URL } from '$lib/constants';
	import { user } from '$lib/stores';

	const dispatch = createEventDispatcher();
	const i18n: any = getContext('i18n');

	export let bookmark: any = null;
	export let onClose: Function = () => {};
	export let isTrashView: boolean = false;
	export let currentFolderId: string | null = null;

	let show = false;
	let showFolderSelect = false;
	let existingFolders: any[] = [];

	async function moveBookmarkToFolder(selectedFolder: any) {
		const payload = {
			bookmarkId: bookmark.id,
			targetFolderId: selectedFolder.id
		};
		try {
			const response = await fetch(`${WEBUI_API_BASE_URL}/rooibos/mycompanies/move?userId=${$user?.id}`, {
				method: 'POST',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify(payload)
			});
			const result = await response.json();
			if (result.success) {
				// 이동 성공 시 이벤트 발생
				dispatch('moved', { folder: selectedFolder });

				// 폴더 정보 갱신을 위해 전역 트리거 업데이트
				// 약간의 지연 후 트리거 업데이트 (비동기 처리 완료 보장)
				setTimeout(() => {
					triggerFolderUpdate();
				}, 100);

				// 커스텀 이벤트를 발생시켜 상위 컴포넌트에 알림
				const moveEvent = new CustomEvent('company-moved', {
					detail: {
						companyId: bookmark.id,
						targetFolderId: selectedFolder.id
					},
					bubbles: true
				});
				document.dispatchEvent(moveEvent);
			} else {
				console.error('Error moving bookmark:', result);
			}
		} catch (error) {
			console.error('Error moving bookmark:', error);
		}
	}

	// 폴더 생성 이벤트 핸들러
	function handleFolderCreated() {
		// 폴더가 생성되면 전역 트리거 업데이트
		triggerFolderUpdate();
	}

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
				`${WEBUI_API_BASE_URL}/rooibos/mycompanies/company/folders/${brn}?user_id=${$user?.id}`,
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
				`${WEBUI_API_BASE_URL}/rooibos/folders/trash/companies?userId=${$user?.id}`,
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
							}else if (typeof value === 'string') {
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
</script>

<Dropdown
	bind:show
	on:change={(e) => {
		if (e.detail === false) {
			onClose();
		}
	}}
	align="start"
>
	<Tooltip content={$i18n.t('More')}>
		<slot>
			<button
				class="flex items-center justify-center h-6 w-6"
				type="button"
				on:click={(e) => {
					e.stopPropagation();
					show = true;
				}}
			>
				<span class="inline-block transform translate-y-[-2px]">...</span>
			</button>
		</slot>
	</Tooltip>

	<div slot="content">
		<DropdownMenu.Content
			class="w-full max-w-[160px] rounded-lg px-1 py-1.5 z-50 bg-white dark:bg-gray-850 dark:text-white shadow-lg"
			sideOffset={-2}
			side="bottom"
			align="start"
			transition={flyAndScale}
		>
			<!-- <DropdownMenu.Item
				class="flex gap-2 items-center px-3 py-2 text-sm font-medium cursor-pointer hover:bg-gray-50 dark:hover:bg-gray-800 rounded-md"
				on:click={async () => {
					await openCompanyChat(
						bookmark.id,
						bookmark.business_registration_number,
						$user?.id,
						bookmark,
						{}
					);
				}}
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
				<div class="flex items-center">새채팅</div>
			</DropdownMenu.Item> -->

			{#if isTrashView}
				<DropdownMenu.Item
					class="flex gap-2 items-center px-3 py-1.5 text-sm font-medium cursor-pointer hover:bg-gray-50 dark:hover:bg-gray-800 rounded-md"
					on:click={() => {
						dispatch('restore');
					}}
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
							d="M3 10h10a8 8 0 018 8v2M3 10l6 6m-6-6l6-6"
						/>
					</svg>
					<div class="flex items-center">복원</div>
				</DropdownMenu.Item>
			{:else}
				<DropdownMenu.Item
					class="flex gap-2 items-center px-3 py-1.5 text-sm font-medium cursor-pointer hover:bg-gray-50 dark:hover:bg-gray-800 rounded-md"
					on:click={async () => {
						// 폴더 선택 모달을 열기 전에 이미 저장된 폴더 목록 가져오기
						existingFolders = await getCompanyFolders(bookmark);
						showFolderSelect = true;
					}}
				>
					<svg
						xmlns="http://www.w3.org/2000/svg"
						class="h-5 w-5 text-gray-500"
						fill="none"
						viewBox="0 0 24 24"
						stroke="currentColor"
					>
						<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M3 7h4l2-2h8l2 2h4v13H3V7z" />
					</svg>
					<div class="flex items-center">이동</div>
				</DropdownMenu.Item>
			{/if}

			<DropdownMenu.Item
				class="flex gap-2 items-center px-3 py-1.5 text-sm font-medium cursor-pointer hover:bg-gray-50 dark:hover:bg-gray-800 rounded-md"
				on:click={() => {
					dispatch('delete');
				}}
			>
				<GarbageBin strokeWidth="2" />
				<div class="flex items-center">
					{isTrashView ? $i18n.t('영구 삭제') : $i18n.t('Delete')}
				</div>
			</DropdownMenu.Item>

		</DropdownMenu.Content>
	</div>
</Dropdown>

{#if showFolderSelect}
	<FolderSelect
		isOpen={showFolderSelect}
		bookmarkId={bookmark.id}
		folderType="corp"
		excludeFolderId={currentFolderId}
		{existingFolders}
		onClose={() => {
			showFolderSelect = false;
		}}
		on:close={(e) => {
			if (e.detail) {
				moveBookmarkToFolder(e.detail);
			}
		}}
		on:folderCreated={handleFolderCreated}
	/>
{/if}
