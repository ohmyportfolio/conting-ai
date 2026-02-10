<script lang="ts">
    import { createEventDispatcher, onMount } from 'svelte';
    import { toast } from 'svelte-sonner';
    
    import { removeLastWordFromString } from '$lib/utils';
    import DriveFileSelector from './DriveFileSelector.svelte';
    import Spinner from '$lib/components/common/Spinner.svelte';
    
    const dispatch = createEventDispatcher();
    
    export let prompt = '';
    export let files = [];
    
    let loading = false;
    let commandElement = null;
    
    export const selectUp = () => {
        commandElement?.selectUp();
    };
    
    export const selectDown = () => {
        commandElement?.selectDown();
    };
    
    let command = '';
    $: command = prompt?.split('\n').pop()?.split(' ')?.pop() ?? '';
    
    let show = false;
    $: show = command?.charAt(0) === '$';
</script>

{#if show}
    {#if !loading}
        <DriveFileSelector
            bind:this={commandElement}
            bind:prompt
            command={command.slice(1)}
            on:select={(e) => {
                console.log(e);
                if (files.find((f) => f.id === e.detail.id)) {
                    return;
                }
                
                files = [
                    ...files,
                    {
                        ...e.detail,
                        status: 'processed'
                    }
                ];
                
                dispatch('select');
            }}
        />
    {:else}
        <div
            id="commands-container"
            class="px-2 mb-2 text-left w-full absolute bottom-0 left-0 right-0 z-10"
        >
            <div class="flex w-full rounded-xl border border-gray-100 dark:border-gray-850">
                <div
                    class="max-h-60 flex flex-col w-full rounded-xl bg-white dark:bg-gray-900 dark:text-gray-100"
                >
                    <Spinner />
                </div>
            </div>
        </div>
    {/if}
{/if}
