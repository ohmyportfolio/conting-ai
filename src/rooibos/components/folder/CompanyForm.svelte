<script lang="ts">
    import { createEventDispatcher, getContext } from 'svelte';
    import { fade } from 'svelte/transition';
    import { flyAndScale } from '$lib/utils/transitions';
    import { toast } from 'svelte-sonner';
	import { WEBUI_API_BASE_URL } from '$lib/constants';
	import { get } from 'svelte/store';
	import { user } from '$lib/stores';
    import { PlusCircle, Trash2, AlertCircle, Check, X, Search, Loader2 } from 'lucide-svelte';

    // i18n 스토어 설정
    const i18n: { subscribe: any; t: (key: string) => string } = getContext('i18n');
    const dispatch = createEventDispatcher<{
        close: void;
        added: { company_name: string; smtp_id: string; item_type: string };
    }>();

    export let show = true;
    export let folderId: string | null = null;
    export let initialItemType: 'company' | 'customer' | 'collection' | null = null;
    export let hideTypeTabs = false;

    // 항목 유형 선택 (기업 또는 고객)
    let itemType: 'company' | 'customer' | 'collection' = 'company';

    // 초기 아이템 타입이 있으면 설정
    $: if (initialItemType && itemType !== initialItemType) {
        itemType = initialItemType;
    }

    // 기업 정보 폼 데이터
    let companyData = {
        company_name: '',
        business_registration_number: '',
        representative: '',
        address: '',
        phone_number: '',
        fax_number: '',
        website: '',
        email: '',
        company_type: '',
        establishment_date: '',
        founding_date: '',
        employee_count: '',
        industry_code1: '',
        industry_code2: '',
        industry: '',
        main_product: '',
        main_bank: '',
        main_branch: '',
        group_name: '',
        stock_code: '',
        corporate_number: '',
        english_name: '',
        trade_name: '',
        fiscal_month: '',
        sales_year: '',
        recent_sales: '',
        profit_year: '',
        recent_profit: '',
        operating_profit_year: '',
        recent_operating_profit: '',
        asset_year: '',
        recent_total_assets: '',
        debt_year: '',
        recent_total_debt: '',
        equity_year: '',
        recent_total_equity: '',
        capital_year: '',
        recent_capital: '',
        region1: '',
        region2: '',
        industry_major: '',
        industry_middle: '',
        industry_small: '',
        latitude: null,
        longitude: null,
        // master_id 추가
        master_id: null,
        // 추가 필드
        birth_year: null,
        family_shareholder_yn: null,
        external_shareholder_yn: null,
        financial_statement_year: null,
        employees: null,
        total_assets: null,
        total_equity: null,
        sales_amount: null,
        net_income: null,
        sme_type: null,
        research_info: null,
        venture_confirmation_type: null,
        venture_valid_from: null,
        venture_valid_until: null,
        confirming_authority: null,
        new_reconfirmation_code: null
    };

    // 고객 정보 폼 데이터
    let customerData = {
        representative: '',
        address: '',
        phone_number: '',
        email: ''
    };

    // 콜렉션 데이터 폼
    let collectionData = {
        name: '',
        description: '',
        category: '',
        tags: '',
        date: '',
        memo: ''
    };

    // 가족 정보를 위한 인터페이스
    interface FamilyMember {
        name: string;
        relation: string;
        birth_date: string;
        memo: string;
    }

    // 가족 정보 배열
    let familyMembers: FamilyMember[] = [];

    // 새 가족 구성원 추가
    function addFamilyMember() {
        familyMembers = [...familyMembers, { name: '', relation: '', birth_date: '', memo: '' }];
    }

    // 가족 구성원 삭제
    function removeFamilyMember(index: number) {
        familyMembers = familyMembers.filter((_, i) => i !== index);
    }

    let isSubmitting = false;
    let modalElement: HTMLElement | null = null;

    // 폴더 관련 상태
    let folderList: any[] = [];

    // 폴더 목록 가져오기
    async function loadFolders() {
        try {
            const currentUser = get(user);
            const response = await fetch(`${WEBUI_API_BASE_URL}/rooibos/folders?userId=${currentUser?.id}`, {
                method: 'GET',
                headers: {
                    'Content-Type': 'application/json',
                    Authorization: `Bearer ${localStorage.token}`
                }
            });

            if (response.ok) {
                const data = await response.json();
                // 휴지통과 공유 폴더를 제외한 일반 폴더만 필터링
                folderList = data.folders.filter((folder: any) =>
                    !folder.id.startsWith('trash-folder-') &&
                    !folder.id.startsWith('shared-folder-') &&
                    folder.type === 'corp'
                );
            }
        } catch (error) {
            console.error('폴더 목록 로드 오류:', error);
        }
    }

    // 사업자등록번호 조회 관련 상태
    let isLookingUp = false;
    let showLookupConfirm = false;
    let lookupData: any = null;
    let isLookupData = false; // 조회된 데이터인지 여부

    // 폼 제출 처리
    async function handleSubmit() {
        if (itemType === 'company') {
            if (!companyData.company_name) {
                toast.error('회사명은 필수 입력 항목입니다.');
                return;
            }

            // 사업자번호 필수 체크
            if (!companyData.business_registration_number) {
                toast.error('사업자등록번호는 필수 입력 항목입니다.');
                return;
            }

            // 회사 정보인 경우 조회된 데이터인지 확인
            if (!isLookupData) {
                toast.error('사업자번호 조회를 통해 회사 정보를 가져온 후에만 저장할 수 있습니다.');
                return;
            }
        } else if (itemType === 'customer') {
            if (!customerData.representative) {
                toast.error('대표자는 필수 입력 항목입니다.');
                return;
            }
        } else if (itemType === 'collection') {
            if (!collectionData.name) {
                toast.error('콜렉션 이름은 필수 입력 항목입니다.');
                return;
            }
        }

        isSubmitting = true;

        try {
            const currentUser = get(user);

            let payload;
            if (itemType === 'company') {
                // 모든 필드를 포함하도록 수정
                payload = {
                    company_data: {
                        ...companyData,
                        // 추가 필드 매핑
                        birth_year: companyData.birth_year || null,
                        family_shareholder_yn: companyData.family_shareholder_yn || null,
                        external_shareholder_yn: companyData.external_shareholder_yn || null,
                        financial_statement_year: companyData.financial_statement_year || null,
                        employees: companyData.employee_count || null,
                        total_assets: companyData.total_assets || null,
                        total_equity: companyData.total_equity || null,
                        sales_amount: companyData.sales_amount || null,
                        net_income: companyData.net_income || null,
                        sme_type: companyData.sme_type || null,
                        research_info: companyData.research_info || null,
                        venture_confirmation_type: companyData.venture_confirmation_type || null,
                        venture_valid_from: companyData.venture_valid_from || null,
                        venture_valid_until: companyData.venture_valid_until || null,
                        confirming_authority: companyData.confirming_authority || null,
                        new_reconfirmation_code: companyData.new_reconfirmation_code || null
                    },
                    folder_id: folderId,
                    userId: currentUser?.id,
                    item_type: 'company',
                    entity_type: 'COMPANY',
                    business_registration_number: companyData.business_registration_number,
                    // 중복 체크를 항상 수행하도록 설정
                    allow_duplicate: false
                };
            } else if (itemType === 'customer') {
                payload = {
                    customer_data: customerData,
                    folder_id: folderId,
                    userId: currentUser?.id,
                    item_type: 'customer',
                    entity_type: 'CUSTOMER',
                    family_info: familyMembers.length > 0 ? familyMembers : undefined
                };
            } else {
                payload = {
                    collection_data: collectionData,
                    folder_id: folderId,
                    userId: currentUser?.id,
                    item_type: 'collection',
                    entity_type: 'COLLECTION',
                    collection: collectionData
                };
            }

            console.log('Sending payload:', payload);

            const response = await fetch(`${WEBUI_API_BASE_URL}/rooibos/mycompanies/company/add`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    Authorization: `Bearer ${localStorage.token}`
                },
                body: JSON.stringify(payload)
            });

            const result = await response.json();

            if (result.success) {
                let successMessage = '';
                let dispatchData = {
                    company_name: '',
                    smtp_id: '',
                    item_type: ''
                };

                if (itemType === 'company') {
                    successMessage = '기업 정보가 성공적으로 저장되었습니다.';
                    dispatchData = { company_name: companyData.company_name, smtp_id: result.data.smtp_id, item_type: 'company' };
                } else if (itemType === 'customer') {
                    successMessage = '고객 정보가 성공적으로 저장되었습니다.';
                    dispatchData = { company_name: customerData.representative, smtp_id: result.data.smtp_id, item_type: 'customer' };
                } else {
                    successMessage = '콜렉션이 성공적으로 저장되었습니다.';
                    dispatchData = { company_name: collectionData.name, smtp_id: result.data.smtp_id, item_type: 'collection' };
                }

                toast.success(successMessage);
                dispatch('added', dispatchData);
                closeModal();
            } else if (result.error === "중복된 사업자등록번호") {
                // 중복된 사업자등록번호가 있을 경우 오류 메시지 표시
                toast.error('이미 등록된 사업자등록번호입니다. 다른 사업자등록번호를 사용해주세요.');
            } else {
                toast.error(result.message || '저장 중 오류가 발생했습니다.');
            }
        } catch (error) {
            toast.error('서버 연결 오류: ' + error);
        } finally {
            isSubmitting = false;
        }
    }

    // 모달 닫기

    // 사업자등록번호로 회사 정보 조회
    async function lookupCompanyByBrn() {
        const brn = companyData.business_registration_number;
        if (!brn || brn.length < 5) {
            toast.error('유효한 사업자등록번호를 입력해주세요.');
            return;
        }

        isLookingUp = true;

        try {
            const response = await fetch(`${WEBUI_API_BASE_URL}/rooibos/mycompanies/company/lookup-by-brn/${brn}`, {
                method: 'GET',
                headers: {
                    'Content-Type': 'application/json',
                    Authorization: `Bearer ${localStorage.token}`
                }
            });

            const result = await response.json();

            if (result.success && result.data) {
                lookupData = result.data;
                showLookupConfirm = true;
            } else {
                toast.error(result.message || '회사 정보를 찾을 수 없습니다.');
            }
        } catch (error) {
            toast.error('서버 연결 오류: ' + error);
        } finally {
            isLookingUp = false;
        }
    }

    // 날짜 형식 변환 함수 (YYYYMMDD -> YYYY-MM-DD)
    function formatDateForInput(dateStr) {
        if (!dateStr) return '';

        // 이미 하이픈이 포함된 형식이면 그대로 반환
        if (String(dateStr).includes('-')) {
            return dateStr;
        }

        // 숫자만 있는 형식(YYYYMMDD)을 YYYY-MM-DD 형식으로 변환
        const formatted = String(dateStr).replace(/(\d{4})(\d{2})(\d{2})/, '$1-$2-$3');
        return formatted;
    }

    // 조회된 회사 정보로 폼 채우기
    function fillFormWithLookupData() {
        if (!lookupData) return;

        // 설립일 데이터 형식 변환
        let formattedEstablishmentDate = '';
        if (lookupData.establishment_date) {
            formattedEstablishmentDate = formatDateForInput(lookupData.establishment_date);
            console.log('원본 설립일:', lookupData.establishment_date);
            console.log('변환된 설립일:', formattedEstablishmentDate);
        }

        // 모든 필드를 복사하여 폼에 채우기
        companyData = {
            ...companyData,
            company_name: lookupData.company_name || '',
            representative: lookupData.representative || '',
            address: lookupData.address || '',
            phone_number: lookupData.phone_number || '',
            fax_number: lookupData.fax_number || '',
            website: lookupData.website || '',
            email: lookupData.email || '',
            company_type: lookupData.company_type || '',
            establishment_date: formattedEstablishmentDate,
            founding_date: lookupData.founding_date ? formatDateForInput(lookupData.founding_date) : '',
            employee_count: lookupData.employee_count || '',
            industry_code1: lookupData.industry_code1 || '',
            industry_code2: lookupData.industry_code2 || '',
            industry: lookupData.industry || '',
            main_product: lookupData.main_product || '',
            main_bank: lookupData.main_bank || '',
            main_branch: lookupData.main_branch || '',
            group_name: lookupData.group_name || '',
            stock_code: lookupData.stock_code || '',
            corporate_number: lookupData.corporate_number || '',
            english_name: lookupData.english_name || '',
            trade_name: lookupData.trade_name || '',
            fiscal_month: lookupData.fiscal_month || '',
            sales_year: lookupData.sales_year || '',
            recent_sales: lookupData.recent_sales || '',
            profit_year: lookupData.profit_year || '',
            recent_profit: lookupData.recent_profit || '',
            operating_profit_year: lookupData.operating_profit_year || '',
            recent_operating_profit: lookupData.recent_operating_profit || '',
            asset_year: lookupData.asset_year || '',
            recent_total_assets: lookupData.recent_total_assets || '',
            debt_year: lookupData.debt_year || '',
            recent_total_debt: lookupData.recent_total_debt || '',
            equity_year: lookupData.equity_year || '',
            recent_total_equity: lookupData.recent_total_equity || '',
            capital_year: lookupData.capital_year || '',
            recent_capital: lookupData.recent_capital || '',
            region1: lookupData.region1 || '',
            region2: lookupData.region2 || '',
            industry_major: lookupData.industry_major || '',
            industry_middle: lookupData.industry_middle || '',
            industry_small: lookupData.industry_small || '',
            latitude: lookupData.latitude || null,
            longitude: lookupData.longitude || null,
            // master_id 추가
            master_id: lookupData.master_id || null,
            // 추가 필드
            birth_year: lookupData.birth_year || null,
            family_shareholder_yn: lookupData.family_shareholder_yn || null,
            external_shareholder_yn: lookupData.external_shareholder_yn || null,
            financial_statement_year: lookupData.financial_statement_year || null,
            employees: lookupData.employees || lookupData.employee_count || null,
            total_assets: lookupData.total_assets || null,
            total_equity: lookupData.total_equity || null,
            sales_amount: lookupData.sales_amount || lookupData.revenue || null,
            net_income: lookupData.net_income || null,
            sme_type: lookupData.sme_type || null,
            research_info: lookupData.research_info || null,
            venture_confirmation_type: lookupData.venture_confirmation_type || null,
            venture_valid_from: lookupData.venture_valid_from || null,
            venture_valid_until: lookupData.venture_valid_until || null,
            confirming_authority: lookupData.confirming_authority || null,
            new_reconfirmation_code: lookupData.new_reconfirmation_code || null
        };

        // master_id가 있는지 로그로 확인
        if (lookupData.master_id) {
            console.log('조회된 master_id:', lookupData.master_id);
        } else {
            console.warn('조회된 데이터에 master_id가 없습니다.');
        }

        // 조회 데이터 플래그 설정 - 이 데이터는 조회된 데이터임을 표시
        isLookupData = true;

        showLookupConfirm = false;
        lookupData = null;

        toast.success('회사 정보가 자동으로 채워졌습니다.');
    }

    // 조회 확인 모달 닫기
    function closeLookupConfirm() {
        showLookupConfirm = false;
        lookupData = null;
    }

    function closeModal() {
        show = false;
        dispatch('close');

        // 상태 초기화

        // 조회 모달 상태 초기화
        showLookupConfirm = false;
        lookupData = null;
        isLookingUp = false;
        isLookupData = false; // 조회 데이터 플래그 초기화

        // 폼 초기화
        companyData = {
            company_name: '',
            business_registration_number: '',
            representative: '',
            address: '',
            phone_number: '',
            fax_number: '',
            website: '',
            email: '',
            company_type: '',
            establishment_date: '',
            founding_date: '',
            employee_count: '',
            industry_code1: '',
            industry_code2: '',
            industry: '',
            main_product: '',
            main_bank: '',
            main_branch: '',
            group_name: '',
            stock_code: '',
            corporate_number: '',
            english_name: '',
            trade_name: '',
            fiscal_month: '',
            sales_year: '',
            recent_sales: '',
            profit_year: '',
            recent_profit: '',
            operating_profit_year: '',
            recent_operating_profit: '',
            asset_year: '',
            recent_total_assets: '',
            debt_year: '',
            recent_total_debt: '',
            equity_year: '',
            recent_total_equity: '',
            capital_year: '',
            recent_capital: '',
            region1: '',
            region2: '',
            industry_major: '',
            industry_middle: '',
            industry_small: '',
            latitude: null,
            longitude: null,
            // master_id 초기화
            master_id: null,
            // 추가 필드
            birth_year: null,
            family_shareholder_yn: null,
            external_shareholder_yn: null,
            financial_statement_year: null,
            employees: null,
            total_assets: null,
            total_equity: null,
            sales_amount: null,
            net_income: null,
            sme_type: null,
            research_info: null,
            venture_confirmation_type: null,
            venture_valid_from: null,
            venture_valid_until: null,
            confirming_authority: null,
            new_reconfirmation_code: null
        };

        customerData = {
            representative: '',
            address: '',
            phone_number: '',
            email: ''
        };

        // 콜렉션 정보 초기화
        collectionData = {
            name: '',
            description: '',
            category: '',
            tags: '',
            date: '',
            memo: ''
        };

        // 가족 정보 초기화
        familyMembers = [];
    }

    // ESC 키 처리
    function handleKeyDown(event: KeyboardEvent) {
        if (event.key === 'Escape') {
            closeModal();
        }
    }

    $: if (show && modalElement) {
        document.body.appendChild(modalElement);
        window.addEventListener('keydown', handleKeyDown);
        document.body.style.overflow = 'hidden';
    } else if (modalElement) {
        window.removeEventListener('keydown', handleKeyDown);
        try {
            document.body.removeChild(modalElement);
        } catch (e) {}
        document.body.style.overflow = 'unset';
    }
</script>

{#if show}
    <!-- svelte-ignore a11y-no-static-element-interactions -->
    <div
        bind:this={modalElement}
        class="fixed inset-0 bg-black/60 w-full h-screen flex items-center justify-center z-99999999"
        in:fade={{ duration: 100 }}
        on:mousedown={closeModal}
    >
        {#if showLookupConfirm && lookupData}
            <!-- 회사 정보 조회 결과 확인 모달 -->
            <div
                class="absolute inset-0 bg-black/60 w-full h-screen flex items-center justify-center z-[999999999]"
                in:fade={{ duration: 100 }}
                on:mousedown|stopPropagation={closeLookupConfirm}
            >
                <div
                    class="rounded-2xl w-[40rem] max-w-[calc(100%-2rem)] bg-white dark:bg-gray-900 max-h-[85vh] shadow-3xl overflow-hidden flex flex-col"
                    in:flyAndScale
                    on:mousedown|stopPropagation={() => {}}
                >
                    <div class="px-4 py-3 border-b border-gray-200 dark:border-gray-800 flex items-center">
                        <Search size={20} class="text-blue-500 mr-2" />
                        <h2 class="text-base font-semibold dark:text-gray-200">
                            회사 정보 조회 결과
                        </h2>
                    </div>

                    <div class="px-4 py-3 overflow-y-auto flex-1">
                        <p class="text-sm text-gray-700 dark:text-gray-300 mb-3">
                            사업자등록번호로 조회한 회사 정보입니다. 이 정보로 폼을 채우시겠습니까?
                        </p>

                        <div class="bg-gray-50 dark:bg-gray-800 p-3 rounded-md mb-4 overflow-y-auto max-h-[50vh]">
                            <div class="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs min-w-0">
                                <div>
                                    <span class="font-medium">회사명:</span>
                                    <span class="break-all">{lookupData.company_name || '-'}</span>
                                </div>
                                <div>
                                    <span class="font-medium">대표자:</span>
                                    <span class="break-all">{lookupData.representative || '-'}</span>
                                </div>
                                <div class="col-span-1 sm:col-span-2">
                                    <span class="font-medium">주소:</span>
                                    <span class="break-all">{lookupData.address || '-'}</span>
                                </div>
                                <div>
                                    <span class="font-medium">전화번호:</span>
                                    <span>{lookupData.phone_number || '-'}</span>
                                </div>
                                <div>
                                    <span class="font-medium">팩스번호:</span>
                                    <span>{lookupData.fax_number || '-'}</span>
                                </div>
                                <div>
                                    <span class="font-medium">이메일:</span>
                                    <span>{lookupData.email || '-'}</span>
                                </div>
                                <div>
                                    <span class="font-medium">웹사이트:</span>
                                    <span>{lookupData.website || '-'}</span>
                                </div>
                                <div>
                                    <span class="font-medium">설립일:</span>
                                    <span>{lookupData.establishment_date || '-'}</span>
                                </div>
                                <div>
                                    <span class="font-medium">임직원 수:</span>
                                    <span>{lookupData.employee_count || '-'}</span>
                                </div>
                                <div>
                                    <span class="font-medium">업종:</span>
                                    <span>{lookupData.industry || '-'}</span>
                                </div>
                                <div>
                                    <span class="font-medium">주요 제품:</span>
                                    <span>{lookupData.main_product || '-'}</span>
                                </div>
                                <div>
                                    <span class="font-medium">주거래은행:</span>
                                    <span>{lookupData.main_bank || '-'}</span>
                                </div>
                                <div>
                                    <span class="font-medium">주거래지점:</span>
                                    <span>{lookupData.main_branch || '-'}</span>
                                </div>
                                <div>
                                    <span class="font-medium">그룹명:</span>
                                    <span>{lookupData.group_name || '-'}</span>
                                </div>
                                <div>
                                    <span class="font-medium">종목코드:</span>
                                    <span>{lookupData.stock_code || '-'}</span>
                                </div>
                                <div>
                                    <span class="font-medium">법인등록번호:</span>
                                    <span>{lookupData.corporate_number || '-'}</span>
                                </div>
                                <div>
                                    <span class="font-medium">영문명:</span>
                                    <span>{lookupData.english_name || '-'}</span>
                                </div>
                                <div>
                                    <span class="font-medium">상호:</span>
                                    <span>{lookupData.trade_name || '-'}</span>
                                </div>
                                <div>
                                    <span class="font-medium">결산월:</span>
                                    <span>{lookupData.fiscal_month || '-'}</span>
                                </div>

                                {#if lookupData.recent_sales}
                                <div>
                                    <span class="font-medium">최근 매출액:</span>
                                    <span>{lookupData.recent_sales || '-'}</span>
                                </div>
                                {/if}

                                {#if lookupData.recent_profit}
                                <div>
                                    <span class="font-medium">최근 순이익:</span>
                                    <span>{lookupData.recent_profit || '-'}</span>
                                </div>
                                {/if}

                                {#if lookupData.recent_operating_profit}
                                <div>
                                    <span class="font-medium">최근 영업이익:</span>
                                    <span>{lookupData.recent_operating_profit || '-'}</span>
                                </div>
                                {/if}

                                {#if lookupData.recent_total_assets}
                                <div>
                                    <span class="font-medium">최근 총자산:</span>
                                    <span>{lookupData.recent_total_assets || '-'}</span>
                                </div>
                                {/if}

                                {#if lookupData.recent_total_debt}
                                <div>
                                    <span class="font-medium">최근 총부채:</span>
                                    <span>{lookupData.recent_total_debt || '-'}</span>
                                </div>
                                {/if}

                                {#if lookupData.recent_total_equity}
                                <div>
                                    <span class="font-medium">최근 총자본:</span>
                                    <span>{lookupData.recent_total_equity || '-'}</span>
                                </div>
                                {/if}

                                <div>
                                    <span class="font-medium">지역1:</span>
                                    <span>{lookupData.region1 || '-'}</span>
                                </div>
                                <div>
                                    <span class="font-medium">지역2:</span>
                                    <span>{lookupData.region2 || '-'}</span>
                                </div>
                                <div>
                                    <span class="font-medium">대분류:</span>
                                    <span>{lookupData.industry_major || '-'}</span>
                                </div>
                                <div>
                                    <span class="font-medium">중분류:</span>
                                    <span>{lookupData.industry_middle || '-'}</span>
                                </div>
                                <div>
                                    <span class="font-medium">소분류:</span>
                                    <span>{lookupData.industry_small || '-'}</span>
                                </div>
                            </div>
                        </div>
                    </div>

                    <div class="px-4 py-3 border-t border-gray-200 dark:border-gray-800 flex justify-end gap-2">
                        <button
                            type="button"
                            class="px-3 py-1.5 bg-gray-200 hover:bg-gray-300 text-gray-800 dark:bg-gray-700 dark:hover:bg-gray-600 dark:text-white rounded-md transition-colors text-sm"
                            on:click={closeLookupConfirm}
                        >
                            취소
                        </button>
                        <button
                            type="button"
                            class="px-3 py-1.5 bg-transparent border border-blue-500 text-blue-500 hover:text-blue-600 hover:border-blue-600 rounded-md transition-colors text-sm"
                            on:click={fillFormWithLookupData}
                        >
                            채우기
                        </button>
                    </div>
                </div>
            </div>
        {/if}


        <div
            class="rounded-2xl w-[38rem] max-w-[calc(100%-2rem)] bg-gray-50 dark:bg-gray-950 max-h-[85vh] shadow-3xl overflow-hidden flex flex-col"
            in:flyAndScale
            on:mousedown={(e) => e.stopPropagation()}
        >
            <div class="px-4 py-1.5 border-b border-gray-200 dark:border-gray-800">
                <h2 class="text-base font-semibold dark:text-gray-200">
                    {itemType === 'company' ? '기업 추가' :
                     itemType === 'customer' ? '고객 추가' :
                     '콜렉션 추가'}
                </h2>
            </div>

            <form on:submit|preventDefault={handleSubmit} class="px-4 py-1 overflow-y-auto flex-1">
                {#if !hideTypeTabs}
                <div class="md:col-span-2 mb-3 border-b border-gray-200 dark:border-gray-800">
                    <div class="flex">
                        <button
                            type="button"
                            class="py-1 px-4 text-sm font-medium transition-colors duration-200 focus:outline-none {itemType === 'company' ? 'text-blue-600 border-b-2 border-blue-600 dark:text-blue-400 dark:border-blue-400' : 'text-gray-600 hover:text-gray-700 dark:text-gray-400 dark:hover:text-gray-300'}"
                            on:click={() => itemType = 'company'}
                        >
                            기업
                        </button>
                        <button
                            type="button"
                            class="py-1 px-4 text-sm font-medium transition-colors duration-200 focus:outline-none {itemType === 'customer' ? 'text-blue-600 border-b-2 border-blue-600 dark:text-blue-400 dark:border-blue-400' : 'text-gray-600 hover:text-gray-700 dark:text-gray-400 dark:hover:text-gray-300'}"
                            on:click={() => itemType = 'customer'}
                        >
                            고객
                        </button>
                        <button
                            type="button"
                            class="py-1 px-4 text-sm font-medium transition-colors duration-200 focus:outline-none {itemType === 'collection' ? 'text-blue-600 border-b-2 border-blue-600 dark:text-blue-400 dark:border-blue-400' : 'text-gray-600 hover:text-gray-700 dark:text-gray-400 dark:hover:text-gray-300'}"
                            on:click={() => itemType = 'collection'}
                        >
                            콜렉션
                        </button>
                    </div>
                </div>
                {/if}

                {#if itemType === 'company'}
                    <div class="grid grid-cols-1 md:grid-cols-2 gap-1.5">
                        <div class="form-group">
                            <label for="company_name" class="block text-xs font-medium text-gray-700 dark:text-gray-300 mb-0">
                                회사명 <span class="text-red-500">*</span>
                            </label>
                            <input
                                type="text"
                                id="company_name"
                                bind:value={companyData.company_name}
                                class="w-full px-2 py-0.5 text-sm border-b border-gray-300 dark:border-gray-700 dark:bg-gray-800 dark:text-gray-200 focus:outline-none focus:ring-0 focus:border-b-blue-500"
                                required
                            />
                        </div>

                        <div class="form-group">
                            <label for="business_registration_number" class="block text-xs font-medium text-gray-700 dark:text-gray-300 mb-0">
                                사업자 번호 <span class="text-red-500">*</span>
                            </label>
                            <div class="flex h-7">
                                <input
                                    type="text"
                                    id="business_registration_number"
                                    bind:value={companyData.business_registration_number}
                                    maxlength="12"
                                    class="flex-1 px-2 py-0.5 text-sm border-b border-gray-300 dark:border-gray-700 dark:bg-gray-800 dark:text-gray-200 focus:outline-none focus:ring-0 focus:border-b-blue-500 h-7"
                                    required
                                />
                                <button
                                    type="button"
                                    class="px-2.5 py-0.5 bg-blue-50 hover:bg-blue-100 text-blue-600 border border-blue-300 rounded-md transition-colors flex items-center h-7"
                                    on:click={lookupCompanyByBrn}
                                    disabled={isLookingUp || !companyData.business_registration_number}
                                >
                                    {#if isLookingUp}
                                        <Loader2 size={14} class="animate-spin" />
                                    {:else}
                                        <Search size={14} />
                                    {/if}
                                    <span class="ml-1 text-xs whitespace-nowrap">조회</span>
                                </button>
                            </div>
                        </div>

                        <div class="form-group">
                            <label for="representative" class="block text-xs font-medium text-gray-700 dark:text-gray-300 mb-0">
                                대표자
                            </label>
                            <input
                                type="text"
                                id="representative"
                                bind:value={companyData.representative}
                                class="w-full px-2 py-0.5 text-sm border-b border-gray-300 dark:border-gray-700 dark:bg-gray-800 dark:text-gray-200 focus:outline-none focus:ring-0 focus:border-b-blue-500"
                            />
                        </div>

                        <div class="form-group">
                            <label for="establishment_date" class="block text-xs font-medium text-gray-700 dark:text-gray-300 mb-0">
                                설립일
                            </label>
                            <input
                                type="date"
                                id="establishment_date"
                                bind:value={companyData.establishment_date}
                                class="w-full px-2 py-0.5 text-sm border-b border-gray-300 dark:border-gray-700 dark:bg-gray-800 dark:text-gray-200 focus:outline-none focus:ring-0 focus:border-b-blue-500"
                            />
                        </div>

                        <div class="form-group md:col-span-2">
                            <label for="address" class="block text-xs font-medium text-gray-700 dark:text-gray-300 mb-0">
                                주소
                            </label>
                            <input
                                type="text"
                                id="address"
                                bind:value={companyData.address}
                                class="w-full px-2 py-0.5 text-sm border-b border-gray-300 dark:border-gray-700 dark:bg-gray-800 dark:text-gray-200 focus:outline-none focus:ring-0 focus:border-b-blue-500"
                            />
                        </div>

                        <div class="form-group">
                            <label for="phone_number" class="block text-xs font-medium text-gray-700 dark:text-gray-300 mb-0">
                                전화번호
                            </label>
                            <input
                                type="text"
                                id="phone_number"
                                bind:value={companyData.phone_number}
                                class="w-full px-2 py-0.5 text-sm border-b border-gray-300 dark:border-gray-700 dark:bg-gray-800 dark:text-gray-200 focus:outline-none focus:ring-0 focus:border-b-blue-500"
                            />
                        </div>

                        <div class="form-group">
                            <label for="website" class="block text-xs font-medium text-gray-700 dark:text-gray-300 mb-0">
                                웹사이트
                            </label>
                            <input
                                type="url"
                                id="website"
                                bind:value={companyData.website}
                                class="w-full px-2 py-0.5 text-sm border-b border-gray-300 dark:border-gray-700 dark:bg-gray-800 dark:text-gray-200 focus:outline-none focus:ring-0 focus:border-b-blue-500"
                                placeholder="https://example.com"
                            />
                        </div>

                        <div class="form-group">
                            <label for="email" class="block text-xs font-medium text-gray-700 dark:text-gray-300 mb-0">
                                이메일
                            </label>
                            <input
                                type="email"
                                id="email"
                                bind:value={companyData.email}
                                class="w-full px-2 py-0.5 text-sm border-b border-gray-300 dark:border-gray-700 dark:bg-gray-800 dark:text-gray-200 focus:outline-none focus:ring-0 focus:border-b-blue-500"
                            />
                        </div>

                        <div class="form-group">
                            <label for="employee_count" class="block text-xs font-medium text-gray-700 dark:text-gray-300 mb-0">
                                직원 수
                            </label>
                            <input
                                type="number"
                                id="employee_count"
                                bind:value={companyData.employee_count}
                                class="w-full px-2 py-0.5 text-sm border-b border-gray-300 dark:border-gray-700 dark:bg-gray-800 dark:text-gray-200 focus:outline-none focus:ring-0 focus:border-b-blue-500"
                            />
                        </div>

                        <div class="md:col-span-2 mt-0.5">
                            <h3 class="text-xs font-semibold text-gray-500 mb-0.5">업종 정보</h3>
                        </div>

                        <div class="form-group">
                            <label for="industry" class="block text-xs font-medium text-gray-700 dark:text-gray-300 mb-0">
                                업종
                            </label>
                            <input
                                type="text"
                                id="industry"
                                bind:value={companyData.industry}
                                class="w-full px-2 py-0.5 text-sm border-b border-gray-300 dark:border-gray-700 dark:bg-gray-800 dark:text-gray-200 focus:outline-none focus:ring-0 focus:border-b-blue-500"
                            />
                        </div>

                        <div class="form-group">
                            <label for="main_product" class="block text-xs font-medium text-gray-700 dark:text-gray-300 mb-0">
                                주요상품
                            </label>
                            <input
                                type="text"
                                id="main_product"
                                bind:value={companyData.main_product}
                                class="w-full px-2 py-0.5 text-sm border-b border-gray-300 dark:border-gray-700 dark:bg-gray-800 dark:text-gray-200 focus:outline-none focus:ring-0 focus:border-b-blue-500"
                            />
                        </div>
                    </div>
                {:else if itemType === 'customer'}
                    <div class="grid grid-cols-1 md:grid-cols-2 gap-1.5">

                        <div class="form-group md:col-span-2">
                            <label for="customer_representative" class="block text-xs font-medium text-gray-700 dark:text-gray-300 mb-0">
                                성명 <span class="text-red-500">*</span>
                            </label>
                            <input
                                type="text"
                                id="customer_representative"
                                bind:value={customerData.representative}
                                class="w-full px-2 py-0.5 text-sm border-b border-gray-300 dark:border-gray-700 dark:bg-gray-800 dark:text-gray-200 focus:outline-none focus:ring-0 focus:border-b-blue-500"
                                required
                            />
                        </div>

                        <div class="form-group md:col-span-2">
                            <label for="customer_address" class="block text-xs font-medium text-gray-700 dark:text-gray-300 mb-0">
                                주소
                            </label>
                            <input
                                type="text"
                                id="customer_address"
                                bind:value={customerData.address}
                                class="w-full px-2 py-0.5 text-sm border-b border-gray-300 dark:border-gray-700 dark:bg-gray-800 dark:text-gray-200 focus:outline-none focus:ring-0 focus:border-b-blue-500"
                            />
                        </div>

                        <div class="form-group">
                            <label for="customer_phone" class="block text-xs font-medium text-gray-700 dark:text-gray-300 mb-0">
                                전화번호
                            </label>
                            <input
                                type="text"
                                id="customer_phone"
                                bind:value={customerData.phone_number}
                                class="w-full px-2 py-0.5 text-sm border-b border-gray-300 dark:border-gray-700 dark:bg-gray-800 dark:text-gray-200 focus:outline-none focus:ring-0 focus:border-b-blue-500"
                            />
                        </div>

                        <div class="form-group">
                            <label for="customer_email" class="block text-xs font-medium text-gray-700 dark:text-gray-300 mb-0">
                                이메일
                            </label>
                            <input
                                type="email"
                                id="customer_email"
                                bind:value={customerData.email}
                                class="w-full px-2 py-0.5 text-sm border-b border-gray-300 dark:border-gray-700 dark:bg-gray-800 dark:text-gray-200 focus:outline-none focus:ring-0 focus:border-b-blue-500"
                            />
                        </div>

                        <div class="form-group md:col-span-2 mt-3">
                            <div class="flex justify-between items-center mb-1">
                                <label class="block text-xs font-medium text-gray-700 dark:text-gray-300">가족 정보</label>
                                <button
                                    type="button"
                                    class="flex items-center gap-1 text-xs text-blue-500 hover:text-blue-600"
                                    on:click={addFamilyMember}
                                >
                                    <PlusCircle size={14} />
                                    가족 추가
                                </button>
                            </div>

                            
                            {#each familyMembers as member, index}
                                <div class="border border-gray-200 dark:border-gray-700 rounded-md p-2 mb-1 mt-1">
                                    <div class="flex justify-between mb-1">
                                        <h4 class="text-xs font-medium text-gray-600 dark:text-gray-400">가족 {index + 1}</h4>
                                        <button
                                            type="button"
                                            class="text-red-500 hover:text-red-600"
                                            on:click={() => removeFamilyMember(index)}
                                        >
                                            <Trash2 size={14} />
                                        </button>
                                    </div>

                                    <div class="grid grid-cols-2 gap-1">
                                        <div>
                                            <label class="block text-xs font-medium text-gray-700 dark:text-gray-300">이름</label>
                                            <input
                                                type="text"
                                                bind:value={member.name}
                                                class="w-full px-2 py-0.5 text-xs border-b border-gray-300 focus:outline-none focus:ring-0 focus:border-b-blue-500"
                                            />
                                        </div>

                                        <div>
                                            <label class="block text-xs font-medium text-gray-700 dark:text-gray-300">관계</label>
                                            <input
                                                type="text"
                                                bind:value={member.relation}
                                                class="w-full px-2 py-0.5 text-xs border-b border-gray-300 focus:outline-none focus:ring-0 focus:border-b-blue-500"
                                            />
                                        </div>

                                        <div>
                                            <label class="block text-xs font-medium text-gray-700 dark:text-gray-300">생년월일</label>
                                            <input
                                                type="date"
                                                bind:value={member.birth_date}
                                                class="w-full px-2 py-0.5 text-xs border-b border-gray-300 focus:outline-none focus:ring-0 focus:border-b-blue-500"
                                            />
                                        </div>

                                        <div>
                                            <label class="block text-xs font-medium text-gray-700 dark:text-gray-300">메모</label>
                                            <input
                                                type="text"
                                                bind:value={member.memo}
                                                class="w-full px-2 py-0.5 text-xs border-b border-gray-300 focus:outline-none focus:ring-0 focus:border-b-blue-500"
                                            />
                                        </div>
                                    </div>
                                </div>
                            {/each}
                        </div>
                    </div>
                {:else}
                    <div class="grid grid-cols-1 md:grid-cols-2 gap-1.5">
                        <div class="form-group md:col-span-2">
                            <label for="collection_name" class="block text-xs font-medium text-gray-700 dark:text-gray-300 mb-0">
                                콜렉션 이름 <span class="text-red-500">*</span>
                            </label>
                            <input
                                type="text"
                                id="collection_name"
                                bind:value={collectionData.name}
                                class="w-full px-2 py-0.5 text-sm border-b border-gray-300 dark:border-gray-700 dark:bg-gray-800 dark:text-gray-200 focus:outline-none focus:ring-0 focus:border-b-blue-500"
                                required
                            />
                        </div>

                        <div class="form-group md:col-span-2">
                            <label for="collection_description" class="block text-xs font-medium text-gray-700 dark:text-gray-300 mb-0">
                                설명/개요
                            </label>
                            <textarea
                                id="collection_description"
                                bind:value={collectionData.description}
                                class="w-full px-2 py-0.5 text-sm border-b border-gray-300 dark:border-gray-700 dark:bg-gray-800 dark:text-gray-200 focus:outline-none focus:ring-0 focus:border-b-blue-500"
                                rows="2"
                            ></textarea>
                        </div>

                        <div class="form-group">
                            <label for="collection_category" class="block text-xs font-medium text-gray-700 dark:text-gray-300 mb-0">
                                카테고리
                            </label>
                            <input
                                type="text"
                                id="collection_category"
                                bind:value={collectionData.category}
                                class="w-full px-2 py-0.5 text-sm border-b border-gray-300 dark:border-gray-700 dark:bg-gray-800 dark:text-gray-200 focus:outline-none focus:ring-0 focus:border-b-blue-500"
                            />
                        </div>

                        <div class="form-group">
                            <label for="collection_date" class="block text-xs font-medium text-gray-700 dark:text-gray-300 mb-0">
                                날짜
                            </label>
                            <input
                                type="date"
                                id="collection_date"
                                bind:value={collectionData.date}
                                class="w-full px-2 py-0.5 text-sm border-b border-gray-300 dark:border-gray-700 dark:bg-gray-800 dark:text-gray-200 focus:outline-none focus:ring-0 focus:border-b-blue-500"
                            />
                        </div>

                        <div class="form-group md:col-span-2">
                            <label for="collection_tags" class="block text-xs font-medium text-gray-700 dark:text-gray-300 mb-0">
                                태그 (쉼표로 구분)
                            </label>
                            <input
                                type="text"
                                id="collection_tags"
                                bind:value={collectionData.tags}
                                class="w-full px-2 py-0.5 text-sm border-b border-gray-300 dark:border-gray-700 dark:bg-gray-800 dark:text-gray-200 focus:outline-none focus:ring-0 focus:border-b-blue-500"
                                placeholder="예: 문서, 계약서, 중요"
                            />
                        </div>

                        <div class="form-group md:col-span-2">
                            <label for="collection_memo" class="block text-xs font-medium text-gray-700 dark:text-gray-300 mb-0">
                                메모/추가 정보
                            </label>
                            <textarea
                                id="collection_memo"
                                bind:value={collectionData.memo}
                                class="w-full px-2 py-0.5 text-sm border-b border-gray-300 dark:border-gray-700 dark:bg-gray-800 dark:text-gray-200 focus:outline-none focus:ring-0 focus:border-b-blue-500"
                                rows="3"
                            ></textarea>
                        </div>
                    </div>
                {/if}

                <div class="flex justify-end gap-1 mb-2 mt-2 border-gray-200 dark:border-gray-800">
                    <button
                        type="button"
                        class="px-2 py-0.5 bg-gray-200 hover:bg-gray-300 text-gray-800 dark:bg-gray-700 dark:hover:bg-gray-600 dark:text-white rounded-md transition-colors text-xs"
                        on:click={closeModal}
                        disabled={isSubmitting}
                    >
                        취소
                    </button>
                    <button
                        type="submit"
                        class="px-2 py-0.5 bg-transparent border border-blue-500 text-blue-500 hover:text-blue-600 rounded-md transition-colors disabled:opacity-70 disabled:cursor-not-allowed text-xs"
                        disabled={isSubmitting}
                    >
                        {isSubmitting ? '저장 중...' : '저장'}
                    </button>
                </div>
            </form>
        </div>
    </div>
{/if}

<style>
    .form-group {
        margin-bottom: 0.125rem;
    }
    form {
        max-height: calc(85vh - 6rem);
        overflow-y: auto;
        width: 100%;
        min-width: 0;
    }
    input, textarea, select {
        width: 100%;
        min-width: 0;
    }
    .grid {
        min-width: 0;
        width: 100%;
    }
    /* 텍스트 줄바꿈 처리 */
    span, label, p, h2, h3, h4 {
        overflow-wrap: break-word;
        word-wrap: break-word;
        word-break: break-word;
    }
    /* 그리드 셀 내용 처리 */
    .grid > div {
        min-width: 0;
        overflow: hidden;
        text-overflow: ellipsis;
    }
</style>