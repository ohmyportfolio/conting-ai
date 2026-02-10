<script lang="ts">
	import { getContext, onMount } from 'svelte';
	import dayjs from 'dayjs';
	import relativeTime from 'dayjs/plugin/relativeTime';
	import localizedFormat from 'dayjs/plugin/localizedFormat';
	
	dayjs.extend(relativeTime);
	dayjs.extend(localizedFormat);

	import { toast } from 'svelte-sonner';
	import { getUsers } from '$lib/apis/users';
	import { updateUserById } from '$rooibos/apis/users';
	import Badge from '$lib/components/common/Badge.svelte';
	import ChevronUp from '$lib/components/icons/ChevronUp.svelte';
	import ChevronDown from '$lib/components/icons/ChevronDown.svelte';

	const i18n: any = getContext('i18n');

	export let show = false;
	export let referralUsers: any[] = [];

	// show 변수가 변경될 때 실행되는 감시자 추가
	$: if (!show) {
		// 모달이 닫힐 때 페이지 번호를 1로 초기화
		currentPage = 1;
	}

	let isLoading = false;
	let searchTimeout: NodeJS.Timeout;

	let sortKey: string = 'created_at';
	let sortOrder: 'asc' | 'desc' = 'asc';
	let currentPage = 1;
	let searchQuery = '';
	let totalPages = 1;
	let itemsPerPage = 10;
	let totalUsers = 0;

	// 빈 행을 계산하는 함수
	function getEmptyRowCount(): number {
		// 항상 10개의 행을 표시하기 위해 필요한 빈 행의 개수 계산
		return Math.max(0, itemsPerPage - referralUsers.length);
	}

	// 테이블 높이를 계산하는 함수
	function getTableHeight(): number {
		// 행 높이 42px * 항목 수 + 헤더 높이
		return itemsPerPage * 42 + 42;
	}

	// 디바운스된 검색 함수
	function debouncedSearch(value: string) {
		clearTimeout(searchTimeout);
		searchTimeout = setTimeout(() => {
			searchQuery = value;
			currentPage = 1; // 검색 시 첫 페이지로 초기화
			loadUsers();
		}, 500);
	}

	// 사용자 목록 로드
	async function loadUsers(): Promise<void> {
		if (!show) return;
		
		isLoading = true;
		try {
			const response = await getUsers(
				localStorage.token,
				searchQuery,
				sortKey,
				sortOrder,
				currentPage,
				itemsPerPage
			);
			referralUsers = response.users || [];
			totalUsers = response.total || 0;
			totalPages = Math.ceil(totalUsers / itemsPerPage);
		} catch (error) {
			console.error('Failed to load users:', error);
			toast.error('Failed to load users');
		} finally {
			isLoading = false;
		}
	}

	// show가 true로 변경될 때만 데이터 로드
	$: if (show) {
		loadUsers();
	}

	function setSortKey(key: string): void {
		if (sortKey === key) {
			sortOrder = sortOrder === 'asc' ? 'desc' : 'asc';
		} else {
			sortKey = key;
			sortOrder = 'asc';
		}
		currentPage = 1; // 정렬 변경 시 첫 페이지로 초기화
		loadUsers();
	}

	// 페이지 변경 함수
	function goToPage(page: number): void {
		if (page < 1 || page > totalPages || page === currentPage) return;
		currentPage = page;
		loadUsers();
	}

	// 페이지 번호 배열 생성
	function getPageNumbers(): number[] {
		const pageNumbers: number[] = [];
		const maxVisiblePages = 5;
		
		let startPage = Math.max(1, currentPage - Math.floor(maxVisiblePages / 2));
		let endPage = startPage + maxVisiblePages - 1;
		
		if (endPage > totalPages) {
			endPage = totalPages;
			startPage = Math.max(1, endPage - maxVisiblePages + 1);
		}
		
		for (let i = startPage; i <= endPage; i++) {
			pageNumbers.push(i);
		}
		
		return pageNumbers;
	}

	// 매니저 상태 토글
	async function handleToggleManager(user: any): Promise<void> {
		try {
			await updateUserById(localStorage.token, user.id, {
				...user,
				is_manager: !user.is_manager,
				password: ''  // password는 빈 문자열로 전달하여 undefined로 처리되도록 함
			});
			
			// 로컬 상태 업데이트
			referralUsers = referralUsers.map(u => {
				if (u.id === user.id) {
					return { ...u, is_manager: !u.is_manager };
				}
				return u;
			});
			
			toast.success(user.is_manager ? 'Manager role removed' : 'Manager role added');
		} catch (error) {
			console.error('Failed to toggle manager status:', error);
			toast.error('Failed to update user role');
		}
	}

</script>

{#if show}
	<button
		type="button"
		class="fixed inset-0 bg-black/50 z-40"
		on:click={() => (show = false)}
		aria-label="Close modal"
	/>
	<div
		class="fixed left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 z-50 w-full max-h-[90vh] max-w-4xl bg-white dark:bg-gray-900 rounded-lg shadow-lg flex flex-col"
	>
		<div class="p-3 md:p-6 border-b border-gray-200 dark:border-gray-700">
			<div class="flex justify-between items-center">
				<h2 class="text-lg md:text-xl font-semibold dark:text-white">{'GFC Management'}</h2>
				<button
					class="text-gray-500 hover:text-gray-700 dark:text-gray-400 dark:hover:text-gray-200"
					on:click={() => (show = false)}
					aria-label="Close"
				>
					<svg class="w-6 h-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
						<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" />
					</svg>
				</button>
			</div>

			<div class="mt-4">
				<input
					type="text"
					on:input={(e) => debouncedSearch(e.currentTarget.value)}
					placeholder={'Search users...'}
					class="w-full px-4 py-2 border rounded-lg dark:bg-gray-800 dark:border-gray-700 dark:text-white"
				/>
			</div>
		</div>

		<div class="flex-1 p-3 md:px-6">
			<div class="relative h-full">
				<div class="overflow-x-auto">
					<table class="w-full text-sm text-left text-gray-500 dark:text-gray-400">
						<colgroup>
							<col class="w-[20%] hidden md:table-cell" /> <!-- Role -->
							<col class="w-[20%]" /> <!-- Name -->
							<col class="w-[20%]" /> <!-- Email -->
							<col class="w-[10%]" /> <!-- Manager -->
							<col class="w-[15%] hidden md:table-cell" /> <!-- Last Active -->
							<col class="w-[15%]" /> <!-- Created -->
						</colgroup>
						<thead class="text-xs text-gray-700 uppercase bg-gray-50 dark:bg-gray-850 dark:text-gray-400 sticky top-0 z-10">
							<tr class="dark:bg-gray-850">
								<th class="px-2 md:px-3 py-3 cursor-pointer whitespace-nowrap hidden md:table-cell bg-gray-50 dark:bg-gray-850" on:click={() => setSortKey('role')}>
									<div class="flex items-center">
										{$i18n.t('Role')}
										{#if sortKey === 'role'}
											<span class="ml-1">
												{#if sortOrder === 'asc'}
													<ChevronUp className="w-4 h-4" />
												{:else}
													<ChevronDown className="w-4 h-4" />
												{/if}
											</span>
										{/if}
									</div>
								</th>
								<th class="px-2 md:px-3 py-3 cursor-pointer whitespace-nowrap bg-gray-50 dark:bg-gray-850" on:click={() => setSortKey('name')}>
									<div class="flex items-center">
										{$i18n.t('Name')}
										{#if sortKey === 'name'}
											<span class="ml-1">
												{#if sortOrder === 'asc'}
													<ChevronUp className="w-4 h-4" />
												{:else}
													<ChevronDown className="w-4 h-4" />
												{/if}
											</span>
										{/if}
									</div>
								</th>
								<th class="px-2 md:px-3 py-3 cursor-pointer whitespace-nowrap bg-gray-50 dark:bg-gray-850" on:click={() => setSortKey('email')}>
									<div class="flex items-center">
										{$i18n.t('Email')}
										{#if sortKey === 'email'}
											<span class="ml-1">
												{#if sortOrder === 'asc'}
													<ChevronUp className="w-4 h-4" />
												{:else}
													<ChevronDown className="w-4 h-4" />
												{/if}
											</span>
										{/if}
									</div>
								</th>
								<th class="px-2 md:px-3 py-3 cursor-pointer whitespace-nowrap bg-gray-50 dark:bg-gray-850" on:click={() => setSortKey('is_manager')}>
									<div class="flex items-center">
										{'GFC'}
										{#if sortKey === 'is_manager'}
											<span class="ml-1">
												{#if sortOrder === 'asc'}
													<ChevronUp className="w-4 h-4" />
												{:else}
													<ChevronDown className="w-4 h-4" />
												{/if}
											</span>
										{/if}
									</div>
								</th>
								<th class="px-2 md:px-3 py-3 cursor-pointer whitespace-nowrap bg-gray-50 dark:bg-gray-850 hidden md:table-cell" on:click={() => setSortKey('last_active_at')}>
									<div class="flex items-center">
										{$i18n.t('Last Active')}
										{#if sortKey === 'last_active_at'}
											<span class="ml-1">
												{#if sortOrder === 'asc'}
													<ChevronUp className="w-4 h-4" />
												{:else}
													<ChevronDown className="w-4 h-4" />
												{/if}
											</span>
										{/if}
									</div>
								</th>
								<th class="px-2 md:px-3 py-3 cursor-pointer whitespace-nowrap bg-gray-50 dark:bg-gray-850" on:click={() => setSortKey('created_at')}>
									<div class="flex items-center">
										{$i18n.t('Created')}
										{#if sortKey === 'created_at'}
											<span class="ml-1">
												{#if sortOrder === 'asc'}
													<ChevronUp className="w-4 h-4" />
												{:else}
													<ChevronDown className="w-4 h-4" />
												{/if}
											</span>
										{/if}
									</div>
								</th>
							</tr>
						</thead>
					</table>
				</div>
				<div class="overflow-y-auto max-h-[calc(90vh-16rem-3.5rem)]" style="min-height: {getTableHeight()}px;">
					{#if isLoading}
						<div class="absolute inset-0 flex justify-center items-center bg-white/80 dark:bg-gray-900/80 z-10">
							<div class="animate-spin rounded-full h-8 w-8 border-b-2 border-gray-900 dark:border-white"></div>
						</div>
					{/if}
					<table class="w-full text-sm text-left text-gray-500 dark:text-gray-400" style="min-height: {getTableHeight()}px;">
						<colgroup>
							<col class="w-[20%] hidden md:table-cell" /> <!-- Role -->
							<col class="w-[20%]" /> <!-- Name -->
							<col class="w-[20%]" /> <!-- Email -->
							<col class="w-[10%]" /> <!-- Manager -->
							<col class="w-[15%] hidden md:table-cell" /> <!-- Last Active -->
							<col class="w-[15%]" /> <!-- Created -->
						</colgroup>
						<tbody class="dark:text-gray-400">
							{#if referralUsers.length === 0}
								<tr class="bg-white dark:bg-gray-900">
									<td colspan="6" class="px-3 py-4 text-center text-gray-500 dark:text-gray-400">
										{$i18n.t('No users found')}
									</td>
								</tr>
								<!-- 빈 행을 추가하여 총 itemsPerPage행으로 유지 -->
								{#each Array(itemsPerPage - 1) as _, i}
									<tr class="bg-white dark:bg-gray-900 h-[42px] border-none">
										<td colspan="6" class="px-3 border-0"></td>
									</tr>
								{/each}
							{:else}
								{#each referralUsers as user (user.id)}
									<tr class="bg-white dark:bg-gray-900 dark:border-gray-850 text-xs hover:bg-gray-50 dark:hover:bg-gray-850 h-[42px]">
										<td class="px-2 md:px-3 py-2 min-w-[5rem] md:min-w-[7rem] md:w-28 hidden md:table-cell">
											<Badge
												type={user.role === 'admin' ? 'info' : user.role === 'user' ? 'success' : 'muted'}
												content={$i18n.t(user.role)}
											/>
										</td>
										<td class="px-2 md:px-3 py-2 truncate max-w-[100px] md:max-w-none">{user.name}</td>
										<td class="px-2 md:px-3 py-2 truncate max-w-[150px]">{user.email}</td>
										<td class="px-2 md:px-3 py-2 text-center">
											<button
												class="w-full"
												on:click={() => handleToggleManager(user)}
											>
												<Badge
													type={user.is_manager ? 'success' : 'muted'}
													content={user.is_manager ? 'Yes' : 'No'}
												/>
											</button>
										</td>
										<td class="px-2 md:px-3 py-2 whitespace-nowrap text-xs hidden md:table-cell">
											{dayjs(user.last_active_at * 1000).fromNow()}
										</td>
										<td class="px-2 md:px-3 py-2 whitespace-nowrap text-xs">
											{dayjs(user.created_at * 1000).format('LL')}
										</td>
									</tr>
								{/each}
								
								<!-- 필요한 만큼 빈 행 추가 - 분할선 없이 -->
								{#each Array(Math.max(0, itemsPerPage - referralUsers.length)) as _, i}
									<tr class="bg-white dark:bg-gray-900 h-[42px] border-none">
										<td colspan="6" class="px-3 border-0"></td>
									</tr>
								{/each}
							{/if}
						</tbody>
					</table>
				</div>
				<!-- Pagination -->
				{#if totalPages > 1}
					<div class="mt-4 flex justify-center items-center space-x-3 text-sm">
						<button
							class="p-1.5 rounded-md bg-gray-50 dark:bg-gray-800 text-gray-700 dark:text-gray-300 hover:bg-gray-100 dark:hover:bg-gray-750 transition-colors duration-200 disabled:opacity-40 disabled:hover:bg-gray-50 dark:disabled:hover:bg-gray-800 flex items-center justify-center"
							on:click={() => goToPage(1)}
							disabled={currentPage === 1}
							aria-label="First page"
						>
							<svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
								<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M11 19l-7-7 7-7m8 14l-7-7 7-7" />
							</svg>
						</button>
						
						<button
							class="p-1.5 rounded-md bg-gray-50 dark:bg-gray-800 text-gray-700 dark:text-gray-300 hover:bg-gray-100 dark:hover:bg-gray-750 transition-colors duration-200 disabled:opacity-40 disabled:hover:bg-gray-50 dark:disabled:hover:bg-gray-800"
							on:click={() => goToPage(currentPage - 1)}
							disabled={currentPage === 1}
							aria-label="Previous page"
						>
							<svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
								<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 19l-7-7 7-7" />
							</svg>
						</button>
						
						<div class="flex space-x-1.5">
							{#each getPageNumbers() as page}
								<button
									class="min-w-[2rem] h-8 px-2 rounded-md flex items-center justify-center font-medium transition-colors duration-200 {currentPage === page ? 'bg-white dark:bg-gray-700 text-blue-600 dark:text-blue-400 border border-blue-500 dark:border-blue-400' : 'bg-gray-50 dark:bg-gray-800 text-gray-700 dark:text-gray-300 hover:bg-gray-100 dark:hover:bg-gray-750'}"
									on:click={() => goToPage(page)}
									aria-label={`Page ${page}`}
									aria-current={currentPage === page ? 'page' : undefined}
								>
									{page}
								</button>
							{/each}
						</div>
						
						<button
							class="p-1.5 rounded-md bg-gray-50 dark:bg-gray-800 text-gray-700 dark:text-gray-300 hover:bg-gray-100 dark:hover:bg-gray-750 transition-colors duration-200 disabled:opacity-40 disabled:hover:bg-gray-50 dark:disabled:hover:bg-gray-800"
							on:click={() => goToPage(currentPage + 1)}
							disabled={currentPage === totalPages}
							aria-label="Next page"
						>
							<svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
								<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7" />
							</svg>
						</button>
						
						<button
							class="p-1.5 rounded-md bg-gray-50 dark:bg-gray-800 text-gray-700 dark:text-gray-300 hover:bg-gray-100 dark:hover:bg-gray-750 transition-colors duration-200 disabled:opacity-40 disabled:hover:bg-gray-50 dark:disabled:hover:bg-gray-800 flex items-center justify-center"
							on:click={() => goToPage(totalPages)}
							disabled={currentPage === totalPages}
							aria-label="Last page"
						>
							<svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
								<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 5l7 7-7 7m-8-14l7 7-7 7" />
							</svg>
						</button>
						
						<span class="ml-2 px-2 py-1 rounded bg-gray-50 dark:bg-gray-800 text-gray-600 dark:text-gray-400 text-xs">
							{(currentPage - 1) * itemsPerPage + 1}-{Math.min(currentPage * itemsPerPage, totalUsers)} / {totalUsers}
						</span>
					</div>
				{/if}
			</div>
		</div>
	</div>
{/if}


