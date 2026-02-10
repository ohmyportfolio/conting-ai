<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { page } from '$app/stores';

	let errorCode = '';
	let errorMessage = '';

	onMount(() => {
		// URL 파라미터에서 에러 정보 가져오기
		const url = new URL(window.location.href);
		errorCode = url.searchParams.get('code') || '';
		errorMessage = url.searchParams.get('message') || '구독 처리 중 오류가 발생했습니다.';
	});
</script>

<div class="flex-1 flex items-center justify-center">
	<div class="w-full max-w-md mx-auto bg-white dark:bg-gray-800 rounded-lg shadow-md p-6">
		<div class="flex flex-col items-center justify-center py-8">
			<svg
				xmlns="http://www.w3.org/2000/svg"
				class="w-16 h-16 text-red-500"
				viewBox="0 0 20 20"
				fill="currentColor"
			>
				<path
					fill-rule="evenodd"
					d="M10 18a8 8 0 100-16 8 8 0 000 16zM8.707 7.293a1 1 0 00-1.414 1.414L8.586 10l-1.293 1.293a1 1 0 101.414 1.414L10 11.414l1.293 1.293a1 1 0 001.414-1.414L11.414 10l1.293-1.293a1 1 0 00-1.414-1.414L10 8.586 8.707 7.293z"
					clip-rule="evenodd"
				/>
			</svg>
			<h2 class="mt-4 text-xl font-semibold text-gray-800 dark:text-white">구독 실패</h2>
			<p class="mt-2 text-gray-600 dark:text-gray-400">{errorMessage}</p>
			{#if errorCode}
				<p class="mt-1 text-sm text-gray-500 dark:text-gray-400">오류 코드: {errorCode}</p>
			{/if}
			<button
				on:click={() => goto('/')}
				class="mt-6 px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2"
			>
				메인 페이지로 돌아가기
			</button>
		</div>
	</div>
</div>
