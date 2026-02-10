<script lang="ts">
    import { createEventDispatcher, getContext } from 'svelte';
    import { fade } from 'svelte/transition';
    import { flyAndScale } from '$lib/utils/transitions';
    import { toast } from 'svelte-sonner';
    import { WEBUI_API_BASE_URL } from '$lib/constants';
    import { get } from 'svelte/store';
    import { user } from '$lib/stores';
    import { FileUp, Download, X, AlertCircle, CheckCircle, Loader2 } from 'lucide-svelte';

    // i18n 스토어 설정
    const i18n: { subscribe: any; t: (key: string) => string } = getContext('i18n');
    const dispatch = createEventDispatcher<{
        close: void;
        imported: { success_count: number };
    }>();

    export let show = false;
    export let folderId: string | null = null;

    let isUploading = false;
    let isDragging = false;
    let fileInput: HTMLInputElement;
    let selectedFile: File | null = null;

    // 결과 상태
    let importResult: any = null;

    // 모달 요소 참조
    let modalElement: HTMLElement | null = null;

    // 파일 선택 핸들러
    function handleFileSelect(event: Event) {
        const input = event.target as HTMLInputElement;
        if (input.files && input.files.length > 0) {
            selectedFile = input.files[0];
        }
    }

    // 드래그 앤 드롭 핸들러
    function handleDragOver(event: DragEvent) {
        event.preventDefault();
        isDragging = true;
    }

    function handleDragLeave() {
        isDragging = false;
    }

    function handleDrop(event: DragEvent) {
        event.preventDefault();
        isDragging = false;

        if (event.dataTransfer && event.dataTransfer.files && event.dataTransfer.files.length > 0) {
            selectedFile = event.dataTransfer.files[0];

            // 파일 입력 요소 업데이트
            if (fileInput) {
                const dataTransfer = new DataTransfer();
                dataTransfer.items.add(selectedFile);
                fileInput.files = dataTransfer.files;
            }
        }
    }

    // 템플릿 다운로드 - 새 탭 없이 직접 다운로드
    async function downloadTemplate() {
        try {
            const response = await fetch(`${WEBUI_API_BASE_URL}/rooibos/mycompanies/company/excel-template`, {
                method: 'GET',
                headers: {
                    Authorization: `Bearer ${localStorage.token}`
                }
            });

            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }

            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = 'company_template.xlsx';
            a.style.display = 'none';
            document.body.appendChild(a);
            a.click();

            setTimeout(() => {
                window.URL.revokeObjectURL(url);
                document.body.removeChild(a);
            }, 100);
        } catch (error) {
            console.error('템플릿 다운로드 오류:', error);
            toast.error('템플릿 다운로드 중 오류가 발생했습니다.');
        }
    }

    // 파일 업로드 및 가져오기
    async function importExcel() {
        if (!selectedFile) {
            toast.error('업로드할 파일을 선택해주세요.');
            return;
        }

        if (!selectedFile.name.endsWith('.xlsx') && !selectedFile.name.endsWith('.xls')) {
            toast.error('엑셀 파일(.xlsx 또는 .xls)만 업로드 가능합니다.');
            return;
        }

        if (!folderId) {
            toast.error('폴더 ID가 지정되지 않았습니다.');
            return;
        }

        isUploading = true;
        importResult = null;

        try {
            const formData = new FormData();
            formData.append('file', selectedFile);

            const response = await fetch(`${WEBUI_API_BASE_URL}/rooibos/mycompanies/company/import-excel?folder_id=${folderId}`, {
                method: 'POST',
                headers: {
                    Authorization: `Bearer ${localStorage.token}`
                },
                body: formData
            });

            const result = await response.json();
            importResult = result;

            if (result.success) {
                if (result.error_count === 0) {
                    toast.success(`${result.success_count}개의 회사 정보가 성공적으로 등록되었습니다.`);
                } else {
                    toast.warning(`${result.success_count}개 등록 완료, ${result.error_count}개 오류 발생`);
                }
            } else {
                toast.error(result.message || '가져오기 실패');
            }
        } catch (error) {
            toast.error('서버 연결 오류: ' + error);
        } finally {
            isUploading = false;
        }
    }

    // 완료 처리
    function handleComplete() {
        if (importResult && importResult.success && importResult.success_count > 0) {
            dispatch('imported', { success_count: importResult.success_count });
        }
        closeModal();
    }

    // 모달 닫기
    function closeModal() {
        show = false;
        dispatch('close');

        // 상태 초기화
        selectedFile = null;
        importResult = null;
        isUploading = false;
        isDragging = false;

        if (fileInput) {
            fileInput.value = '';
        }
    }

    // 모달 외부 클릭 처리
    function handleOutsideClick(event: MouseEvent) {
        if (modalElement && event.target === modalElement) {
            closeModal();
        }
    }
</script>

{#if show}
    <!-- svelte-ignore a11y-no-static-element-interactions -->
    <div
        bind:this={modalElement}
        class="fixed inset-0 bg-black/60 w-full h-screen flex items-center justify-center z-99999999"
        in:fade={{ duration: 100 }}
        on:mousedown={handleOutsideClick}
    >
        <div
            class="rounded-2xl w-[40rem] max-w-[calc(100%-2rem)] bg-white dark:bg-gray-900 max-h-[85vh] shadow-3xl overflow-hidden flex flex-col"
            in:flyAndScale
            on:mousedown|stopPropagation={() => {}}
        >
            <div class="px-4 py-3 border-b border-gray-200 dark:border-gray-800 flex items-center justify-between">
                <h2 class="text-base font-semibold dark:text-gray-200">
                    엑셀 파일로 회사 정보 대량 등록
                </h2>
                <button
                    type="button"
                    class="text-gray-500 hover:text-gray-700 dark:text-gray-400 dark:hover:text-gray-200"
                    on:click={closeModal}
                >
                    <X size={20} />
                </button>
            </div>

            <div class="px-4 py-4 overflow-y-auto flex-1">
                {#if importResult}
                    <!-- 가져오기 결과 -->
                    <div class="flex flex-col items-center mb-4">
                        {#if importResult.success}
                            <CheckCircle size={48} class="text-green-500 mb-2" />
                            <h3 class="text-lg font-medium">가져오기 완료</h3>
                            <p class="text-sm text-gray-500 dark:text-gray-400 text-center mt-1">
                                총 {importResult.total_rows}개 중 {importResult.success_count}개 등록 완료,
                                {importResult.error_count}개 오류 발생
                            </p>
                        {:else}
                            <AlertCircle size={48} class="text-red-500 mb-2" />
                            <h3 class="text-lg font-medium">가져오기 실패</h3>
                            <p class="text-sm text-red-500 dark:text-red-400 text-center mt-1">
                                {importResult.error || importResult.message || '알 수 없는 오류가 발생했습니다.'}
                            </p>
                        {/if}
                    </div>

                    {#if importResult.errors && importResult.errors.length > 0}
                        <div class="mt-4">
                            <h4 class="text-sm font-medium mb-2">오류 목록</h4>
                            <div class="bg-red-50 dark:bg-red-900/20 rounded-md p-3 max-h-[200px] overflow-y-auto">
                                <ul class="text-xs text-red-700 dark:text-red-300 space-y-1">
                                    {#each importResult.errors as error}
                                        <li>• {error}</li>
                                    {/each}
                                </ul>
                            </div>
                        </div>
                    {/if}

                    {#if importResult.validation_errors && importResult.validation_errors.length > 0}
                        <div class="mt-4">
                            <h4 class="text-sm font-medium mb-2">유효성 검사 오류</h4>
                            <div class="bg-amber-50 dark:bg-amber-900/20 rounded-md p-3 max-h-[200px] overflow-y-auto">
                                <ul class="text-xs text-amber-700 dark:text-amber-300 space-y-1">
                                    {#each importResult.validation_errors as error}
                                        <li>• {error}</li>
                                    {/each}
                                </ul>
                            </div>
                        </div>
                    {/if}
                {:else}
                    <!-- 파일 업로드 UI -->
                    <div class="mb-4">
                        <p class="text-sm text-gray-700 dark:text-gray-300 mb-2">
                            엑셀 파일을 업로드하여 회사 정보를 대량으로 등록할 수 있습니다.
                        </p>
                        <div class="flex items-center gap-2 mb-4">
                            <button
                                type="button"
                                class="flex items-center gap-1 px-3 py-1.5 bg-blue-50 hover:bg-blue-100 text-blue-600 dark:bg-blue-900/30 dark:hover:bg-blue-900/50 dark:text-blue-400 rounded-md transition-colors text-sm"
                                on:click={downloadTemplate}
                            >
                                <Download size={16} />
                                <span>템플릿 다운로드</span>
                            </button>
                            <span class="text-xs text-gray-500 dark:text-gray-400">
                                템플릿을 다운로드하여 양식에 맞게 작성해주세요.
                            </span>
                        </div>

                        <!-- 파일 드래그 앤 드롭 영역 -->
                        <!-- svelte-ignore a11y-no-static-element-interactions -->
                        <div
                            class="border-2 border-dashed rounded-lg p-6 text-center {isDragging ? 'border-blue-500 bg-blue-50 dark:bg-blue-900/20' : 'border-gray-300 dark:border-gray-700'}"
                            on:dragover={handleDragOver}
                            on:dragleave={handleDragLeave}
                            on:drop={handleDrop}
                        >
                            <input
                                type="file"
                                bind:this={fileInput}
                                accept=".xlsx,.xls"
                                class="hidden"
                                on:change={handleFileSelect}
                            />

                            <div class="flex flex-col items-center justify-center">
                                <FileUp size={36} class="text-gray-400 dark:text-gray-500 mb-2" />

                                {#if selectedFile}
                                    <p class="text-sm font-medium mb-1">
                                        {selectedFile.name}
                                    </p>
                                    <p class="text-xs text-gray-500 dark:text-gray-400 mb-3">
                                        {(selectedFile.size / 1024).toFixed(1)} KB
                                    </p>
                                    <button
                                        type="button"
                                        class="px-3 py-1.5 bg-red-50 hover:bg-red-100 text-red-600 dark:bg-red-900/30 dark:hover:bg-red-900/50 dark:text-red-400 rounded-md transition-colors text-sm"
                                        on:click={() => { selectedFile = null; fileInput.value = ''; }}
                                    >
                                        파일 제거
                                    </button>
                                {:else}
                                    <p class="text-sm font-medium mb-1">
                                        파일을 여기에 끌어다 놓거나
                                    </p>
                                    <button
                                        type="button"
                                        class="px-3 py-1.5 bg-gray-100 hover:bg-gray-200 text-gray-700 dark:bg-gray-800 dark:hover:bg-gray-700 dark:text-gray-300 rounded-md transition-colors text-sm"
                                        on:click={() => fileInput.click()}
                                    >
                                        파일 선택
                                    </button>
                                {/if}
                            </div>
                        </div>

                        <p class="text-xs text-gray-500 dark:text-gray-400 mt-2">
                            * 엑셀 파일(.xlsx, .xls)만 업로드 가능합니다.
                        </p>
                    </div>
                {/if}
            </div>

            <div class="px-4 py-3 border-t border-gray-200 dark:border-gray-800 flex justify-end gap-2">
                <button
                    type="button"
                    class="px-3 py-1.5 bg-gray-200 hover:bg-gray-300 text-gray-800 dark:bg-gray-700 dark:hover:bg-gray-600 dark:text-white rounded-md transition-colors text-sm"
                    on:click={closeModal}
                >
                    {importResult ? '닫기' : '취소'}
                </button>

                {#if importResult}
                    <button
                        type="button"
                        class="px-3 py-1.5 bg-blue-500 hover:bg-blue-600 text-white rounded-md transition-colors text-sm"
                        on:click={handleComplete}
                    >
                        완료
                    </button>
                {:else}
                    <button
                        type="button"
                        class="px-3 py-1.5 border border-blue-500 text-blue-500 hover:bg-blue-50 bg-transparent rounded-md transition-colors text-sm flex items-center gap-1"
                        on:click={importExcel}
                        disabled={isUploading || !selectedFile}
                    >
                        {#if isUploading}
                            <Loader2 size={16} class="animate-spin" />
                            <span>처리 중...</span>
                        {:else}
                            <span>등록</span>
                        {/if}
                    </button>
                {/if}
            </div>
        </div>
    </div>
{/if}
