<script lang="ts">
	import { DropdownMenu } from 'bits-ui';
	import { flyAndScale } from '$lib/utils/transitions';
	import { getContext, createEventDispatcher } from 'svelte';

	const dispatch = createEventDispatcher();

	import Dropdown from '$lib/components/common/Dropdown.svelte';
	import Tooltip from '$lib/components/common/Tooltip.svelte';
	import FunctionKey from '$rooibos/components/icons/FunctionKey.svelte';
	import Hash from '$rooibos/components/icons/Hash.svelte';
	import AtSymbol from '$rooibos/components/icons/AtSymbol.svelte';
	import ForwardSlash from '$rooibos/components/icons/ForwardSlash.svelte';
	import DollarSign from '$rooibos/components/icons/DollarSign.svelte';
	import Escape from '$rooibos/components/icons/Escape.svelte';
	import { rooibosConfig } from '$rooibos/stores';

	export let prompt = '';
	export let files = [];
	export let onClose: Function = () => {};

	let show = false;

	// Function to handle keyboard shortcut actions
	const handleSlashCommand = () => {
		prompt = prompt + '/';
		show = false;
		focusChatInput();
	};

	const handleHashCommand = () => {
		prompt = prompt + '#';
		show = false;
		focusChatInput();
	};

	const handleAtCommand = () => {
		prompt = prompt + '@';
		show = false;
		focusChatInput();
	};

	const handleDollarCommand = () => {
		prompt = prompt + '$';
		show = false;
		focusChatInput();
	};

	const handleEscape = () => {
		dispatch('escape');
		show = false;
		focusChatInput();
	};

	const focusChatInput = () => {
		setTimeout(() => {
			const chatInput = document.getElementById('chat-input');
			chatInput?.focus();
		}, 0);
	};
</script>

<Dropdown
	bind:show
	on:change={(e) => {
		if (e.detail === false) {
			onClose();
		}
	}}
>
	<Tooltip content="커맨드">
		<button
			class="bg-transparent hover:bg-gray-100 text-gray-800 dark:text-white dark:hover:bg-gray-800 transition rounded-full p-1.5 outline-hidden focus:outline-hidden"
			type="button"
			aria-label="커맨드"
		>
			<FunctionKey className="size-5" />
		</button>
	</Tooltip>

	<div slot="content">
		<DropdownMenu.Content
			class="w-full max-w-[280px] rounded-xl px-1 py-1 border border-gray-300/30 dark:border-gray-700/50 z-50 bg-white dark:bg-gray-850 dark:text-white shadow-sm"
			sideOffset={10}
			alignOffset={-8}
			side="top"
			align="start"
			transition={flyAndScale}
		>
			<div class="px-3 py-2 text-xs text-gray-500 dark:text-gray-400 font-medium">
				명령어 접두사
			</div>

			<DropdownMenu.Item
				class="flex gap-2 items-center px-3 py-2 text-sm font-medium cursor-pointer hover:bg-gray-50 dark:hover:bg-gray-800 rounded-xl"
				on:click={handleSlashCommand}
			>
				<ForwardSlash className="size-4" />
				<div class="flex-1 line-clamp-1">프롬프트</div>
				<div class="text-xs text-gray-500 dark:text-gray-400">/</div>
			</DropdownMenu.Item>

			<DropdownMenu.Item
				class="flex gap-2 items-center px-3 py-2 text-sm font-medium cursor-pointer hover:bg-gray-50 dark:hover:bg-gray-800 rounded-xl"
				on:click={handleHashCommand}
			>
				<Hash className="size-4" />
				<div class="flex-1 line-clamp-1">지식</div>
				<div class="text-xs text-gray-500 dark:text-gray-400">#</div>
			</DropdownMenu.Item>

			<DropdownMenu.Item
				class="flex gap-2 items-center px-3 py-2 text-sm font-medium cursor-pointer hover:bg-gray-50 dark:hover:bg-gray-800 rounded-xl"
				on:click={handleAtCommand}
			>
				<AtSymbol className="size-4" />
				<div class="flex-1 line-clamp-1">모델</div>
				<div class="text-xs text-gray-500 dark:text-gray-400">@</div>
			</DropdownMenu.Item>

			{#if $rooibosConfig.ENABLE_CONTENT_DRIVE === 'true' || $rooibosConfig.ENABLE_CONTENT_DRIVE === true}
				<DropdownMenu.Item
					class="flex gap-2 items-center px-3 py-2 text-sm font-medium cursor-pointer hover:bg-gray-50 dark:hover:bg-gray-800 rounded-xl"
					on:click={handleDollarCommand}
				>
					<DollarSign className="size-4" />
					<div class="flex-1 line-clamp-1">드라이브 파일</div>
					<div class="text-xs text-gray-500 dark:text-gray-400">$</div>
				</DropdownMenu.Item>
			{/if}

			<hr class="border-black/5 dark:border-white/5 my-1" />

			<DropdownMenu.Item
				class="flex gap-2 items-center px-3 py-2 text-sm font-medium cursor-pointer hover:bg-gray-50 dark:hover:bg-gray-800 rounded-xl"
				on:click={handleEscape}
			>
				<Escape className="size-4" />
				<div class="flex-1 line-clamp-1">취소</div>
				<div class="text-xs text-gray-500 dark:text-gray-400">Esc</div>
			</DropdownMenu.Item>
		</DropdownMenu.Content>
	</div>
</Dropdown>
