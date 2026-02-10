<script lang="ts">
	import { createEventDispatcher, getContext } from 'svelte';
	import Dropdown from '$lib/components/common/Dropdown.svelte';
	import { DropdownMenu } from 'bits-ui';
	import Tooltip from '$lib/components/common/Tooltip.svelte';
	import { flyAndScale } from '$lib/utils/transitions';
	import { goto } from '$app/navigation';
	import { toast } from 'svelte-sonner';
	import { renameNoteFolder, deleteFolderById, getFolderById } from '$rooibos/apis/folder/folder';
	import { FolderIcon, Trash2Icon, Share2Icon, ChevronDownIcon, ChevronRightIcon, PencilIcon } from 'lucide-svelte';
	import ConfirmDialog from '$lib/components/common/ConfirmDialog.svelte';
	import type { DriveFolder, DriveFolders } from '$rooibos/components/drive/drive';

	const i18n: { subscribe: any; t: (key: string) => string } = getContext('i18n');
	const dispatch = createEventDispatcher<{
		folderClick: { folder: DriveFolder };
		delete: { folderId: string };
		update: { folderId: string; newData: DriveFolder };
		rename: { folderId: string; newName: string };
	}>();

	export let folders: DriveFolders = {};
	export let parentId: string | null = null;

	let folderList: string[] = [];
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
	let mainDropdownShow: Record<string, boolean> = {};

	let expandedFolders: Record<string, boolean> = {};

	function handleFolderClick(folder: DriveFolder) {
		dispatch('folderClick', { folder });
		goto(`/rooibos/drive/${folder.id}`);
	}

	async function toggleFolderExpand(e: Event, folderId: string) {
		e.stopPropagation();
		expandedFolders[folderId] = !expandedFolders[folderId];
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
	function handleFolderUpdate(e: CustomEvent<DriveFolder>) {
		const updatedFolder = e.detail;
		// 업데이트된 폴더 정보를 반영
		folders[updatedFolder.id] = updatedFolder;
		dispatch('update', { folderId: updatedFolder.id, newData: updatedFolder });
	}

	function handleMainDropdownChange(e: CustomEvent<boolean>, folderId: string) {
		mainDropdownShow[folderId] = e.detail;
	}

	// 전파 방지 함수
	function stopEvent(e: Event) {
		e.stopPropagation();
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
				<button
					type="button"
					class="w-full flex items-center justify-between hover:bg-gray-100 dark:hover:bg-gray-900 rounded-md py-1 text-sm font-medium cursor-pointer"
					on:click={() => handleFolderClick(folders[folderId])}
					on:keydown={(e) => e.key === 'Enter' && handleFolderClick(folders[folderId])}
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

					<button type="button" class="folder-menu flex items-center" on:click|stopPropagation on:keydown|stopPropagation>
						{#if !folders[folderId].isTrash && !folders[folderId].isShared}
							<Dropdown bind:show={mainDropdownShow[folderId]} on:change={(e) => handleMainDropdownChange(e, folderId)}>
								<Tooltip content="더보기">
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
											<div class="flex items-center">이름변경</div>
										</DropdownMenu.Item>
									</DropdownMenu.Content>
								</div>
							</Dropdown>
						{/if}
					</button>
				</button>
			{/if}

			<!-- 재귀 렌더링: 자식 폴더가 있으면 -->
			{#if expandedFolders[folderId] && hasChildren(folderId)}
				<svelte:self {folders} parentId={folderId} on:folderClick />
			{:else if hasChildren(folderId)}
				<!-- 접혀있을 때 자식 폴더 재귀 렌더링 -->
				<svelte:self {folders} parentId={folderId} on:folderClick />
			{/if}
		</li>
	{/each}
</ul>


<!-- 삭제 확인 대화상자 -->
{#if showDeleteConfirm && deletingFolderId}
	<ConfirmDialog
		bind:show={showDeleteConfirm}
		title="폴더 삭제"
		on:confirm={deleteFolder}
	>
		<div class="text-sm text-gray-700 dark:text-gray-300 flex-1">
			<div>이 작업은 "{folders[deletingFolderId].name}" 폴더를 삭제합니다.</div>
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
	/* 폴더 메뉴 스타일 */
	.folder-menu {
		visibility: hidden;
	}
	.folder-item:hover .folder-menu {
		visibility: visible;
	}
</style>

<svelte:window on:click={stopEvent} />
