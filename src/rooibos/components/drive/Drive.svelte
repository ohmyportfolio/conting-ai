<script lang="ts">
    import { createEventDispatcher, getContext, onMount } from 'svelte';
    import { toast } from 'svelte-sonner';
    import DriveFiles from './DriveFiles.svelte';
    // Use mock API for now until the backend is fixed
    import { uploadDriveFile, downloadDriveFile } from '$rooibos/apis/files/drive';
    import FilesOverlay from '$lib/components/chat/MessageInput/FilesOverlay.svelte';
    import { Upload, Grid, List, Search, Filter, SortAsc, FolderPlus, Download, Share2, MessageSquare } from 'lucide-svelte';
    import { writable } from 'svelte/store';
    import Tooltip from '$lib/components/common/Tooltip.svelte';
    import type { ViewMode, SortBy, SortDirection } from '$rooibos/components/drive/drive';
    import { DRIVE_CONSTANTS } from './constants';

    const dispatch = createEventDispatcher();

    export let id: string;

    // State
    let dragged = false;
    let uploading = false;
    let filesInputElement: HTMLInputElement;
    let searchQuery = '';
    let viewMode = writable<ViewMode>('grid');
    let sortBy = writable<SortBy>('name');
    let sortDirection = writable<SortDirection>('asc');
    let selectedFiles = writable<string[]>([]);
    let showUploadProgress = false;
    let uploadProgress = 0;
    let totalFiles = 0;
    let uploadedFiles = 0;
    let driveFilesComponent: DriveFiles;
    let currentPage = 1;
    let pageSize = DRIVE_CONSTANTS.DEFAULT_PAGE_SIZE;
    const pageSizeOptions = DRIVE_CONSTANTS.PAGE_SIZE_OPTIONS;

    // Handle file upload through button click
    function handleFileUploadClick() {
        if (filesInputElement) {
            filesInputElement.click();
        }
    }

    // Handle file input change
    async function handleFileInputChange(event: Event) {
        const input = event.target as HTMLInputElement;
        if (input.files && input.files.length > 0) {
            await uploadFiles(Array.from(input.files));
        }
        // Reset input value to allow uploading the same file again
        input.value = '';
    }

    // Toggle view mode between grid and list
    function toggleViewMode() {
        viewMode.update(mode => mode === 'grid' ? 'list' : 'grid');
    }

    // Change sort method
    function changeSortMethod(method: SortBy) {
        if ($sortBy === method) {
            sortDirection.update(dir => dir === 'asc' ? 'desc' : 'asc');
        } else {
            sortBy.set(method);
            sortDirection.set('asc');
        }
    }

    // Create new folder
    function createNewFolder() {
        // This would be implemented to create a new folder
        toast.info('새 폴더 기능이 곧 추가될 예정입니다.');
    }

    // Download selected files
    async function downloadSelectedFiles() {
        if ($selectedFiles.length === 0) {
            toast.error('다운로드할 파일을 선택해주세요.');
            return;
        }

        let successCount = 0;
        let errorCount = 0;

        for (const fileId of $selectedFiles) {
            try {
                const blob = await downloadDriveFile(localStorage.token, fileId);

                // Get file name from DriveFiles component
                const file = driveFilesComponent.getFileById(fileId);
                const fileName = file ? file.name : 'downloaded-file';

                // Create download link
                const url = window.URL.createObjectURL(blob);
                const a = document.createElement('a');
                a.href = url;
                a.download = fileName;
                document.body.appendChild(a);
                a.click();
                window.URL.revokeObjectURL(url);
                document.body.removeChild(a);

                successCount++;
            } catch (error) {
                console.error('Error downloading file:', error);
                errorCount++;
            }
        }

        // Show toast message with results
        if (successCount > 0) {
            toast.success(`${successCount}개의 파일이 다운로드되었습니다.`);
        }
        if (errorCount > 0) {
            toast.error(`${errorCount}개의 파일 다운로드에 실패했습니다.`);
        }
    }

    // Share selected files
    function shareSelectedFiles() {
        if ($selectedFiles.length === 0) {
            toast.error('공유할 파일을 선택해주세요.');
            return;
        }
        toast.info('파일 공유 기능이 곧 추가될 예정입니다.');
    }

    // Attach selected files to MessageInput and navigate to chat
    async function attachFilesToMessageInput() {
        if ($selectedFiles.length === 0) {
            toast.error('첨부할 파일을 선택해주세요.');
            return;
        }

        try {
            console.log("Ask AI");
        } catch (error) {
            console.error('Error attaching files to MessageInput:', error);
            toast.error('파일 첨부 중 오류가 발생했습니다.');
        }
    }

    // Upload multiple files
    async function uploadFiles(files: File[]) {
        if (!files || files.length === 0) return;

        uploading = true;
        showUploadProgress = true;
        totalFiles = files.length;
        uploadedFiles = 0;
        uploadProgress = 0;

        let successCount = 0;
        let errorCount = 0;

        for (const file of files) {
            try {
                await uploadDriveFile(localStorage.token, file, id);
                successCount++;
                uploadedFiles++;
                uploadProgress = Math.round((uploadedFiles / totalFiles) * 100);
            } catch (error) {
                console.error('Error uploading file:', error);
                errorCount++;
                uploadedFiles++;
                uploadProgress = Math.round((uploadedFiles / totalFiles) * 100);
            }
        }

        // Show toast message with results
        if (successCount > 0) {
            toast.success(`${successCount}개의 파일이 업로드되었습니다.`);
        }
        if (errorCount > 0) {
            toast.error(`${errorCount}개의 파일 업로드에 실패했습니다.`);
        }

        uploading = false;
        setTimeout(() => {
            showUploadProgress = false;
        }, 1500);

        // Refresh file list
        refreshFileList();
    }

    // Refresh the file list
    function refreshFileList() {
        if (driveFilesComponent) {
            driveFilesComponent.loadFiles();
        }
    }

    // Drag and drop handlers
    function onDragOver(e: DragEvent) {
        e.preventDefault();
        if (e.dataTransfer?.types?.includes('Files')) {
            dragged = true;
        }
    }

    function onDragLeave() {
        dragged = false;
    }

    async function onDrop(e: DragEvent) {
        e.preventDefault();
        dragged = false;

        if (e.dataTransfer?.files && e.dataTransfer.files.length > 0) {
            await uploadFiles(Array.from(e.dataTransfer.files));
        }
    }

    // Handle file click event from DriveFiles
    function handleFileClick(event: CustomEvent) {
        const file = event.detail.file;
        dispatch('fileClick', { file });
    }

    // Handle search input
    async function handleSearch() {
        if (driveFilesComponent) {
            await driveFilesComponent.searchFiles(searchQuery);
        }
    }

    // Add debounce function
    let searchTimeout: NodeJS.Timeout;
    function debounceSearch(e: Event) {
        clearTimeout(searchTimeout);
        searchTimeout = setTimeout(() => {
            if (searchQuery.trim() !== '') {
                handleSearch();
            } else {
                driveFilesComponent?.loadFiles();
            }
        }, 300);
    }

    // Handle page size change
    function handlePageSizeChange(event: Event) {
        const select = event.target as HTMLSelectElement;
        pageSize = parseInt(select.value);
        currentPage = 1; // Reset to first page when changing page size
        if (driveFilesComponent) {
            driveFilesComponent.pageSize = pageSize;
            driveFilesComponent.loadFiles(1);
        }
    }

    onMount(() => {
        // Add drag and drop event listeners
        const driveContainer = document.querySelector('.drive-container');
        if (driveContainer) {
            driveContainer.addEventListener('dragover', onDragOver as EventListener);
            driveContainer.addEventListener('dragleave', onDragLeave);
            driveContainer.addEventListener('drop', onDrop as EventListener);
        }

        return () => {
            // Clean up event listeners
            if (driveContainer) {
                driveContainer.removeEventListener('dragover', onDragOver as EventListener);
                driveContainer.removeEventListener('dragleave', onDragLeave);
                driveContainer.removeEventListener('drop', onDrop as EventListener);
            }
        };
    });
</script>

<!-- Hidden file input for file uploads -->
<input
    bind:this={filesInputElement}
    type="file"
    hidden
    multiple
    on:change={handleFileInputChange}
/>

<!-- Drag and drop overlay -->
<FilesOverlay show={dragged} />

<div class="drive-container">
    <div class="drive-toolbar">
        <div class="drive-search">
            <div class="relative">
                <input
                    type="text"
                    bind:value={searchQuery}
                    placeholder="파일 검색..."
                    class="pl-10 pr-4 py-2 w-full rounded-lg border border-gray-300 dark:border-gray-700 bg-white dark:bg-gray-800 focus:outline-none focus:ring-2 focus:ring-blue-500"
                    on:input={debounceSearch}
                />
                <div class="absolute left-3 top-2.5 text-gray-400">
                    <Search size={18} />
                </div>
            </div>
        </div>

        <div class="drive-actions flex items-center space-x-2">
            <div class="view-options flex items-center border border-gray-300 dark:border-gray-700 rounded-lg overflow-hidden">
                <Tooltip content="그리드 보기">
                    <button
                        class="p-2 {$viewMode === 'grid' ? 'bg-gray-100 dark:bg-gray-700' : 'bg-white dark:bg-gray-800'}"
                        on:click={() => viewMode.set('grid')}
                    >
                        <Grid size={18} />
                    </button>
                </Tooltip>
                <Tooltip content="리스트 보기">
                    <button
                        class="p-2 {$viewMode === 'list' ? 'bg-gray-100 dark:bg-gray-700' : 'bg-white dark:bg-gray-800'}"
                        on:click={() => viewMode.set('list')}
                    >
                        <List size={18} />
                    </button>
                </Tooltip>
            </div>

            <div class="sort-options">
                <Tooltip content="정렬 방식">
                    <button
                        class="p-2 border border-gray-300 dark:border-gray-700 rounded-lg bg-white dark:bg-gray-800"
                        on:click={() => changeSortMethod('name')}
                    >
                        <SortAsc size={18} />
                    </button>
                </Tooltip>
            </div>

            <div class="action-buttons flex items-center space-x-2">
                <div class="page-size-selector">
                    <select
                        class="p-2 border border-gray-300 dark:border-gray-700 rounded-lg bg-white dark:bg-gray-800 text-sm"
                        value={pageSize}
                        on:change={handlePageSizeChange}
                    >
                        {#each pageSizeOptions as size}
                            <option value={size}>{size}개</option>
                        {/each}
                    </select>
                </div>

                <Tooltip content="새 폴더">
                    <button
                        class="p-2 border border-gray-300 dark:border-gray-700 rounded-lg bg-white dark:bg-gray-800"
                        on:click={createNewFolder}
                    >
                        <FolderPlus size={18} />
                    </button>
                </Tooltip>

                <button
                    on:click={handleFileUploadClick}
                    disabled={uploading}
                    class="flex items-center px-4 py-2 text-sm font-medium rounded-lg bg-blue-600 hover:bg-blue-700 text-white transition"
                >
                    <Upload size={16} class="mr-2" />
                    파일 업로드
                </button>
            </div>
        </div>
    </div>

    {#if showUploadProgress}
        <div class="upload-progress-container my-4 p-4 bg-gray-50 dark:bg-gray-800 rounded-lg border border-gray-200 dark:border-gray-700">
            <div class="flex justify-between items-center mb-2">
                <div class="text-sm font-medium">파일 업로드 중...</div>
                <div class="text-sm">{uploadedFiles}/{totalFiles} ({uploadProgress}%)</div>
            </div>
            <div class="w-full bg-gray-200 dark:bg-gray-700 rounded-full h-2.5">
                <div class="bg-blue-600 h-2.5 rounded-full" style="width: {uploadProgress}%"></div>
            </div>
        </div>
    {/if}

    <div class="drive-content mt-4">
        <DriveFiles
            bind:this={driveFilesComponent}
            folderId={id}
            viewMode={$viewMode}
            sortBy={$sortBy}
            sortDirection={$sortDirection}
            selectedFiles={selectedFiles}
            page={currentPage}
            pageSize={pageSize}
            on:fileClick={handleFileClick}
        />
    </div>

    <!-- 플로팅 액션 메뉴 -->
    {#if $selectedFiles.length > 0}
        <div class="fixed bottom-6 left-1/2 transform -translate-x-1/2 bg-white dark:bg-gray-800 rounded-full shadow-lg px-6 py-3 flex items-center space-x-4 border border-gray-200 dark:border-gray-700 z-50">
            <div class="text-sm font-medium text-gray-600 dark:text-gray-300 mr-2">
                {$selectedFiles.length}개 선택됨
            </div>
            <div class="h-4 w-px bg-gray-300 dark:bg-gray-600"></div>
            <Tooltip content="ASK AI">
                <button
                    class="p-2 text-blue-600 hover:text-blue-700 dark:text-blue-400 dark:hover:text-blue-300 rounded-full hover:bg-blue-50 dark:hover:bg-blue-900/20"
                    on:click={attachFilesToMessageInput}
                >
                    <MessageSquare size={20} />
                </button>
            </Tooltip>
            <Tooltip content="다운로드">
                <button
                    class="p-2 text-gray-600 hover:text-gray-900 dark:text-gray-300 dark:hover:text-white rounded-full hover:bg-gray-100 dark:hover:bg-gray-700"
                    on:click={downloadSelectedFiles}
                >
                    <Download size={20} />
                </button>
            </Tooltip>
            <Tooltip content="공유">
                <button
                    class="p-2 text-gray-600 hover:text-gray-900 dark:text-gray-300 dark:hover:text-white rounded-full hover:bg-gray-100 dark:hover:bg-gray-700"
                    on:click={shareSelectedFiles}
                >
                    <Share2 size={20} />
                </button>
            </Tooltip>
            <Tooltip content="삭제">
                <button
                    class="p-2 text-red-500 hover:text-red-600 dark:text-red-400 dark:hover:text-red-300 rounded-full hover:bg-red-50 dark:hover:bg-red-900/20"
                    on:click={() => {
                        if ($selectedFiles.length === 1) {
                            confirmDeleteFile($selectedFiles[0]);
                        } else {
                            toast.info('다중 파일 삭제 기능이 곧 추가될 예정입니다.');
                        }
                    }}
                >
                    <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 6h18"/><path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6"/><path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/><line x1="10" x2="10" y1="11" y2="17"/><line x1="14" x2="14" y1="11" y2="17"/></svg>
                </button>
            </Tooltip>
        </div>
    {/if}
</div>

<style>
    .drive-container {
        width: 100%;
        height: 100%;
        background-color: var(--background-color, white);
        border-radius: 0.5rem;
        display: flex;
        flex-direction: column;
        overflow: hidden;
    }

    .drive-toolbar {
        display: flex;
        flex-wrap: wrap;
        gap: 1rem;
        justify-content: space-between;
        align-items: center;
        flex-shrink: 0;
        padding: 1.5rem 1.5rem 1rem;
        background-color: var(--background-color, white);
        border-bottom: 1px solid var(--border-color, rgba(229, 231, 235, 1));
    }

    .drive-search {
        flex: 1;
        min-width: 250px;
    }

    .drive-actions {
        display: flex;
        flex-wrap: wrap;
        gap: 0.5rem;
    }

    .upload-progress-container {
        flex-shrink: 0;
        padding: 1rem 1.5rem;
        background-color: var(--background-color, white);
        border-bottom: 1px solid var(--border-color, rgba(229, 231, 235, 1));
    }

    .drive-content {
        width: 100%;
        flex: 1;
        min-height: 0;
        position: relative;
    }

    :global(.dark) .drive-container {
        --background-color: rgb(17, 24, 39);
        --border-color: rgba(75, 85, 99, 0.4);
    }

    @media (max-width: 768px) {
        .drive-toolbar {
            flex-direction: column;
            align-items: stretch;
        }

        .drive-search {
            width: 100%;
        }

        .drive-actions {
            width: 100%;
            justify-content: space-between;
        }
    }
</style>
