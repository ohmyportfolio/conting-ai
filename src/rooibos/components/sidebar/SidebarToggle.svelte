<script lang="ts">
	import { showSidebar, isApp } from '$lib/stores';

	export let className: string = '';
</script>

<!-- 사이드바 토글 버튼 호버 영역 -->
{#if $showSidebar}
	<!-- 사이드바 닫기 버튼 (사이드바 오른쪽 가장자리) -->
	<div
		class="fixed top-0 bottom-0 z-60 w-4 sidebar-toggle-hover-area {className}"
		style="left: {$isApp ? 'calc(4.5rem + 260px)' : '260px'}"
	>
		<button
			class="absolute top-1/2 left-1/2 transform -translate-x-1/2 -translate-y-1/2 sidebar-edge-toggle-button opacity-0 hover:opacity-100 transition-opacity duration-200"
			on:click={() => {
				showSidebar.set(!$showSidebar);
			}}
			title="사이드바 닫기"
		>
			<svg
				xmlns="http://www.w3.org/2000/svg"
				fill="none"
				viewBox="0 0 24 24"
				stroke-width="2"
				stroke="currentColor"
				class="size-4 text-gray-500 dark:text-gray-400"
			>
				<path
					stroke-linecap="round"
					stroke-linejoin="round"
					d="M15.75 19.5L8.25 12l7.5-7.5"
				/>
			</svg>
		</button>
	</div>
{:else}
	<!-- 사이드바 열기 버튼 (화면 왼쪽 가장자리) -->
	<div
		class="fixed top-0 bottom-0 z-60 w-4 sidebar-toggle-hover-area {className}"
		style="left: {$isApp ? '4.5rem' : '0px'}"
	>
		<button
			class="absolute top-1/2 left-1/2 transform -translate-x-1/2 -translate-y-1/2 sidebar-edge-toggle-button opacity-0 hover:opacity-100 transition-opacity duration-200"
			on:click={() => {
				showSidebar.set(!$showSidebar);
			}}
			title="사이드바 열기"
		>
			<svg
				xmlns="http://www.w3.org/2000/svg"
				fill="none"
				viewBox="0 0 24 24"
				stroke-width="2"
				stroke="currentColor"
				class="size-4 text-gray-500 dark:text-gray-400"
			>
				<path
					stroke-linecap="round"
					stroke-linejoin="round"
					d="M8.25 4.5l7.5 7.5-7.5 7.5"
				/>
			</svg>
		</button>
	</div>
{/if}
