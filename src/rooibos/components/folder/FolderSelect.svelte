<script lang="ts">
	import { onMount, getContext, createEventDispatcher, tick } from 'svelte';
	import Modal from '$lib/components/common/Modal.svelte';
	import { WEBUI_API_BASE_URL } from '$lib/constants';
	import { getRooibosFolders, createNewRooibosFolder } from '$rooibos/apis/folder/folder';
	import { user } from '$lib/stores';
	import Spinner from '$lib/components/common/Spinner.svelte';
	// Assuming toast is available in the global scope or needs to be implemented

	const i18n: any = getContext('i18n');

	export let isOpen: boolean;
	export let onClose: () => void;
	export let folderType: string;
	export let bookmarkId: string;
	export let excludeFolderId: string | null = null;
	export let existingFolders: any[] = [];

	let folders: any[] = [];
	let isLoading = true;
	let showCreateFolderInput = false;
	let newFolderName = '';
	let folderNameInput: HTMLInputElement;

	const dispatch = createEventDispatcher();

	// 폴더 목록 로드 함수
	async function loadFolders() {
		isLoading = true;
		try {
			const response = await getRooibosFolders(localStorage.token, $user?.id, folderType).catch((error) => {
				console.error(`${error}`);
				return null;
			});
			folders = await response || [];

			// 폴더 정렬: 휴지통 폴더는 항상 마지막에, 나머지는 이름순으로 정렬
			folders.sort((a, b) => {
				const isTrashA = a.isTrash || a.id.startsWith('trash-folder-') || a.name === '휴지통';
				const isTrashB = b.isTrash || b.id.startsWith('trash-folder-') || b.name === '휴지통';

				if (isTrashA) return 1;  // 휴지통 폴더는 뒤로
				if (isTrashB) return -1; // 다른 폴더는 앞으로

				// 일반 폴더는 이름 기준으로 정렬
				return a.name.localeCompare(b.name, undefined, {
					numeric: true,
					sensitivity: 'base'
				});
			});
		} catch (error) {
			console.error("폴더 로드 실패:", error);
			folders = [];
		} finally {
			isLoading = false;
		}
	}

	onMount(() => {
		// existingFolders가 유효한 형식인지 확인
		if (existingFolders && Array.isArray(existingFolders)) {
			// 필수 필드가 있는지 확인
			const validFolders = existingFolders.filter(folder =>
				folder && (folder.id || folder.folder_id) && (folder.name || folder.folder_name)
			);

			if (validFolders.length !== existingFolders.length) {
				// 필드 이름 표준화
				existingFolders = existingFolders.map(folder => {
					if (!folder) return null;
					return {
						id: folder.id || folder.folder_id || '',
						name: folder.name || folder.folder_name || '',
						updated_at: folder.updated_at || Math.floor(Date.now() / 1000)
					};
				}).filter(folder => folder !== null && folder.id && folder.name);
			}
		}

		loadFolders();
	});

	async function selectFolder(folder: any) {
		dispatch('close', folder);
		onClose();
	}

	function formatTimestamp(ts: number): string {
		const date = new Date(ts * 1000);
		const year = date.getFullYear();
		const month = (date.getMonth() + 1).toString().padStart(2, '0');
		const day = date.getDate().toString().padStart(2, '0');
		return `${year}-${month}-${day}`;
	}

	async function createFolder() {
		if (!newFolderName.trim()) {
			alert('폴더 이름을 입력해주세요.');
			// 입력 필드에 포커스 및 커서 위치 설정
			if (folderNameInput) {
				folderNameInput.focus();
				folderNameInput.select();
			}
			return;
		}

		try {
			const result = await createNewRooibosFolder(
				localStorage.token,
				newFolderName,
				$user?.id,
				folderType
			);

			// 폴더 생성 이벤트 발생
			dispatch('folderCreated', { folder: result });

			// 폴더 이름 초기화
			newFolderName = '';

			// 폴더 목록 다시 로드
			await loadFolders();

			// 입력 필드 유지하고 포커스 다시 설정
			await tick();
			if (folderNameInput) {
				folderNameInput.focus();
				folderNameInput.select();
			}
		} catch (error) {
			alert(`폴더 생성 실패: ${error}`);
			// 오류 발생 시에도 입력 필드에 포커스 유지
			if (folderNameInput) {
				folderNameInput.focus();
				folderNameInput.select();
			}
		}
	}
</script>

<Modal show={isOpen} on:close={onClose}>
	<div class="p-4 bg-gray-50 dark:bg-gray-950 text-gray-900 dark:text-white-200">
		<div class="flex justify-between items-center mb-4">
			<h2 class="text-lg font-bold text-gray-900 dark:text-gray-200">
				{i18n && typeof i18n.t === 'function' ? i18n.t('폴더 선택') : '폴더 선택'}
			</h2>
			<div class="flex items-center">
				<button
					type="button"
					on:click={async () => {
						showCreateFolderInput = !showCreateFolderInput;
						if (showCreateFolderInput) {
							// 입력 필드가 DOM에 렌더링될 때까지 기다림
							await tick();
							// 입력 필드에 포커스 및 커서 위치 설정
							if (folderNameInput) {
								folderNameInput.focus();
								// 텍스트 전체 선택 (이후 타이핑 시 바로 대체됨)
								folderNameInput.select();
								// 또는 커서를 끝으로 이동하려면 아래 코드 사용
								// folderNameInput.setSelectionRange(folderNameInput.value.length, folderNameInput.value.length);
							}
						}
					}}
					class="mr-2 text-sm px-2 py-1 border border-gray-500 text-gray-500 rounded hover:text-blue-500 hover:border-blue-500 transition-colors"
				>
					<svg class="w-4 h-4 inline-block mr-1" fill="none" stroke="currentColor" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
						<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 6v6m0 0v6m0-6h6m-6 0H6"></path>
					</svg>
					폴더 생성
				</button>
				<button type="button" on:click={onClose} class="text-gray-500 dark:text-gray-400 hover:text-gray-700 dark:hover:text-gray-300">
					<!-- 닫기 버튼 아이콘 -->
					<svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
						<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"></path>
					</svg>
				</button>
			</div>
		</div>

		{#if showCreateFolderInput}
			<div class="mb-4 p-2 bg-gray-100 dark:bg-gray-800 rounded">
				<div class="flex flex-wrap items-center gap-2">
					<input
						type="text"
						bind:value={newFolderName}
						bind:this={folderNameInput}
						placeholder="새 폴더 이름"
						on:keydown={(e) => {
							if (e.key === 'Enter') {
								e.preventDefault();
								createFolder();
							}
						}}
						class="flex-1 min-w-[200px] p-2 border border-gray-300 dark:border-gray-600 rounded bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
					/>
					<button
						on:click={createFolder}
						class="p-2 border border-gray-500 text-gray-500 hover:text-blue-500 hover:border-blue-500 transition-colors rounded-md"
					>
						생성
					</button>
				</div>
			</div>
		{/if}

		{#if isLoading}
			<div class="w-full h-32 flex justify-center items-center">
				<Spinner />
			</div>
		{:else if folders.length > 0}
			<ul class="space-y-2">
				{#if existingFolders && existingFolders.length > 0}
					<div class="mb-3 p-3 bg-amber-50 dark:bg-amber-900/20 rounded-md">
						<p class="text-sm text-amber-700 dark:text-amber-300 font-medium mb-1">이미 저장된 폴더</p>
						<ul class="space-y-2">							
							{#each existingFolders as folder}
								<li>
									<div class="w-full text-left px-4 py-2 rounded bg-yellow-50 dark:bg-yellow-900/30 text-yellow-700 dark:text-yellow-300 border border-yellow-200 dark:border-yellow-800 flex justify-between items-center cursor-not-allowed opacity-80">
										<div class="flex items-center">
											<svg class="w-5 h-5 mr-2 text-yellow-500" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
												<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M3 7h4l2 2h8a2 2 0 012 2v7a2 2 0 01-2 2H5a2 2 0 01-2-2V7z" />
											</svg>
											<span>
												{folder.name}
												{#if folder.is_deleted}
													<span class="text-red-500 ml-1">(휴지통에 있음)</span>
												{/if}
											</span>
										</div>
									</div>
								</li>
							{/each}
						</ul>
					</div>
				{/if}

				{#each folders.filter(folder => {
					// 제외할 폴더 ID와 일치하지 않고
					const notExcluded = folder.id !== excludeFolderId;

					// 이미 저장된 폴더에 없는 경우만 표시
					let notInExisting = true;
					if (existingFolders && existingFolders.length > 0) {
						// 폴더 ID로 비교 (다양한 필드 이름 고려) - 휴지통에 있는 항목은 다시 저장 가능
						const matchById = existingFolders.some(ef => {
							const efId = ef.id || ef.folder_id || '';
							const folderId = folder.id || folder.folder_id || '';
							// 휴지통에 있는 항목은 다시 저장 가능하도록 함
							return efId && folderId && efId === folderId && !ef.is_deleted;
						});

						// 폴더 이름으로 비교 (ID가 다를 수 있으므로 추가 확인) - 휴지통에 있는 항목은 다시 저장 가능
						const matchByName = existingFolders.some(ef => {
							const efName = ef.name || ef.folder_name || '';
							const folderName = folder.name || folder.folder_name || '';
							// 휴지통에 있는 항목은 다시 저장 가능하도록 함
							return efName && folderName && efName === folderName && !ef.is_deleted;
						});

						notInExisting = !matchById && !matchByName;

						if (matchById || matchByName) {
							const matchingFolder = existingFolders.find(ef =>
								((ef.id === folder.id) || (ef.name === folder.name)) && !ef.is_deleted
							);
						}
					}

					const notTrash = !(folder.isTrash || folder.id.startsWith('trash-folder-') || folder.name === '휴지통');

					return notExcluded && notInExisting && notTrash;
				}) as folder}
					<li>
						<button
							class="w-full text-left px-4 py-2 rounded bg-gray-50 dark:bg-gray-950 text-gray-900 dark:text-white-200 hover:bg-gray-100 dark:hover:bg-gray-800 border border-gray-200 dark:border-gray-700 flex justify-between items-center transition-colors duration-200"
							on:click={() => selectFolder(folder)}
						>
							<div class="flex items-center">
								<svg class="w-5 h-5 mr-2 text-gray-500 dark:text-gray-400" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
									<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M3 7h4l2 2h8a2 2 0 012 2v7a2 2 0 01-2 2H5a2 2 0 01-2-2V7z" />
								</svg>
								<span class="text-gray-900 dark:text-gray-200">
									{folder.name}
									{#if folder.is_deleted === true}
										<span class="text-red-500 ml-1">(휴지통에 있음)</span>
									{/if}
								</span>
							</div>
							<span class="text-sm text-gray-500 dark:text-gray-400">{formatTimestamp(folder.updated_at)}</span>
						</button>
					</li>
				{:else}
					<li class="text-center py-4 text-gray-500 dark:text-gray-400">
						저장 가능한 폴더가 없습니다.
					</li>
				{/each}
			</ul>
		{:else}
			<div class="w-full h-32 flex justify-center items-center text-gray-500 dark:text-gray-400">
				폴더가 없습니다.
			</div>
		{/if}
	</div>
</Modal>
