<script lang="ts">
    import { createEventDispatcher, tick, getContext, onMount } from 'svelte';
    import { toast } from 'svelte-sonner';
    import Fuse from 'fuse.js';
    import { getDriveFiles } from '$rooibos/apis/files/drive';
    import { removeLastWordFromString } from '$lib/utils';

    const i18n = getContext('i18n');
    const dispatch = createEventDispatcher();

    export let prompt = '';
    export let command = '';

    let selectedIdx = 0;
    let loading = false;
    let files = [];
    let fuse = null;
    let filteredFiles = [];

    // Pagination state
    let currentPage = 1;
    let pageSize = 10;
    let totalPages = 1;
    let totalFiles = 0;

    // Search state
    let searchQuery = '';
    let searchTimeout: NodeJS.Timeout | null = null;

    // Filter files based on command input
    $: if (fuse && command) {
        filteredFiles = command.slice(1)
            ? fuse.search(command).map((e) => e.item)
            : files;
    }

    // Reset selected index when command changes
    $: if (command) {
        selectedIdx = 0;
    }

    // Navigation methods
    export const selectUp = () => {
        selectedIdx = Math.max(0, selectedIdx - 1);
    };

    export const selectDown = () => {
        selectedIdx = Math.min(selectedIdx + 1, filteredFiles.length - 1);
    };

    // Handle file selection
    const confirmSelect = async (file) => {
        dispatch('select', {
            id: file.id,
            name: file.name || file.meta?.name,
            description: `Drive file - ${file.name || file.meta?.name}`,
            type: 'file',
            meta: {
                ...file.meta,
                name: file.name || file.meta?.name,
                drive_file: true
            }
        });

        prompt = removeLastWordFromString(prompt, command);
        const chatInputElement = document.getElementById('chat-input');

        await tick();
        chatInputElement?.focus();
        await tick();
    };

    // Load files from drive with pagination and search
    const loadFiles = async (page = 1, query = null) => {
        try {
            loading = true;
            const response = await getDriveFiles(localStorage.token, null, query, page, pageSize);

            // Debug log
            console.log('Drive API response:', response);

            files = response.files.map(file => ({
                ...file,
                name: file.name || file.meta?.name,
                description: `Drive file - ${file.name || file.meta?.name}`,
                type: 'file'
            }));

            // Update pagination state
            totalFiles = response.pagination.total;
            totalPages = response.pagination.total_pages;
            currentPage = response.pagination.page;

            // Initialize Fuse for search
            fuse = new Fuse(files, {
                keys: ['name', 'description']
            });

            // Update filtered files
            filteredFiles = command.slice(1) && fuse
                ? fuse.search(command).map((e) => e.item)
                : files;

            loading = false;
        } catch (error) {
            console.error('Error loading drive files:', error);
            toast.error(error instanceof Error ? error.message : 'Failed to load drive files');
            loading = false;
        }
    };

    // Handle search input
    const handleSearch = (event) => {
        const query = event.target.value;
        searchQuery = query;

        // Debounce search to avoid too many API calls
        if (searchTimeout) {
            clearTimeout(searchTimeout);
        }

        searchTimeout = setTimeout(() => {
            loadFiles(1, query || null);
        }, 300);
    };

    // Handle page change
    const goToPage = (page) => {
        if (page < 1 || page > totalPages || page === currentPage) return;
        loadFiles(page, searchQuery || null);
    };

    // Load files on component mount
    onMount(() => {
        loadFiles();
    });

    const decodeString = (str: string) => {
        try {
            return decodeURIComponent(str);
        } catch (e) {
            return str;
        }
    };
</script>

<div
    id="commands-container"
    class="px-2 mb-2 text-left w-full absolute bottom-0 left-0 right-0 z-10"
>
    <div class="flex w-full rounded-xl border border-gray-100 dark:border-gray-850">
        <div class="flex flex-col w-full rounded-xl bg-white dark:bg-gray-900 dark:text-gray-100">
            <!-- Search input -->
            <div class="px-3 py-2 border-b border-gray-100 dark:border-gray-800">
                <input
                    type="text"
                    placeholder="Search files..."
                    class="w-full px-3 py-1.5 rounded-lg border border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-800 text-gray-900 dark:text-gray-100 focus:outline-none focus:ring-2 focus:ring-blue-500"
                    value={searchQuery}
                    on:input={handleSearch}
                />
            </div>

            {#if loading}
                <div class="flex justify-center items-center p-4">
                    <div class="animate-spin rounded-full h-6 w-6 border-b-2 border-blue-500"></div>
                </div>
            {:else if files.length === 0}
                <div class="p-4 text-center text-gray-500 dark:text-gray-400">
                    No drive files found. Please upload files to your drive first.
                </div>
            {:else}
                <div
                    class="m-1 overflow-y-auto p-1 rounded-r-xl space-y-0.5 scrollbar-hidden max-h-60"
                    id="command-options-container"
                >
                    {#each filteredFiles as file, idx}
                        <button
                            class="px-3 py-1.5 rounded-xl w-full text-left flex justify-between items-center {idx === selectedIdx
                                ? 'bg-gray-50 dark:bg-gray-850 dark:text-gray-100 selected-command-option-button'
                                : ''}"
                            type="button"
                            on:click={() => {
                                confirmSelect(file);
                            }}
                            on:mousemove={() => {
                                selectedIdx = idx;
                            }}
                        >
                            <div>
                                <div class="font-medium text-black dark:text-gray-100 flex items-center gap-1">
                                    <div
                                        class="bg-blue-500/20 text-blue-700 dark:text-blue-200 rounded-sm uppercase text-xs font-bold px-1 shrink-0"
                                    >
                                        Drive
                                    </div>

                                    <div class="line-clamp-1">
                                        {decodeString(file?.name)}
                                    </div>
                                </div>

                                <div class="text-xs text-gray-600 dark:text-gray-100 line-clamp-1">
                                    {file?.description}
                                </div>
                            </div>
                        </button>
                    {/each}
                </div>

                <!-- Pagination controls -->
                {#if totalPages > 1}
                    <div class="px-3 py-2 border-t border-gray-100 dark:border-gray-800 flex justify-between items-center">
                        <button
                            class="px-2 py-1 rounded text-sm {currentPage === 1 ? 'text-gray-400 cursor-not-allowed' : 'text-blue-500 hover:bg-blue-50 dark:hover:bg-gray-800'}"
                            disabled={currentPage === 1}
                            on:click={() => goToPage(currentPage - 1)}
                        >
                            Previous
                        </button>

                        <span class="text-sm text-gray-600 dark:text-gray-300">
                            Page {currentPage} of {totalPages}
                        </span>

                        <button
                            class="px-2 py-1 rounded text-sm {currentPage === totalPages ? 'text-gray-400 cursor-not-allowed' : 'text-blue-500 hover:bg-blue-50 dark:hover:bg-gray-800'}"
                            disabled={currentPage === totalPages}
                            on:click={() => goToPage(currentPage + 1)}
                        >
                            Next
                        </button>
                    </div>
                {/if}
            {/if}
        </div>
    </div>
</div>
