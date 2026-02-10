<script>
	import { toast } from 'svelte-sonner';
	import { onMount, getContext } from 'svelte';
	import { goto } from '$app/navigation';
	import { page } from '$app/stores';
	import { WEBUI_NAME } from '$lib/stores';
	import Spinner from '$lib/components/common/Spinner.svelte';
	import { WEBUI_API_BASE_URL } from '$lib/constants';
	import { findUserByEmail } from '$rooibos/apis/company/company';

	const i18n = getContext('i18n');

	let email = '';
	let isSubmitting = false;
	let step = 'request'; // 'request' or 'success'

	const requestReset = async () => {
		if (!email) {
			toast.error('이메일 주소를 입력해주세요');
			return;
		}

		isSubmitting = true;

		const user = await findUserByEmail(email);
		if (!user) {
			toast.error('사용자를 찾을 수 없습니다');
			isSubmitting = false;
			return;
		}

		try {
			const response = await fetch(`${WEBUI_API_BASE_URL}/rooibos/auth/reset-password/request`, {
				method: 'POST',
				headers: {
					'Content-Type': 'application/json'
				},
				body: JSON.stringify({ 
					email,
					userId: user.data.id 
				})
			});

			if (response.ok) {
				step = 'success';
			} else {
				const data = await response.json();
				toast.error(data.detail || '재설정 이메일 발송에 실패했습니다');
			}
		} catch (error) {
			toast.error('오류가 발생했습니다. 다시 시도해주세요.');
			console.error(error);
		} finally {
			isSubmitting = false;
		}
	};

	const goBack = () => {
		goto('/auth');
	};
</script>

<svelte:head>
	<title>비밀번호 재설정 - {$WEBUI_NAME}</title>
</svelte:head>

<div class="flex min-h-screen w-full items-center justify-center bg-white dark:bg-black text-black dark:text-white">
	<div class="w-full max-w-md p-8">
		<div class="mb-8 text-center">
			<h1 class="text-2xl font-medium">비밀번호 재설정</h1>
			<p class="mt-2 text-sm text-gray-500 dark:text-gray-400">
				{#if step === 'request'}
					재설정 링크를 받을 이메일 주소를 입력하세요
				{:else}
					이메일을 확인하세요
				{/if}
			</p>
		</div>

		{#if step === 'request'}
			<form
				on:submit|preventDefault={requestReset}
				class="flex flex-col space-y-4"
			>
				<div>
					<label for="email" class="text-sm font-medium mb-1 block">이메일</label>
					<input
						id="email"
						type="email"
						bind:value={email}
						placeholder="이메일 주소 입력"
						class="w-full rounded-md border border-gray-300 dark:border-gray-700 bg-transparent px-4 py-2 text-sm"
						required
					/>
				</div>

				<button
					type="submit"
					class="bg-gray-700/5 hover:bg-gray-700/10 dark:bg-gray-100/5 dark:hover:bg-gray-100/10 dark:text-gray-300 dark:hover:text-white transition rounded-full font-medium text-sm py-2.5"
					disabled={isSubmitting}
				>
					{#if isSubmitting}
						<span class="flex items-center justify-center">
							<Spinner />
							<span class="ml-2">전송 중...</span>
						</span>
					{:else}
						링크 전송
					{/if}
				</button>

				<button
					type="button"
					class="text-sm text-center mt-4 text-gray-500 hover:text-gray-700 dark:text-gray-400 dark:hover:text-gray-200"
					on:click={goBack}
				>
					로그인으로 돌아가기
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
					비밀번호 재설정 이메일 전송 완료
				</p>
				<p class="text-sm text-gray-500 dark:text-gray-400">
					<span class="font-medium">{email}</span>으로 이메일을 전송했습니다
				</p>
				<p class="text-sm text-gray-500 dark:text-gray-400">
					받은 편지함을 확인하고 비밀번호 재설정 안내를 따라주세요
				</p>
				<button
					type="button"
					class="bg-gray-700/5 hover:bg-gray-700/10 dark:bg-gray-100/5 dark:hover:bg-gray-100/10 dark:text-gray-300 dark:hover:text-white transition rounded-full font-medium text-sm py-2.5 mt-4"
					on:click={goBack}
				>
					로그인으로 돌아가기
				</button>
			</div>
		{/if}
	</div>
</div> 