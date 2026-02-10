<script>
	import { toast } from 'svelte-sonner';
	import { page } from '$app/stores';
	import { onMount, getContext } from 'svelte';
	import { goto } from '$app/navigation';
	import { WEBUI_NAME } from '$lib/stores';
	import Spinner from '$lib/components/common/Spinner.svelte';
	import { WEBUI_API_BASE_URL } from '$lib/constants';

	const i18n = getContext('i18n');

	let newPassword = '';
	let confirmPassword = '';
	let isSubmitting = false;
	let isComplete = false;
	let token = '';

	onMount(() => {
		token = $page.params.token;
		
		// Validate token format (basic check)
		if (!token || token.length < 10) {
			toast.error('유효하지 않거나 만료된 재설정 토큰입니다');
			setTimeout(() => goto('/auth'), 3000);
		}
	});

	const resetPassword = async () => {
		if (!newPassword) {
			toast.error('새 비밀번호를 입력해주세요');
			return;
		}

		if (newPassword.length < 8) {
			toast.error('비밀번호는 최소 8자 이상이어야 합니다');
			return;
		}

		if (newPassword !== confirmPassword) {
			toast.error('비밀번호가 일치하지 않습니다');
			return;
		}

		isSubmitting = true;

		try {
			const response = await fetch(`${WEBUI_API_BASE_URL}/rooibos/auth/reset-password/reset`, {
				method: 'POST',
				headers: {
					'Content-Type': 'application/json'
				},
				body: JSON.stringify({
					token,
					newPassword: newPassword
				})
			});

			if (response.ok) {
				isComplete = true;
				toast.success('비밀번호가 성공적으로 재설정되었습니다');
			} else {
				const data = await response.json();
				toast.error(data.detail || '비밀번호 재설정에 실패했습니다');
			}
		} catch (error) {
			toast.error('오류가 발생했습니다. 다시 시도해주세요.');
			console.error(error);
		} finally {
			isSubmitting = false;
		}
	};

	const goToLogin = () => {
		goto('/auth');
	};
</script>

<svelte:head>
	<title>비밀번호 재설정 - {$WEBUI_NAME}</title>
</svelte:head>

<div class="flex min-h-screen w-full items-center justify-center bg-white dark:bg-black text-black dark:text-white">
	<div class="w-full max-w-md p-8">
		<div class="mb-8 text-center">
			<h1 class="text-2xl font-medium">
				{#if isComplete}
					비밀번호 재설정 완료
				{:else}
					비밀번호 재설정
				{/if}
			</h1>
			<p class="mt-2 text-sm text-gray-500 dark:text-gray-400">
				{#if isComplete}
					비밀번호가 변경되었습니다
				{:else}
					아래에 새 비밀번호를 입력하세요
				{/if}
			</p>
		</div>

		{#if !isComplete}
			<form
				on:submit|preventDefault={resetPassword}
				class="flex flex-col space-y-4"
			>
				<div>
					<label for="new-password" class="text-sm font-medium mb-1 block"
						>새 비밀번호</label
					>
					<input
						id="new-password"
						type="password"
						bind:value={newPassword}
						placeholder="새 비밀번호 입력"
						class="w-full rounded-md border border-gray-300 dark:border-gray-700 bg-transparent px-4 py-2 text-sm"
						required
					/>
					<p class="text-xs text-gray-500 dark:text-gray-400 mt-1">
						최소 8자 이상이어야 합니다
					</p>
				</div>

				<div>
					<label for="confirm-password" class="text-sm font-medium mb-1 block"
						>비밀번호 확인</label
					>
					<input
						id="confirm-password"
						type="password"
						bind:value={confirmPassword}
						placeholder="새 비밀번호 확인"
						class="w-full rounded-md border border-gray-300 dark:border-gray-700 bg-transparent px-4 py-2 text-sm"
						required
					/>
				</div>

				<button
					type="submit"
					class="bg-gray-700/5 hover:bg-gray-700/10 dark:bg-gray-100/5 dark:hover:bg-gray-100/10 dark:text-gray-300 dark:hover:text-white transition rounded-full font-medium text-sm py-2.5 mt-2"
					disabled={isSubmitting}
				>
					{#if isSubmitting}
						<span class="flex items-center justify-center">
							<Spinner />
							<span class="ml-2">업데이트 중...</span>
						</span>
					{:else}
						비밀번호 재설정
					{/if}
				</button>
			</form>
		{:else}
			<div class="flex flex-col space-y-4 text-center">
				<div class="py-4">
					<svg
						xmlns="http://www.w3.org/2000/svg"
						class="mx-auto h-16 w-16 text-green-500"
						fill="none"
						viewBox="0 0 24 24"
						stroke="currentColor"
					>
						<path
							stroke-linecap="round"
							stroke-linejoin="round"
							stroke-width="2"
							d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"
						/>
					</svg>
				</div>
				<p class="text-lg">
					비밀번호 재설정 성공
				</p>
				<p class="text-sm text-gray-500 dark:text-gray-400">
					비밀번호가 성공적으로 재설정되었습니다
				</p>
				<button
					type="button"
					class="bg-gray-700/5 hover:bg-gray-700/10 dark:bg-gray-100/5 dark:hover:bg-gray-100/10 dark:text-gray-300 dark:hover:text-white transition rounded-full font-medium text-sm py-2.5 mt-4"
					on:click={goToLogin}
				>
					로그인으로 이동
				</button>
			</div>
		{/if}
	</div>
</div> 