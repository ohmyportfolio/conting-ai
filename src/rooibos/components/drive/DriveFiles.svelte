<script lang="ts">
    import { createEventDispatcher, getContext, onMount } from 'svelte';
    import { toast } from 'svelte-sonner';
    import { WEBUI_API_BASE_URL } from '$lib/constants';
    import { getDriveFiles, deleteDriveFile, renameDriveFile } from '$rooibos/apis/files/drive';
    import ConfirmDialog from '$lib/components/common/ConfirmDialog.svelte';
    import Spinner from '$lib/components/common/Spinner.svelte';
    import { formatFileSize, formatDate } from '$lib/utils';
    import Checkbox from '$lib/components/common/Checkbox.svelte';
    import Tooltip from '$lib/components/common/Tooltip.svelte';
    import { writable, type Writable } from 'svelte/store';
    import { getFileIcon } from '$rooibos/components/drive/fileUtils';
    import type { DriveFile, ViewMode, SortBy, SortDirection, PaginationMetadata } from '$rooibos/components/drive/drive';
    import { File, FileText, Image, Video, Music, Archive, Database, FileCode, Download } from 'lucide-svelte';
    import { DRIVE_CONSTANTS } from './constants';

    const dispatch = createEventDispatcher();

    // Props
    export let folderId: string | null = null;
    export let small = false;
    export let viewMode: ViewMode = 'grid';
    export let sortBy: SortBy = 'name';
    export let sortDirection: SortDirection = 'asc';
    export let selectedFiles: Writable<string[]> = writable([]);
    export let page = 1;
    export let pageSize = DRIVE_CONSTANTS.DEFAULT_PAGE_SIZE;

    // State
    let files: DriveFile[] = [];
    let filteredFiles: DriveFile[] = [];
    let loading = true;
    let selectedFileId: string | null = null;
    let showDeleteConfirm = false;
    let fileToDelete: DriveFile | null = null;
    let showRenameDialog = false;
    let fileToRename: DriveFile | null = null;
    let newFileName = '';
    let searchQuery = '';
    let error: string | null = null;
    let pagination: PaginationMetadata = {
        total: 0,
        page: 1,
        page_size: pageSize,
        total_pages: 0
    };

    // 컨텍스트 메뉴 상태
    let showContextMenu = false;
    let contextMenuX = 0;
    let contextMenuY = 0;
    let contextMenuFile: DriveFile | null = null;

    // 더블 클릭 타이머
    let clickTimer: NodeJS.Timeout | null = null;
    let lastClickedFile: string | null = null;

    // 미리보기 모달 상태
    let showPreviewModal = false;
    let previewFile: DriveFile | null = null;
    let previewUrl = '';
    let isPreviewLoading = false;

    // 드래그 앤 드롭 상태
    let draggedFile: DriveFile | null = null;
    let isDragging = false;

    // Load files when the component mounts or folderId changes
    $: if (folderId !== undefined) {
        loadFiles();
    }

    // Reload files when pageSize changes
    $: if (pageSize !== undefined) {
        pagination.page_size = pageSize;
        loadFiles();
    }

    // Apply sorting and filtering when files, sortBy, or sortDirection changes
    $: {
        if (files.length > 0) {
            applyFiltersAndSort();
        }
    }

    // Use imported getFileIcon function

    // Format file date
    function formatFileDate(timestamp: number) {
        if (!timestamp) return '';
        const date = new Date(timestamp * 1000);
        return formatDate(date);
    }

    // Apply filters and sorting to files
    function applyFiltersAndSort() {
        // First apply search filter if any
        if (searchQuery) {
            const query = searchQuery.toLowerCase();
            filteredFiles = files.filter(file => {
                const fileName = (file?.name || file?.meta?.name || '').toLowerCase();
                return fileName.includes(query);
            });
        } else {
            filteredFiles = [...files];
        }

        // Then apply sorting
        filteredFiles.sort((a, b) => {
            let valueA, valueB;

            if (sortBy === 'name') {
                valueA = (a?.name || a?.meta?.name || '').toLowerCase();
                valueB = (b?.name || b?.meta?.name || '').toLowerCase();
            } else if (sortBy === 'date') {
                valueA = a?.updated_at || a?.created_at || 0;
                valueB = b?.updated_at || b?.created_at || 0;
            } else if (sortBy === 'size') {
                valueA = a?.size || a?.meta?.size || 0;
                valueB = b?.size || b?.meta?.size || 0;
            } else if (sortBy === 'type') {
                valueA = a?.meta?.content_type || '';
                valueB = b?.meta?.content_type || '';
            } else {
                valueA = (a?.name || a?.meta?.name || '').toLowerCase();
                valueB = (b?.name || b?.meta?.name || '').toLowerCase();
            }

            if (sortDirection === 'asc') {
                return valueA < valueB ? -1 : valueA > valueB ? 1 : 0;
            } else {
                return valueA > valueB ? -1 : valueA < valueB ? 1 : 0;
            }
        });
    }

    // Search files
    export async function searchFiles(query: string, currentPage: number = 1) {
        try {
            loading = true;
            error = null;
            page = currentPage;
            const response = await getDriveFiles(localStorage.token, folderId, query, page, pageSize);
            files = response.files;
            filteredFiles = response.files; // 검색 결과를 바로 filteredFiles에 적용
            pagination = response.pagination;
            if (files.length === 0) {
                error = '검색 결과가 없습니다.';
            }
        } catch (err) {
            error = err instanceof Error ? err.message : '파일 검색 중 오류가 발생했습니다.';
            console.error('Error searching files:', err);
            files = [];
            filteredFiles = [];
            pagination = {
                total: 0,
                page: 1,
                page_size: pageSize,
                total_pages: 0
            };
        } finally {
            loading = false;
        }
    }

    export async function loadFiles(currentPage: number = page) {
        try {
            loading = true;
            error = null;
            page = currentPage;
            const response = await getDriveFiles(localStorage.token, folderId, null, page, pageSize);
            files = response.files;
            pagination = response.pagination;
            applyFiltersAndSort();
        } catch (err) {
            error = err instanceof Error ? err.message : '파일을 불러오는 중 오류가 발생했습니다.';
            console.error('Error loading files:', err);
            files = [];
            filteredFiles = [];
            pagination = {
                total: 0,
                page: 1,
                page_size: pageSize,
                total_pages: 0
            };
        } finally {
            loading = false;
        }
    }

    // Handle page change
    function changePage(newPage: number) {
        if (newPage < 1 || newPage > pagination.total_pages) return;
        if (searchQuery) {
            searchFiles(searchQuery, newPage);
        } else {
            loadFiles(newPage);
        }
    }

    // Get file by ID
    export function getFileById(fileId: string) {
        return files.find(f => f.id === fileId);
    }

    // 파일 타입에 따른 동작 구분
    async function handleFileAction(file: DriveFile) {
        const fileType = file.meta?.content_type || '';
        
        try {
            if (fileType.startsWith('image/') || fileType === 'application/pdf') {
                isPreviewLoading = true;
                showPreviewModal = true;
                previewFile = file;
                
                const response = await fetch(`${WEBUI_API_BASE_URL}/rooibos/drive/files/${file.id}/content`, {
                    headers: {
                        'Authorization': `Bearer ${localStorage.token}`
                    }
                });
                
                if (!response.ok) {
                    throw new Error('파일을 불러오는데 실패했습니다.');
                }

                const blob = await response.blob();
                previewUrl = URL.createObjectURL(blob);
            } else {
                downloadFile(file);
            }
        } catch (error) {
            console.error('Error handling file action:', error);
            toast.error('파일을 불러오는데 실패했습니다.');
            closePreviewModal();
        } finally {
            isPreviewLoading = false;
        }
    }

    // 컨텍스트 메뉴 표시
    function showFileContextMenu(event: MouseEvent, file: DriveFile) {
        event.preventDefault();
        contextMenuX = event.clientX;
        contextMenuY = event.clientY;
        contextMenuFile = file;
        showContextMenu = true;
    }

    // 컨텍스트 메뉴 숨기기
    function hideContextMenu() {
        showContextMenu = false;
        contextMenuFile = null;
    }

    // 파일 클릭 처리
    function handleFileClick(fileId: string) {
        const file = files.find(f => f.id === fileId);
        if (file) {
            handleFileAction(file);
        }
    }

    // 클릭 이벤트 처리
    function handleElementClick(event: MouseEvent, file: DriveFile) {
        const target = event.target as HTMLElement;
        if (!target.closest('button') && !target.closest('.checkbox-container')) {
            handleFileClick(file.id);
        }
    }

    // 컨텍스트 메뉴 액션 처리
    function handleContextMenuAction(action: string) {
        if (!contextMenuFile) return;

        switch (action) {
            case 'download':
                downloadFile(contextMenuFile);
                break;
            case 'rename':
                startRenameFile(contextMenuFile.id);
                break;
            case 'delete':
                confirmDeleteFile(contextMenuFile.id);
                break;
            case 'share':
                // TODO: 공유 기능 구현
                toast.info('파일 공유 기능이 곧 추가될 예정입니다.');
                break;
        }
        hideContextMenu();
    }

    // Download a file
    async function downloadFile(file: DriveFile) {
        try {
            const response = await fetch(`${WEBUI_API_BASE_URL}/rooibos/drive/files/${file.id}/content`, {
                headers: {
                    'Authorization': `Bearer ${localStorage.token}`
                }
            });
            
            if (!response.ok) {
                throw new Error('파일 다운로드에 실패했습니다.');
            }

            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = file.name || file.meta?.name || 'downloaded-file';
            document.body.appendChild(a);
            a.click();
            window.URL.revokeObjectURL(url);
            toast.success('파일이 다운로드되었습니다.');
        } catch (error) {
            console.error('Error downloading file:', error);
            toast.error('파일 다운로드에 실패했습니다.');
        }
    }

    // Toggle file selection
    function toggleFileSelection(fileId: string, checked: boolean) {
        selectedFiles.update(ids => {
            if (checked) {
                return [...ids, fileId];
            } else {
                return ids.filter(id => id !== fileId);
            }
        });
    }

    function confirmDeleteFile(fileId: string) {
        fileToDelete = files.find(f => f.id === fileId) || null;
        if (fileToDelete) {
            showDeleteConfirm = true;
        }
    }

    function startRenameFile(fileId: string) {
        fileToRename = files.find(f => f.id === fileId) || null;
        if (fileToRename) {
            newFileName = fileToRename.name || fileToRename.meta?.name || '';
            showRenameDialog = true;
        }
    }

    async function renameFile() {
        if (!fileToRename || !newFileName.trim()) return;

        try {
            await renameDriveFile(localStorage.token, fileToRename.id, newFileName);
            toast.success('파일 이름이 변경되었습니다.');
            await loadFiles();
        } catch (error) {
            console.error('Error renaming file:', error);
            toast.error('파일 이름 변경 중 오류가 발생했습니다.');
        } finally {
            showRenameDialog = false;
            fileToRename = null;
            newFileName = '';
        }
    }

    async function deleteFile() {
        if (!fileToDelete) return;

        try {
            await deleteDriveFile(localStorage.token, fileToDelete.id);
            toast.success('파일이 삭제되었습니다.');
            // Remove from selected files if it was selected
            selectedFiles.update(ids => ids.filter(id => id !== fileToDelete?.id));
            await loadFiles();
        } catch (error) {
            console.error('Error deleting file:', error);
            toast.error('파일 삭제 중 오류가 발생했습니다.');
        } finally {
            showDeleteConfirm = false;
            fileToDelete = null;
        }
    }

    // 미리보기 모달 닫기
    function closePreviewModal() {
        showPreviewModal = false;
        if (previewUrl) {
            URL.revokeObjectURL(previewUrl);
            previewUrl = '';
        }
        previewFile = null;
        isPreviewLoading = false;
    }

    // 드래그 시작
    function handleDragStart(event: DragEvent, file: DriveFile) {
        if (event.dataTransfer) {
            event.dataTransfer.setData('text/plain', file.id);
            event.dataTransfer.effectAllowed = 'move';
            draggedFile = file;
            isDragging = true;
        }
    }

    // 드래그 종료
    function handleDragEnd() {
        isDragging = false;
        draggedFile = null;
    }

    // 드래그 오버
    function handleDragOver(event: DragEvent) {
        event.preventDefault();
        if (event.dataTransfer) {
            event.dataTransfer.dropEffect = 'move';
        }
    }

    // 드롭
    async function handleDrop(event: DragEvent) {
        event.preventDefault();
        if (!draggedFile) return;

        // TODO: 파일 이동 API 구현
        toast.info('파일 이동 기능이 곧 추가될 예정입니다.');
    }

    onMount(() => {
        loadFiles();

        // 전역 클릭 이벤트로 컨텍스트 메뉴 닫기
        const handleGlobalClick = () => {
            if (showContextMenu) {
                hideContextMenu();
            }
        };

        // ESC 키 이벤트 처리
        const handleKeyDown = (event: KeyboardEvent) => {
            if (event.key === 'Escape') {
                if (showPreviewModal) {
                    closePreviewModal();
                }
                if (showContextMenu) {
                    hideContextMenu();
                }
            }
        };

        document.addEventListener('click', handleGlobalClick);
        document.addEventListener('keydown', handleKeyDown);

        return () => {
            document.removeEventListener('click', handleGlobalClick);
            document.removeEventListener('keydown', handleKeyDown);
        };
    });
</script>

<div class="drive-files">
    <div class="files-container">
        {#if loading}
            <div class="loading-state">
                <Spinner size="lg" />
            </div>
        {:else if filteredFiles.length === 0}
            <div class="empty-state text-gray-500 dark:text-gray-400">
                <p>이 폴더에 파일이 없습니다.</p>
            </div>
        {:else if viewMode === 'grid'}
            <div class="grid-container">
                {#each filteredFiles as file (file.id)}
                    <div class="file-item">
                        <button
                            type="button"
                            class="file-card relative p-4 rounded-lg border border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-800 hover:shadow-md transition w-full text-left"
                            draggable="true"
                            on:dragstart={(e) => handleDragStart(e, file)}
                            on:dragend={handleDragEnd}
                            on:contextmenu={(e) => showFileContextMenu(e, file)}
                            on:click|stopPropagation={(e) => handleElementClick(e, file)}
                            on:keydown={(e) => e.key === 'Enter' && handleElementClick(e, file)}>
                            <div class="absolute top-2 left-2 z-10"
                                on:click|stopPropagation>
                                <Checkbox
                                    state={$selectedFiles.includes(file.id) ? 'checked' : 'unchecked'}
                                    on:change={(e) => {
                                        toggleFileSelection(file.id, e.detail === 'checked');
                                    }}
                                />
                            </div>

                            <button
                                type="button"
                                class="file-icon-container flex justify-center items-center h-24 mb-3 cursor-pointer w-full"
                                on:click={() => handleFileClick(file.id)}
                                on:keydown={(e) => e.key === 'Enter' && handleFileClick(file.id)}
                            >
                                <svelte:component this={getFileIcon(file)} size={48} class="text-gray-400 dark:text-gray-500" />
                            </button>

                            <div class="file-info text-center">
                                <div class="text-sm font-medium text-gray-900 dark:text-gray-100 truncate mb-1">
                                    {file?.name || file?.meta?.name}
                                </div>
                                <div class="text-xs text-gray-500 dark:text-gray-400">
                                    {formatFileSize(file?.size || file?.meta?.size || 0)}
                                </div>
                            </div>

                            <div class="file-actions absolute top-2 right-2 flex space-x-1">
                                <Tooltip content="다운로드">
                                    <button
                                        class="p-1 text-gray-500 hover:text-gray-700 dark:text-gray-400 dark:hover:text-gray-300 bg-white dark:bg-gray-800 rounded-full hover:bg-gray-100 dark:hover:bg-gray-700"
                                        on:click|stopPropagation={() => downloadFile(file)}
                                    >
                                        <Download size={20} />
                                    </button>
                                </Tooltip>
                                <Tooltip content="이름 변경">
                                    <button
                                        class="p-1 text-gray-500 hover:text-gray-700 dark:text-gray-400 dark:hover:text-gray-300 bg-white dark:bg-gray-800 rounded-full hover:bg-gray-100 dark:hover:bg-gray-700"
                                        on:click|stopPropagation={() => startRenameFile(file.id)}
                                    >
                                        <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M17 3a2.85 2.83 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5Z"/><path d="m15 5 4 4"/></svg>
                                    </button>
                                </Tooltip>
                                <Tooltip content="삭제">
                                    <button
                                        class="p-1 text-gray-500 hover:text-red-500 dark:text-gray-400 dark:hover:text-red-400 bg-white dark:bg-gray-800 rounded-full hover:bg-gray-100 dark:hover:bg-gray-700"
                                        on:click|stopPropagation={() => confirmDeleteFile(file.id)}
                                    >
                                        <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 6h18"/><path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6"/><path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/><line x1="10" x2="10" y1="11" y2="17"/><line x1="14" x2="14" y1="11" y2="17"/></svg>
                                    </button>
                                </Tooltip>
                            </div>
                        </button>
                    </div>
                {/each}
            </div>
        {:else}
            <div class="list-container">
                <div class="table-container">
                    <div class="table-header">
                        <table class="min-w-full">
                            <thead>
                                <tr>
                                    <th scope="col" class="px-3 py-3 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">
                                        <Checkbox
                                            state={$selectedFiles.length > 0 && $selectedFiles.length === filteredFiles.length ? 'checked' : 'unchecked'}
                                            on:change={(e) => {
                                                if (e.detail === 'checked') {
                                                    selectedFiles.set(filteredFiles.map(f => f.id));
                                                } else {
                                                    selectedFiles.set([]);
                                                }
                                            }}
                                        />
                                    </th>
                                    <th scope="col" class="px-3 py-3 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">
                                        이름
                                    </th>
                                    <th scope="col" class="px-3 py-3 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">
                                        크기
                                    </th>
                                    <th scope="col" class="px-3 py-3 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">
                                        수정일
                                    </th>
                                    <th scope="col" class="px-3 py-3 text-right text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">
                                        작업
                                    </th>
                                </tr>
                            </thead>
                        </table>
                    </div>
                    <div class="table-body">
                        <table class="min-w-full">
                            <tbody class="bg-white dark:bg-gray-900 divide-y divide-gray-200 dark:divide-gray-800">
                                {#each filteredFiles as file (file.id)}
                                    <tr
                                        class="hover:bg-gray-50 dark:hover:bg-gray-800"
                                        on:contextmenu={(e) => showFileContextMenu(e, file)}
                                        on:click|stopPropagation={(e) => handleElementClick(e, file)}
                                    >
                                        <td class="px-3 py-4 whitespace-nowrap">
                                            <div on:click|stopPropagation>
                                                <Checkbox
                                                    state={$selectedFiles.includes(file.id) ? 'checked' : 'unchecked'}
                                                    on:change={(e) => {
                                                        toggleFileSelection(file.id, e.detail === 'checked');
                                                    }}
                                                />
                                            </div>
                                        </td>
                                        <td class="px-3 py-4 whitespace-nowrap">
                                            <div class="flex items-center">
                                                <div class="flex-shrink-0 h-10 w-10 flex items-center justify-center">
                                                    <button
                                                        type="button"
                                                        class="file-icon-container flex justify-center items-center h-24 mb-3 cursor-pointer w-full"
                                                        on:click={() => handleFileClick(file.id)}
                                                        on:keydown={(e) => e.key === 'Enter' && handleFileClick(file.id)}
                                                    >
                                                        <svelte:component this={getFileIcon(file)} size={24} class="text-gray-400 dark:text-gray-500" />
                                                    </button>
                                                </div>
                                                <div class="ml-4">
                                                    <div class="text-sm font-medium text-gray-900 dark:text-gray-100 cursor-pointer" on:click={() => handleFileClick(file.id)}>
                                                        {file?.name || file?.meta?.name}
                                                    </div>
                                                </div>
                                            </div>
                                        </td>
                                        <td class="px-3 py-4 whitespace-nowrap text-sm text-gray-500 dark:text-gray-400">
                                            {formatFileSize(file?.size || file?.meta?.size || 0)}
                                        </td>
                                        <td class="px-3 py-4 whitespace-nowrap text-sm text-gray-500 dark:text-gray-400">
                                            {formatFileDate(file?.updated_at || file?.created_at)}
                                        </td>
                                        <td class="px-3 py-4 whitespace-nowrap text-right text-sm font-medium">
                                            <div class="flex justify-end space-x-2">
                                                <Tooltip content="다운로드">
                                                    <button
                                                        class="p-1 text-gray-500 hover:text-gray-700 dark:text-gray-400 dark:hover:text-gray-300 bg-white dark:bg-gray-800 rounded-full hover:bg-gray-100 dark:hover:bg-gray-700"
                                                        on:click|stopPropagation={() => downloadFile(file)}
                                                    >
                                                        <Download size={16} />
                                                    </button>
                                                </Tooltip>
                                                <Tooltip content="이름 변경">
                                                    <button
                                                        class="p-1 text-gray-500 hover:text-gray-700 dark:text-gray-400 dark:hover:text-gray-300 bg-white dark:bg-gray-800 rounded-full hover:bg-gray-100 dark:hover:bg-gray-700"
                                                        on:click|stopPropagation={() => startRenameFile(file.id)}
                                                    >
                                                        <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M17 3a2.85 2.83 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5Z"/><path d="m15 5 4 4"/></svg>
                                                    </button>
                                                </Tooltip>
                                                <Tooltip content="삭제">
                                                    <button
                                                        class="p-1 text-gray-500 hover:text-red-500 dark:text-gray-400 dark:hover:text-red-400 bg-white dark:bg-gray-800 rounded-full hover:bg-gray-100 dark:hover:bg-gray-700"
                                                        on:click|stopPropagation={() => confirmDeleteFile(file.id)}
                                                    >
                                                        <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 6h18"/><path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6"/><path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/><line x1="10" x2="10" y1="11" y2="17"/><line x1="14" x2="14" y1="11" y2="17"/></svg>
                                                    </button>
                                                </Tooltip>
                                            </div>
                                        </td>
                                    </tr>
                                {/each}
                            </tbody>
                        </table>
                    </div>
                </div>
            </div>
        {/if}
    </div>

    {#if pagination.total_pages > 1}
        <div class="pagination-container flex justify-center">
            <div class="flex items-center space-x-1">
                <button
                    class="px-3 py-1 rounded-md border border-gray-300 dark:border-gray-700 {pagination.page === 1 ? 'opacity-50 cursor-not-allowed' : 'hover:bg-gray-100 dark:hover:bg-gray-800'}"
                    disabled={pagination.page === 1}
                    on:click={() => changePage(1)}
                >
                    처음
                </button>
                <button
                    class="px-3 py-1 rounded-md border border-gray-300 dark:border-gray-700 {pagination.page === 1 ? 'opacity-50 cursor-not-allowed' : 'hover:bg-gray-100 dark:hover:bg-gray-800'}"
                    disabled={pagination.page === 1}
                    on:click={() => changePage(pagination.page - 1)}
                >
                    이전
                </button>

                {#each Array(Math.min(5, pagination.total_pages)) as _, i}
                    {#if pagination.page <= 3}
                        <!-- Show first 5 pages -->
                        {#if i + 1 <= pagination.total_pages}
                            <button
                                class="px-3 py-1 rounded-md border {pagination.page === i + 1 ? 'bg-blue-500 text-white border-blue-500' : 'border-gray-300 dark:border-gray-700 hover:bg-gray-100 dark:hover:bg-gray-800'}"
                                on:click={() => changePage(i + 1)}
                            >
                                {i + 1}
                            </button>
                        {/if}
                    {:else if pagination.page >= pagination.total_pages - 2}
                        <!-- Show last 5 pages -->
                        {#if pagination.total_pages - 4 + i >= 1}
                            <button
                                class="px-3 py-1 rounded-md border {pagination.page === pagination.total_pages - 4 + i ? 'bg-blue-500 text-white border-blue-500' : 'border-gray-300 dark:border-gray-700 hover:bg-gray-100 dark:hover:bg-gray-800'}"
                                on:click={() => changePage(pagination.total_pages - 4 + i)}
                            >
                                {pagination.total_pages - 4 + i}
                            </button>
                        {/if}
                    {:else}
                        <!-- Show current page and 2 pages before and after -->
                        <button
                            class="px-3 py-1 rounded-md border {pagination.page === pagination.page - 2 + i ? 'bg-blue-500 text-white border-blue-500' : 'border-gray-300 dark:border-gray-700 hover:bg-gray-100 dark:hover:bg-gray-800'}"
                            on:click={() => changePage(pagination.page - 2 + i)}
                        >
                            {pagination.page - 2 + i}
                        </button>
                    {/if}
                {/each}

                <button
                    class="px-3 py-1 rounded-md border border-gray-300 dark:border-gray-700 {pagination.page === pagination.total_pages ? 'opacity-50 cursor-not-allowed' : 'hover:bg-gray-100 dark:hover:bg-gray-800'}"
                    disabled={pagination.page === pagination.total_pages}
                    on:click={() => changePage(pagination.page + 1)}
                >
                    다음
                </button>
                <button
                    class="px-3 py-1 rounded-md border border-gray-300 dark:border-gray-700 {pagination.page === pagination.total_pages ? 'opacity-50 cursor-not-allowed' : 'hover:bg-gray-100 dark:hover:bg-gray-800'}"
                    disabled={pagination.page === pagination.total_pages}
                    on:click={() => changePage(pagination.total_pages)}
                >
                    마지막
                </button>
            </div>
        </div>
    {/if}
</div>

<ConfirmDialog
    bind:show={showDeleteConfirm}
    title="파일 삭제"
    message="이 파일을 삭제하시겠습니까? 이 작업은 되돌릴 수 없습니다."
    confirmLabel="삭제"
    cancelLabel="취소"
    on:confirm={deleteFile}
/>

<ConfirmDialog
    bind:show={showRenameDialog}
    title="파일 이름 변경"
    confirmLabel="변경"
    cancelLabel="취소"
    on:confirm={renameFile}
>
    <div class="mb-4">
        <label for="newFileName" class="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">새 파일 이름</label>
        <input
            type="text"
            id="newFileName"
            bind:value={newFileName}
            class="w-full px-3 py-2 border border-gray-300 dark:border-gray-700 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500 dark:bg-gray-800"
        />
    </div>
</ConfirmDialog>

{#if showContextMenu && contextMenuFile}
    <div
        class="context-menu fixed bg-white dark:bg-gray-800 shadow-lg rounded-lg py-2 z-50"
        style="left: {contextMenuX}px; top: {contextMenuY}px;"
    >
        <button
            class="w-full px-4 py-2 text-left text-sm hover:bg-gray-100 dark:hover:bg-gray-700"
            on:click={() => handleContextMenuAction('download')}
        >
            다운로드
        </button>
        <button
            class="w-full px-4 py-2 text-left text-sm hover:bg-gray-100 dark:hover:bg-gray-700"
            on:click={() => handleContextMenuAction('rename')}
        >
            이름 변경
        </button>
        <button
            class="w-full px-4 py-2 text-left text-sm hover:bg-gray-100 dark:hover:bg-gray-700"
            on:click={() => handleContextMenuAction('share')}
        >
            공유
        </button>
        <button
            class="w-full px-4 py-2 text-left text-sm text-red-600 hover:bg-gray-100 dark:hover:bg-gray-700"
            on:click={() => handleContextMenuAction('delete')}
        >
            삭제
        </button>
    </div>
{/if}

<!-- 미리보기 모달 수정 -->
{#if showPreviewModal && previewFile}
    <div class="preview-modal fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50"
        on:click={closePreviewModal}>
        <div class="preview-content bg-white dark:bg-gray-800 rounded-lg p-4 max-w-4xl w-full max-h-[90vh] overflow-auto"
            on:click|stopPropagation>
            <div class="flex justify-between items-center mb-4">
                <h3 class="text-lg font-medium">{previewFile.name}</h3>
                <button 
                    class="text-gray-500 hover:text-gray-700 dark:text-gray-400 dark:hover:text-gray-300 p-2 rounded-full hover:bg-gray-100 dark:hover:bg-gray-700"
                    on:click={closePreviewModal}
                >
                    <svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                        <line x1="18" y1="6" x2="6" y2="18"></line>
                        <line x1="6" y1="6" x2="18" y2="18"></line>
                    </svg>
                </button>
            </div>
            {#if isPreviewLoading}
                <div class="flex items-center justify-center h-[70vh]">
                    <div class="flex flex-col items-center space-y-4">
                        <Spinner />
                        <p class="text-gray-500 dark:text-gray-400">미리보기를 불러오는 중...</p>
                    </div>
                </div>
            {:else}
                {#if previewFile.meta?.content_type?.startsWith('image/')}
                    <img src={previewUrl} alt={previewFile.name} class="max-w-full h-auto" />
                {:else if previewFile.meta?.content_type === 'application/pdf'}
                    <iframe 
                        src={previewUrl} 
                        class="w-full h-[70vh]"
                        title={previewFile.name}
                    />
                {/if}
            {/if}
        </div>
    </div>
{/if}

<style>
    .drive-files {
        width: 100%;
        height: 100%;
        display: flex;
        flex-direction: column;
        overflow: hidden;
    }

    .files-container {
        flex: 1;
        min-height: 0;
        position: relative;
        display: flex;
        flex-direction: column;
    }

    .grid-container {
        flex: 1;
        overflow-y: auto;
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(min(100%, 320px), 1fr));
        grid-auto-flow: row;
        grid-auto-rows: min-content;
        gap: 2rem;
        padding: 2rem;
        align-content: start;
    }

    .list-container {
        flex: 1;
        display: flex;
        flex-direction: column;
        min-height: 0;
    }

    .table-container {
        flex: 1;
        min-height: 0;
        display: flex;
        flex-direction: column;
    }

    .table-header {
        flex-shrink: 0;
        background-color: var(--background-color-secondary, rgb(249, 250, 251));
        border-bottom: 1px solid var(--border-color, rgb(229, 231, 235));
    }

    .table-body {
        flex: 1;
        overflow-y: auto;
        overflow-x: hidden;
    }

    :global(.dark) .table-header {
        background-color: rgb(31, 41, 55);
        border-color: rgb(55, 65, 81);
    }

    .file-item {
        transition: all 0.2s ease;
        height: 240px;
        display: flex;
        padding: 0.75rem;
        width: 100%;
    }

    .file-item:hover {
        transform: translateY(-2px);
    }

    .file-card {
        height: 100%;
        display: flex;
        flex-direction: column;
        padding: 1rem;
        width: 100%;
    }

    .file-icon-container {
        flex: 0 0 auto;
        height: 80px;
        display: flex;
        align-items: center;
        justify-content: center;
        margin-bottom: 0.5rem;
    }

    .file-info {
        flex: 0 0 auto;
        padding: 0 0.5rem;
    }

    .file-actions {
        opacity: 0;
        transition: opacity 0.2s ease;
    }

    .file-card:hover .file-actions {
        opacity: 1;
    }

    .pagination-container {
        flex-shrink: 0;
        padding: 1rem 0;
    }

    .empty-state {
        padding: 2rem;
        text-align: center;
    }

    .loading-state {
        padding: 2rem;
        display: flex;
        justify-content: center;
        align-items: center;
    }

    @media (max-width: 640px) {
        .grid-container {
            grid-template-columns: 1fr;
            gap: 1.5rem;
            padding: 1.5rem;
        }
    }

    .context-menu {
        min-width: 160px;
        border: 1px solid var(--border-color, rgb(229, 231, 235));
    }

    :global(.dark) .context-menu {
        border-color: rgb(55, 65, 81);
    }

    .preview-modal {
        backdrop-filter: blur(4px);
    }

    .preview-content {
        box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1), 0 2px 4px -1px rgba(0, 0, 0, 0.06);
    }

    .file-card {
        cursor: grab;
    }

    .file-card:active {
        cursor: grabbing;
    }

    .file-card.dragging {
        opacity: 0.5;
    }
</style>
