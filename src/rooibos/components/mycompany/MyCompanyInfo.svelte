<!-- MyCompanyInfo.svelte -->
<script lang="ts">
	import Fuse from 'fuse.js';
	import { toast } from 'svelte-sonner';
	import { v4 as uuidv4 } from 'uuid';

	import { onMount, getContext, onDestroy, tick } from 'svelte';
	import { debounce } from 'lodash-es';
	const i18n = getContext('i18n');

	import { page } from '$app/stores';
	import { showSidebar, knowledge as _knowledge, user, mobile, chats } from '$lib/stores';

	import { uploadFile, getFileById } from '$lib/apis/files';
	import { updateFileFilenameById } from '$rooibos/apis/files';

	import { transcribeAudio } from '$lib/apis/audio';
	import { blobToFile } from '$lib/utils';

	import Spinner from '$lib/components/common/Spinner.svelte';
	import Files from './CorpBookmarksBase/Files.svelte';
	import AddFilesPlaceholder from '$lib/components/AddFilesPlaceholder.svelte';

	import AddContentMenu from './CorpBookmarksBase/AddContentMenu.svelte';
	import NoteEditor from '$rooibos/components/note/NoteEditor.svelte';

	import SyncConfirmDialog from '$lib/components/common/ConfirmDialog.svelte';
	import MenuLines from '$lib/components/icons/MenuLines.svelte';
	import { WEBUI_API_BASE_URL } from '$lib/constants';
	import { goto } from '$app/navigation';
	import ActionButtons from '../common/ActionButtons.svelte';
	import CompanyDetail from '$rooibos/components/company/CompanyDetail.svelte';
	import { get } from 'svelte/store';
	import LockClosed from '$lib/components/icons/LockClosed.svelte';
	import Modal from '$lib/components/common/Modal.svelte';
	import RooibosAccessControlModal from '../accesscontrol/RooibosAccessControlModal.svelte';
	import Messages from '$lib/components/chat/Messages.svelte';
	import { convertMessagesToHistory, createMessagesList } from '$lib/utils';
	import { getUserById } from '$lib/apis/users';
	import { formatDate } from '$rooibos/components/common/helper';
	import { formatFileSize } from '$lib/utils';
	import { selectedCompanyInfo } from '$rooibos/stores';
	import { archiveChatById } from '$lib/apis/chats';
	import DocumentArrowUpSolid from '$lib/components/icons/DocumentArrowUpSolid.svelte';
	import Dropdown from '$lib/components/common/Dropdown.svelte';
	import { DropdownMenu } from 'bits-ui';
	import { fly, scale } from 'svelte/transition';
	import { config } from '$lib/stores';
	import { createPicker } from '$lib/utils/google-drive-picker';
	import { flyAndScale } from '$lib/utils/transitions/index';
	import { rooibosUpdateFileDataContentById } from '$rooibos/apis/company/company';
	import { pickAndDownloadFile } from '$lib/utils/onedrive-file-picker';

	export let isPrivateCompany = false;
	export let companyId = '';
	export let entityType = 'company'; // Default to 'company' if not specified
	let entityTypeValue = '';

	let companyDetailRef: CompanyDetail; // CompanyDetail 컴포넌트 참조 추가

	// 편집 가능한 데이터 객체 타입 정의
	interface EditableData {
		representative?: string;
		address?: string;
		cri_company_size?: string;
		phone_number?: string;
		establishment_date?: string;
		employee_count?: number | string;
		fiscal_month?: number | string;
		main_bank?: string;
		website?: string;
		email?: string;
		[key: string]: any;
	}

	let editableData: EditableData = {};
	let isSaving = false;

	// 여기서 데이터 저장 함수를 제거합니다.

	type Bookmark = {
		id: string;
		company_id: string;
		company_name: string;
		roadAddress?: string;
		address?: string;
		category?: string[];
		business_registration_number?: number;
		industry?: string;
		representative?: string;
		birth_date?: string;
		establishment_date?: string;
		employee_count?: number;
		phone_number?: string;
		website?: string;
		distance_from_user?: number;
		created_at?: string;
		updated_at?: string;
		files: any[];
		master_id: string;
		latitude: string;
		longitude: string;
		bookmark_id?: string | null;
		bookmark_user_id?: string;
		fax_number?: string;
		email?: string;
		company_type?: string;
		entity_type?: string;
		founding_date?: string;
		industry_code1?: string;
		industry_code2?: string;
		main_product?: string;
		main_bank?: string;
		main_branch?: string;
		group_name?: string;
		stock_code?: string;
		corporate_number?: string;
		english_name?: string;
		trade_name?: string;
		fiscal_month?: string;
		region1?: string;
		region2?: string;
		industry_major?: string;
		industry_middle?: string;
		industry_small?: string;
		sme_type?: { sme_type: string; certificate_expiry_date: string }[];
		research_info?: {
			lab_name: string;
			lab_location: string;
			first_approval_date: string;
			research_field: string;
			division: string;
		}[];
		birth_year?: string;
		foundation_year?: string;
		is_family_shareholder?: string;
		access_control?: {
			read?: {
				group_ids: string[];
				user_ids: string[];
			};
			write?: {
				group_ids: string[];
				user_ids: string[];
			};
		} | null;
	};

	type FinancialData = {
		financial_company_id: string;
		year: string;
		revenue?: number;
		net_income?: number;
		operating_income?: number;
		total_assets?: number;
		total_liabilities?: number;
		total_equity?: number;
		capital_stock?: number;
		corporate_tax?: number;
		current_assets?: number;
		quick_assets?: number;
		inventory?: number;
		non_current_assets?: number;
		investment_assets?: number;
		tangible_assets?: number;
		intangible_assets?: number;
		current_liabilities?: number;
		non_current_liabilities?: number;
		retained_earnings?: number;
		profit?: number;
		sales_cost?: number;
		sales_profit?: number;
		sga?: number;
		other_income?: number;
		other_expenses?: number;
		pre_tax_income?: number;
	};

	let largeScreen = true;
	let isMobileOrTablet = false;
	let isIOSDevice = false; // iOS 기기 감지 변수 추가
	let pane: any;
	let showSidepanel = true;
	let minSize = 0;
	let bookmark: Bookmark | null = null;
	let financialData: FinancialData | null = null;
	let query = '';
	let showSyncConfirmModal = false;
	let showAccessControlModal = false;
	let chatList: any = null;
	let inputFiles: any = null;
	let filteredItems: any = [];
	let memoItems: any = [];
	let filteredMemoItems: any = [];
	let filteredFileItems: any = [];
	let filteredChatItems: any = [];
	let selectedFile: any = null;
	let selectedFileId: any = null;
	let tempFileForNoteEditor: any = { id: 'temp-id' };
	let fuse: any = null;
	let memoFuse: any = null;
	let chatFuse: any = null;
	let debounceTimeout: any = null;
	let mediaQuery: any;
	let id: any = null;
	let isShared = false;
	let pendingDeleteMemoId: string | null = null;
	let showDeleteMemoConfirm = false;
	let pendingDeleteFileId: string | null = null;
	let showDeleteFileConfirm = false;
	let pendingDeleteChatId: string | null = null;
	let showDeleteChatConfirm = false;
	let isCreatingMemo = false; // 메모 생성 중 플래그 추가

	const currentUser = get(user);

	let userCache = new Map();

	async function getUserInfo(userId: string) {
		if (userCache.has(userId)) {
			return userCache.get(userId);
		}

		try {
			const response = await fetch(`${WEBUI_API_BASE_URL}/users/${userId}`, {
				method: 'GET',
				headers: {
					'Content-Type': 'application/json',
					'Authorization': `Bearer ${localStorage.token}`
				}
			});

			if (!response.ok) {
				throw new Error('사용자 정보를 가져오는데 실패했습니다.');
			}

			const data = await response.json();
			userCache.set(userId, data);
			return data;
		} catch (error) {
			console.error('사용자 정보 조회 오류:', error);
			return { name: '알 수 없는 사용자' };
		}
	}

	let previousModalState = false;
	let previousAccessControlModalState = false;

	let showChatModal = false;
	let sharedChat: any = null;
	let sharedChatHistory = {
		messages: {},
		currentId: null
	};
	let sharedChatMessages: any[] = [];
	let sharedChatTitle = '';
	let sharedChatAutoScroll = true;
	let sharedChatUser: any = null;
	let sharedChatSelectedModels = [''];
	let showMemosSection = true;
	let showFilesSection = true;
	let showChatsSection = true;
	let memoQuery = '';
	let fileQuery = '';
	let chatQuery = '';

	let contentType = 'company';

	// contentType을 결정하는 함수를 만듭니다
	function determineContentType() {
		if (selectedFileId && selectedFile) {
			if (selectedFile.meta?.name?.toLowerCase().endsWith('.txt')) {
				return 'memo';
			} else {
				return 'file';
			}
		} else if (sharedChat) {
			return 'chat';
		} else {
			return 'company';
		}
	}

	// 반응형 변수들이 변경될 때만 contentType을 업데이트합니다
	$: contentType = determineContentType();

	$: if (companyId) {
		loadCompanyData();
	}

	function handleModalStateChange(currentModalState: boolean) {
		if (previousModalState && !currentModalState) {
				selectedFileId = null;
				selectedFile = null;
		}
		previousModalState = currentModalState;
	}

	function handleAccessControlModalStateChange(currentModalState: boolean) {
		previousAccessControlModalState = currentModalState;
	}

	$: handleAccessControlModalStateChange(showAccessControlModal);

	$: if (bookmark && bookmark.files) {
		memoItems = bookmark.files.filter(file =>
			file.meta && file.meta.name && file.meta.name.toLowerCase().endsWith('.txt')
		).sort((a, b) => new Date(b.created_at || 0) - new Date(a.created_at || 0));

		filteredItems = bookmark.files.filter(file =>
			!file.meta || !file.meta.name || !file.meta.name.toLowerCase().endsWith('.txt')
		).sort((a, b) => new Date(b.created_at || 0) - new Date(a.created_at || 0));
	}

	$: {
		if (memoItems && memoItems.length > 0) {
			if (!memoFuse || memoFuse.size !== memoItems.length) {
				memoFuse = new Fuse(memoItems, {
					keys: ['meta.name', 'meta.description']
				});
			}

			if (memoQuery) {
				filteredMemoItems = memoFuse.search(memoQuery).map((result: any) => result.item);
			} else {
				filteredMemoItems = memoItems;
			}
		} else {
			filteredMemoItems = [];
		}
	}

	$: {
		if (filteredItems && filteredItems.length > 0) {
			if (!fuse || fuse.size !== filteredItems.length) {
				fuse = new Fuse(filteredItems, {
					keys: ['meta.name', 'meta.description']
				});
			}

			if (fileQuery) {
				filteredFileItems = fuse.search(fileQuery).map((result: any) => result.item);
			} else {
				filteredFileItems = filteredItems;
			}
		} else {
			filteredFileItems = [];
		}
	}

	$: {
		if (chatList && chatList.length > 0) {
			if (!chatFuse || chatFuse.size !== chatList.length) {
				chatFuse = new Fuse(chatList, {
					keys: ['title']
				});
			}

			if (chatQuery) {
				filteredChatItems = chatFuse.search(chatQuery).map((result: any) => result.item);
			} else {
				filteredChatItems = chatList;
			}
		} else {
			filteredChatItems = [];
		}
	}

	$: if (fuse) { }
	$: if (memoFuse) { }

	$: if (selectedFileId) {
		const file = (bookmark?.files ?? []).find((file) => file.id === selectedFileId);
		if (file) {
			if (!file.data) {
				// 파일 데이터가 없으면 API에서 가져오기
				(async () => {
					try {
						// 선택된 파일 ID를 로컬 변수에 저장하여 비동기 연산 중 변경되는 것을 방지
						const currentFileId = selectedFileId;

						const fileData = await getFileById(localStorage.token, currentFileId);

						// 로드 중에 selectedFileId가 변경되었는지 확인
						if (currentFileId !== selectedFileId) {
							console.log('파일 로드 중 selectedFileId가 변경됨');
							return; // selectedFileId가 변경됐으면 중단
						}

						// 가져온 데이터로 파일 업데이트
						if (fileData) {
							// 새 파일 객체 생성
							const newFile = {
								...file,
								...fileData,
								data: fileData.data || { content: '' }
							};

							// selectedFile 업데이트
							selectedFile = newFile;

							// 북마크 파일 목록에도 업데이트
							if (bookmark && bookmark.files) {
								bookmark.files = bookmark.files.map(f => {
									if (f.id === currentFileId) {
										return newFile;
									}
									return f;
								});

								// 메모와 일반 파일 재분류
								memoItems = bookmark.files.filter(file =>
									file.meta && file.meta.name && file.meta.name.toLowerCase().endsWith('.txt')
								);

								filteredItems = bookmark.files.filter(file =>
									!file.meta || !file.meta.name || !file.meta.name.toLowerCase().endsWith('.txt')
								);
							}

							// NoteEditor 컴포넌트 내용 업데이트
							if (contentType === 'memo' && noteEditor && newFile?.meta?.name?.toLowerCase().endsWith('.txt')) {
								// tick을 사용하여 DOM 업데이트 보장
								await tick();

								if (noteEditor.setContent && noteEditor.setTitle) {
									const title = newFile?.meta?.name ? newFile.meta.name.replace('.txt', '') : '무제';
									const content = newFile?.data?.content || '<p></p>';

									noteEditor.setTitle(title);
									await noteEditor.setContent(content);
								}
							}
						}
					} catch (error) {
						console.error('파일 데이터 로드 중 오류:', error);
						// 로드 실패 시 선택 상태 초기화
						if (selectedFileId === file.id) {
							selectedFile = { ...file, data: { content: '파일 내용을 불러올 수 없습니다.' } };
						}
					}
				})();
			} else {
				selectedFile = file;

				// NoteEditor 컴포넌트 내용 업데이트
				if (contentType === 'memo' && noteEditor && file?.meta?.name?.toLowerCase().endsWith('.txt')) {
					(async () => {
						await tick(); // 비동기 처리 및 DOM 업데이트 보장

						if (noteEditor && noteEditor.setContent && noteEditor.setTitle) {
							const title = file?.meta?.name ? file.meta.name.replace('.txt', '') : '무제';
							const content = file?.data?.content || '<p></p>';

							noteEditor.setTitle(title);
							await noteEditor.setContent(content);
						}
					})();
				}
			}
		} else {
			// 파일이 bookmark.files에 없으면 선택 상태 초기화
			selectedFile = null;
			selectedFileId = null;
		}
	} else {
		selectedFile = null;
	}

	const createFileFromText = (name: string, content: string) => {
		let cleanedName = name;
		while(cleanedName.toLowerCase().endsWith('.txt')) {
			cleanedName = cleanedName.substring(0, cleanedName.length - 4);
		}

		const fileName = cleanedName + '.txt';
		const blob = new Blob([content], { type: 'text/plain' });
		const file = blobToFile(blob, fileName);

		return file;
	};

	const createAndUploadMemo = async (name, content) => {
		// 중복 실행 방지
		if (isCreatingMemo) {
			console.log('메모 생성이 이미 진행 중입니다.');
			return;
		}

		// 초기 상태 설정
		selectedFileId = null;
		selectedFile = null;
		isCreatingMemo = true; // 메모 생성 시작

		// 중복된 항목 체크와 임시 아이템 생성을 위한 변수
		let tempItemId: string | null = null;
		let uploadedFileId: string | null = null;

		// 기본 메모 이름 설정
		let baseName = name || '새 메모';

		try {

			// 중복된 이름이 있는지 확인하고 번호 생성
			if (memoItems && memoItems.length > 0) {
				// 현재 메모 이름들을 가져옴 (생성 중인 항목 제외)
				const existingNames = memoItems
					.filter(memo => !memo.isCreating) // 생성 중인 항목은 제외
					.map(memo => memo.meta?.name ? memo.meta.name.replace(/\.txt$/, '') : '')
					.filter(name => name !== '');

				// 기본 이름이 이미 존재하는지 확인
				if (existingNames.includes(baseName)) {
					// 숫자가 붙은 이름들 찾기 (새 메모1, 새 메모2 등)
					const regex = new RegExp(`^${baseName}(\\d+)$`);
					const numbers = existingNames
						.map(name => {
							const match = name.match(regex);
							return match ? parseInt(match[1], 10) : -1;
						})
						.filter(num => num !== -1);

					// 사용 가능한 가장 작은 번호 찾기
					let nextNumber = 1;
					if (numbers.length > 0) {
						numbers.sort((a, b) => a - b);

						// 번호 사이의 빈 자리 찾기
						for (let i = 0; i < numbers.length; i++) {
							if (numbers[i] !== i + 1) {
								nextNumber = i + 1;
								break;
							}

							// 모든 번호가 연속적이면 마지막 번호 + 1 사용
							if (i === numbers.length - 1) {
								nextNumber = numbers[i] + 1;
							}
						}
					}

					// 새 이름 생성
					baseName = `${baseName}${nextNumber}`;
				}
			}

			// 이름에서 모든 .txt 확장자 제거
			let cleanedName = baseName;
			while(cleanedName.toLowerCase().endsWith('.txt')) {
				cleanedName = cleanedName.substring(0, cleanedName.length - 4);
			}

			// 확장자를 한 번만 추가하여 파일 생성
			const file = createFileFromText(cleanedName, content || '<p></p>');
			tempItemId = uuidv4();

			// 임시 메모 항목 생성 (확장자 한 번만 추가)
			const tempMemoItem = {
				type: 'file',
				file: '',
				id: tempItemId,
				url: '',
				meta: { name: `${cleanedName}.txt` },
				size: file.size,
				status: 'uploading',
				error: '',
				itemId: tempItemId,
				isCreating: true // 메모 생성 중임을 나타내는 플래그 추가
			};

			// 임시 항목을 메모 리스트에 추가
			memoItems = [...memoItems, tempMemoItem];

			// 파일 업로드 시도
			const uploadedFile = await uploadFile(localStorage.token, file);

			if (!uploadedFile || uploadedFile.error) {
				throw new Error('파일 업로드에 실패했습니다.');
			}

			uploadedFileId = uploadedFile.id;

			// 북마크에 파일 추가
			await addFileHandler(uploadedFileId);

			// 파일 데이터 가져오기 시도
			const fileData = await getFileById(localStorage.token, uploadedFileId);

			if (!fileData) {
				throw new Error('파일 데이터를 가져오는데 실패했습니다.');
			}

			// 북마크 파일 목록 업데이트 (데이터가 정상적으로 로드된 경우에만)
			if (bookmark && bookmark.files) {
				// 임시 아이템 제거 후 실제 아이템 추가
				bookmark.files = bookmark.files.filter(f => f.itemId !== tempItemId);

				// 완성된 파일 객체를 추가
				const completeFile = {
					...fileData,
					id: uploadedFileId,
					data: fileData.data || { content: '' },
					status: 'completed',
					isCreating: false
				};

				bookmark.files.push(completeFile);

				// 메모와 일반 파일 재분류
				memoItems = bookmark.files.filter(file =>
					file.meta && file.meta.name && file.meta.name.toLowerCase().endsWith('.txt')
				);

				filteredItems = bookmark.files.filter(file =>
					!file.meta || !file.meta.name || !file.meta.name.toLowerCase().endsWith('.txt')
				);

				// Fuse 인스턴스 업데이트
				if (filteredItems && filteredItems.length > 0) {
					fuse = new Fuse(filteredItems, {
						keys: ['meta.name', 'meta.description']
					});
				}

				if (memoItems && memoItems.length > 0) {
					memoFuse = new Fuse(memoItems, {
						keys: ['meta.name', 'meta.description']
					});
				}

				// 메모가 업로드 완료된 후 안전하게 메모를 표시
				await tick(); // DOM 업데이트 보장
				selectedFileId = uploadedFileId;
				selectedFile = completeFile; // selectedFile을 직접 설정
				contentType = 'memo';
				scrollToContent();

				console.log('메모 생성 완료:', completeFile);
			}

		} catch (error) {
			console.error('메모 생성 중 오류 발생:', error);
			toast.error('메모 생성 중 오류가 발생했습니다.');

			// 오류 발생 시 UI 정리
			if (tempItemId) {
				// 임시 항목 즉시 제거
				memoItems = memoItems.filter(item => item.itemId !== tempItemId);

				if (bookmark && bookmark.files) {
					bookmark.files = bookmark.files.filter(f => f.itemId !== tempItemId);
				}
			}
		} finally {
			// 메모 생성 플래그 초기화
			isCreatingMemo = false;

			// 최종 정리: 혹시 남아있을 수 있는 임시 항목들 제거
			if (tempItemId) {
				// 약간의 지연 후 최종 정리
				setTimeout(() => {
					memoItems = memoItems.filter(item =>
						item.itemId !== tempItemId &&
						(!item.isCreating || item.id !== tempItemId)
					);

					if (bookmark && bookmark.files) {
						bookmark.files = bookmark.files.filter(f =>
							f.itemId !== tempItemId &&
							(!f.isCreating || f.id !== tempItemId)
						);
					}
				}, 1000);
			}
		}
	};

	const uploadFileHandler = async (file) => {
		if (!file) {
			return;
		}

		if (file.name.toLowerCase().endsWith('.doc')) {
			toast.error('doc 파일은 지원하지 않습니다. docx 파일로 변환 후 업로드 해주세요.');
			return;
		}

		// 상태 추적을 위한 변수들
		let tempItemId = uuidv4();
		let uploadedFileId = null;
		let uploadedFile = null;
		let processedFile = file;
		const isTxtFile = file.name.toLowerCase().endsWith('.txt');

		try {
			// 임시 파일 항목 생성
			const fileItem = {
				type: 'file',
				file: '',
				id: null,
				url: '',
				meta: { name: file.name },
				size: file.size,
				status: 'uploading',
				error: '',
				itemId: tempItemId,
				isCreating: true // 생성 중 플래그 추가
			};

			// 즉시 UI에 파일 아이템 추가 (메모와 일반 파일 구분해서 추가)
			if (isTxtFile) {
				// 메모 목록에 추가
				memoItems = [...memoItems, fileItem];
			} else {
				// 첨부파일 목록에 추가 (즉시 보이도록)
				filteredItems = [...filteredItems, fileItem];
			}

			// Fuse 인스턴스 업데이트
			if (!isTxtFile && filteredItems.length > 0) {
				fuse = new Fuse(filteredItems, {
					keys: ['meta.name', 'meta.description']
				});
			} else if (isTxtFile && memoItems.length > 0) {
				memoFuse = new Fuse(memoItems, {
					keys: ['meta.name', 'meta.description']
				});
			}

			// 오디오 파일 처리 (필요한 경우 텍스트로 변환)
			if (['audio/mpeg', 'audio/wav', 'audio/ogg', 'audio/x-m4a'].includes(file['type'])) {
				const res = await transcribeAudio(localStorage.token, file).catch((error) => {
					console.error('음성 파일 변환 오류:', error);
					toast.error(error || '음성 파일 변환에 실패했습니다.');
					return null;
				});

				if (res) {
					const blob = new Blob([res.text], { type: 'text/plain' });
					processedFile = blobToFile(blob, `${file.name}.txt`);
				}
			}

			// 파일 업로드 시도
			uploadedFile = await uploadFile(localStorage.token, processedFile);

			if (!uploadedFile || uploadedFile.hasOwnProperty('error')) {
				throw new Error(uploadedFile?.error || '파일 업로드에 실패했습니다.');
			}

			uploadedFileId = uploadedFile.id;
			await addFileHandler(uploadedFileId);

			// 파일 데이터 가져오기 시도
			const fileData = await getFileById(localStorage.token, uploadedFileId);

			if (!fileData) {
				throw new Error('파일 데이터를 가져오는데 실패했습니다.');
			}

			// 북마크 파일 목록 업데이트 (데이터가 정상적으로 로드된 경우에만)
			if (bookmark && bookmark.files) {
				// 임시 아이템 제거 (itemId로 식별)
				bookmark.files = bookmark.files.filter(f => f.itemId !== tempItemId);

				// 완성된 파일 객체 생성
				const completeFile = {
					...fileData,
					id: uploadedFileId,
					data: fileData.data || { content: '' },
					status: 'completed',
					isCreating: false
				};

				// 파일 목록에 추가
				bookmark.files.push(completeFile);

				// 메모와 일반 파일 재분류
				memoItems = bookmark.files.filter(file =>
					file.meta && file.meta.name && file.meta.name.toLowerCase().endsWith('.txt')
				);

				filteredItems = bookmark.files.filter(file =>
					!file.meta || !file.meta.name || !file.meta.name.toLowerCase().endsWith('.txt')
				);

				// Fuse 인스턴스 업데이트
				if (filteredItems && filteredItems.length > 0) {
					fuse = new Fuse(filteredItems, {
						keys: ['meta.name', 'meta.description']
					});
				}

				if (memoItems && memoItems.length > 0) {
					memoFuse = new Fuse(memoItems, {
						keys: ['meta.name', 'meta.description']
					});
				}
			}

			return uploadedFile;
		} catch (error) {
			console.error('파일 업로드 중 오류 발생:', error);
			toast.error(error.message || '파일 업로드에 실패했습니다.');

			// 오류 발생 시 UI 정리
			if (tempItemId) {
				// 임시 항목 제거
				if (isTxtFile) {
					memoItems = memoItems.filter(item => item.itemId !== tempItemId);
				} else {
					filteredItems = filteredItems.filter(item => item.itemId !== tempItemId);
				}

				if (bookmark && bookmark.files) {
					bookmark.files = bookmark.files.filter(f => f.itemId !== tempItemId);
				}
			}

			return null;
		} finally {
			// 로딩 상태 초기화를 보장 (항상 실행)
			if (tempItemId && !uploadedFileId) {
				// 업로드에 실패했을 경우 임시 항목의 상태를 오류로 표시
				const updateItem = item => {
					if (item.itemId === tempItemId) {
						return { ...item, isCreating: false, status: 'error' };
					}
					return item;
				};

				if (isTxtFile) {
					memoItems = memoItems.map(updateItem);
				} else {
					filteredItems = filteredItems.map(updateItem);
				}

				// 약간의 지연 후 실패한 항목을 UI에서 완전히 제거
				setTimeout(() => {
					if (isTxtFile) {
						memoItems = memoItems.filter(item => item.itemId !== tempItemId);
					} else {
						filteredItems = filteredItems.filter(item => item.itemId !== tempItemId);
					}

					if (bookmark && bookmark.files) {
						bookmark.files = bookmark.files.filter(f => f.itemId !== tempItemId);
					}
				}, 2000);
			}
		}
	};

	const uploadDirectoryHandler = async () => {
		const isFileSystemAccessSupported = 'showDirectoryPicker' in window;

		try {
			if (isFileSystemAccessSupported) {
				await handleModernBrowserUpload();
			} else {
				await handleFirefoxUpload();
			}
		} catch (error) {
			handleUploadError(error);
		}
	};

	const hasHiddenFolder = (path: any) => {
		return path.split('/').some((part: any) => part.startsWith('.'));
	};

	const handleModernBrowserUpload = async () => {
		const dirHandle = await window.showDirectoryPicker();
		let totalFiles = 0;
		let uploadedFiles = 0;

		const updateProgress = () => {
			const percentage = (uploadedFiles / totalFiles) * 100;
			toast.info(`Upload Progress: ${uploadedFiles}/${totalFiles} (${percentage.toFixed(2)}%)`);
		};

		async function countFiles(dirHandle: any) {
			for await (const entry of dirHandle.values()) {
				if (entry.name.startsWith('.')) continue;

				if (entry.kind === 'file') {
					totalFiles++;
				} else if (entry.kind === 'directory') {
					if (!entry.name.startsWith('.')) {
						await countFiles(entry);
					}
				}
			}
		}

		async function processDirectory(dirHandle: any, path = '') {
			for await (const entry of dirHandle.values()) {
				if (entry.name.startsWith('.')) continue;

				const entryPath = path ? `${path}/${entry.name}` : entry.name;

				if (hasHiddenFolder(entryPath)) continue;

				if (entry.kind === 'file') {
					const file = await entry.getFile();
					const fileWithPath = new File([file], entryPath, { type: file.type });

					await uploadFileHandler(fileWithPath);
					uploadedFiles++;
					updateProgress();
				} else if (entry.kind === 'directory') {
					if (!entry.name.startsWith('.')) {
						await processDirectory(entry, entryPath);
					}
				}
			}
		}

		await countFiles(dirHandle);
		updateProgress();

		if (totalFiles > 0) {
			await processDirectory(dirHandle);
		} else {
			console.log('No files to upload.');
		}
	};

	const handleFirefoxUpload = async () => {
		return new Promise<void>((resolve, reject) => {
			const input = document.createElement('input');
			input.type = 'file';
			input.webkitdirectory = true;
			input.directory = true;
			input.multiple = true;
			input.style.display = 'none';

			document.body.appendChild(input);

			input.onchange = async () => {
				try {
					const files = Array.from(input.files).filter(
						(file) => !hasHiddenFolder(file.webkitRelativePath)
					);

					let totalFiles = files.length;
					let uploadedFiles = 0;

					const updateProgress = () => {
						const percentage = (uploadedFiles / totalFiles) * 100;
						toast.info(
							`Upload Progress: ${uploadedFiles}/${totalFiles} (${percentage.toFixed(2)}%)`
						);
					};

					updateProgress();

					for (const file of files) {
						if (!file.name.startsWith('.')) {
							const relativePath = file.webkitRelativePath || file.name;
							const fileWithPath = new File([file], relativePath, { type: file.type });

							await uploadFileHandler(fileWithPath);
							uploadedFiles++;
							updateProgress();
						}
					}

					document.body.removeChild(input);
					resolve();
				} catch (error) {
					reject(error);
				}
			};

			input.onerror = (error) => {
				document.body.removeChild(input);
				reject(error);
			};

			input.click();
		});
	};

	const handleUploadError = (error: any) => {
		if (error.name === 'AbortError') {
			toast.info('Directory selection was cancelled');
		} else {
			toast.error('Error accessing directory');
			console.error('Directory access error:', error);
		}
	};

	const syncDirectoryHandler = async () => {
		if ((bookmark?.files ?? []).length > 0) {
			const res = await fetch(`${WEBUI_API_BASE_URL}/rooibos/mycompanies/${id}/file/reset`, {
				method: 'POST',
				headers: {
					Accept: 'application/json',
					'Content-Type': 'application/json'
				}
			});

			if (res) {
				toast.success($i18n.t('Bookmark reset successfully.'));

				uploadDirectoryHandler();
			}
		} else {
			uploadDirectoryHandler();
		}
	};

	const addFileHandler = async (fileId: string) => {
		if (!bookmark || !bookmark.bookmark_id) {
			console.error('북마크 정보가 없습니다.');
			return;
		}

		const res = await fetch(`${WEBUI_API_BASE_URL}/rooibos/mycompanies/${bookmark.bookmark_id}/file/add`, {
			method: 'POST',
			headers: {
				Accept: 'application/json',
				'Content-Type': 'application/json'
			},
			body: JSON.stringify({
				file_id: fileId
			})
		});

		if (res.ok) {
			const data = await res.json();
			if (bookmark && bookmark.files) {
				bookmark.files = bookmark.files.map(file => {
					if (file.id === fileId || file.status === 'uploading') {
						return { ...file, status: 'completed' };
					}
					return file;
				});
			}
		} else {
			toast.error($i18n.t('Failed to add file.'));
		}
	};

	const deleteFileHandler = async (fileId: string) => {
		filteredItems = filteredItems.filter((item) => item.id !== fileId);
		memoItems = memoItems.filter((item) => item.id !== fileId);

		if (bookmark && bookmark.files) {
			bookmark.files = bookmark.files.filter(file => file.id !== fileId);
		}

		if (filteredItems.length > 0) {
			fuse = new Fuse(filteredItems, {
				keys: ['meta.name', 'meta.description']
			});
		}

		if (memoItems.length > 0) {
			memoFuse = new Fuse(memoItems, {
				keys: ['meta.name', 'meta.description']
			});
		}

		const res = await fetch(`${WEBUI_API_BASE_URL}/rooibos/mycompanies/${id}/file/remove`, {
			method: 'POST',
			headers: {
				Accept: 'application/json',
				'Content-Type': 'application/json'
			},
			body: JSON.stringify({
				file_id: fileId
			})
		});

		if (!res.ok) {
			// 실패 시 UI 복원 (롤백)
			await fetchAndUpdateFiles();
			toast.error($i18n.t('Failed to remove file.'));
		}
	};

	// 파일 목록 새로고침 함수
	const fetchAndUpdateFiles = async () => {
		if (!bookmark || !bookmark.bookmark_id) return;

		try {
			const queryParams = new URLSearchParams({
				business_registration_number:
					bookmark?.business_registration_number !== undefined
						? bookmark?.business_registration_number.toString()
						: '',
				user_id: currentUser?.id ?? '',
				is_shared: isShared.toString()
			});

			const response = await fetch(
				`${WEBUI_API_BASE_URL}/rooibos/mycompanies/${id}?${queryParams.toString()}`,
				{
					method: 'GET',
					headers: {
						Accept: 'application/json',
						'Content-Type': 'application/json',
						authorization: `Bearer ${localStorage.token}`
					}
				}
			);

			const data = await response.json();

			if (data.success !== false) {
				bookmark.files = data.bookmark[0].files || [];

				// txt 파일과 기타 파일을 분리
				memoItems = bookmark.files.filter(file =>
					file.meta && file.meta.name && file.meta.name.toLowerCase().endsWith('.txt')
				);
				filteredItems = bookmark.files.filter(file =>
					!file.meta || !file.meta.name || !file.meta.name.toLowerCase().endsWith('.txt')
				);

				// Fuse 인스턴스 업데이트
				fuse = new Fuse(filteredItems, {
					keys: ['meta.name', 'meta.description']
				});

				memoFuse = new Fuse(memoItems, {
					keys: ['meta.name', 'meta.description']
				});
			}
		} catch (error) {
			console.error('파일 목록 새로고침 중 오류:', error);
		}
	};

	// 콘텐츠 업데이트를 위한 디바운스 함수
	const debouncedUpdateFileContent = debounce(async (file, newContent) => {
		if (!file || !file.id) return;

		try {
			let retryCount = 0;
			const MAX_RETRIES = 2;
			let success = false;
			let error = null;

			// 저장 시도 함수 (실패 시 재시도 로직 포함)
			async function attemptSave() {
				try {
					const response = await rooibosUpdateFileDataContentById(localStorage.token, file.id, newContent);

					if (response) {
						success = true;

						// 파일 시스템에 저장 여부 확인
						if (response.fileSystemSaved === false) {
							console.warn('콘텐츠가 데이터베이스에만 저장되고 파일 시스템에는 저장되지 않았습니다. 재시도 중...');

							// 파일 시스템 저장에 실패했지만 DB 저장은 성공한 경우 재시도
							if (retryCount < MAX_RETRIES) {
								retryCount++;
								return await attemptSave();
							} else {
								console.error('파일 시스템 저장 최대 재시도 횟수 초과');
								return response;
							}
						}

						return response;
					} else {
						throw new Error('서버 응답이 없습니다');
					}
				} catch (err) {
					error = err;
					console.error('콘텐츠 업데이트 오류:', err);

					// 오류 발생 시 재시도
					if (retryCount < MAX_RETRIES) {
						retryCount++;
						console.log(`저장 재시도 (${retryCount}/${MAX_RETRIES})...`);
						return await attemptSave();
					} else {
						throw err;
					}
				}
			}

			// 첫 번째 저장 시도
			const result = await attemptSave();

			if (!success) {
				console.error('모든 재시도 후에도 저장 실패');
				toast.error($i18n.t('Failed to update content.'));
			} else if (!result.fileSystemSaved) {
				// 데이터베이스에만 저장되고 파일 시스템에는 저장 실패한 경우
				console.warn('콘텐츠가 데이터베이스에만 저장되었습니다. 파일을 열 때 불일치가 발생할 수 있습니다.');
				toast.warning($i18n.t('Content saved to database only. Inconsistency might occur.'));
			}

			return result;
		} catch (error) {
			console.error('콘텐츠 업데이트 오류:', error);
			toast.error($i18n.t('Failed to update content.'));
		}
	}, 1000); // 1초 디바운스

	// 콘텐츠 업데이트 처리 함수 - 로컬 변경은 즉시 반영, 서버 저장은 디바운스
	const updateFileContent = async (file, newContent) => {
		if (!file || !file.id) return;

		// 로컬 UI 상태 즉시 업데이트
		if (selectedFile && selectedFile.id === file.id) {
			selectedFile.data.content = newContent;
		}

		// 디바운스된 서버 저장 호출
		debouncedUpdateFileContent(file, newContent);

		if (file.meta?.name?.toLowerCase().endsWith('.txt')) {
			contentType = 'memo';
		}
	};

	// 파일 내용과 이름을 함께 업데이트하는 함수 (이름 변경 전용)
	const updateFileContentHandler = async () => {
		if (!selectedFile || !selectedFile.id) return;

		const fileId = selectedFile.id;
		const content = selectedFile.data.content;
		const filename = selectedFile.meta?.name;

		try {
			if (filename) {
				const filenameRes = await updateFileFilenameById(localStorage.token, fileId, filename);

				if (filenameRes && filenameRes.status === 200) {
					memoItems = memoItems.map(memo => {
						if (memo.id === fileId) {
							return { ...memo, meta: { ...memo.meta, name: filename } };
						}
						return memo;
					});

					if (bookmark && bookmark.files) {
						bookmark.files = bookmark.files.map(file => {
							if (file.id === fileId) {
								return { ...file, meta: { ...file.meta, name: filename } };
							}
							return file;
						});
					}

					// Fuse 인스턴스 업데이트
					memoFuse = new Fuse(memoItems, {
						keys: ['meta.name', 'meta.description']
					});
				}
			}

			// 메모 파일인 경우 콘텐츠 영역에 표시
			if (filename && filename.toLowerCase().endsWith('.txt')) {
				contentType = 'memo';
			}
		} catch (e) {
			toast.error($i18n.t('Failed to update filename.'));
		}
	};

	// 컴포넌트 언마운트 시 디바운스 함수 취소
	onDestroy(() => {
		debouncedUpdateFileContent.cancel();
	});

	const changeDebounceHandler = () => {
		if (debounceTimeout) {
			clearTimeout(debounceTimeout);
		}

		debounceTimeout = setTimeout(async () => {
			if (bookmark?.company_name.trim() === '' || bookmark.description.trim() === '') {
				toast.error($i18n.t('Please fill in all fields.'));
				return;
			}
		}, 1000);
	};

	// iOS 기기 감지 함수
	function detectIOSDevice() {
		if (typeof navigator === 'undefined') return false;

		const userAgent = navigator.userAgent.toLowerCase();
		// iOS 기기 감지 (iPhone, iPad, iPod)
		return /iphone|ipad|ipod/.test(userAgent);
	}

	function handleMediaQuery(e: MediaQueryListEvent | MediaQueryList) {
		largeScreen = e.matches;
		isMobileOrTablet = !e.matches;
		isIOSDevice = detectIOSDevice(); // iOS 기기 감지 업데이트
	}

	// 고객 삭제 이벤트 리스너
	let companyDeletedListener: any;

	onMount(async () => {
		const urlParams = new URLSearchParams(window.location.search);
		isShared = urlParams.get('shared') === 'true';

		// iOS 기기 감지
		isIOSDevice = detectIOSDevice();

		mediaQuery = window.matchMedia('(min-width: 1280px)');
		mediaQuery.addEventListener('change', handleMediaQuery);
		handleMediaQuery(mediaQuery);

		const container = document.getElementById('collection-container');

		minSize = !largeScreen ? 100 : Math.floor((300 / container.clientWidth) * 100);

		const resizeObserver = new ResizeObserver((entries) => {
			for (let entry of entries) {
				const width = entry.contentRect.width;
				const percentage = (300 / width) * 100;

				minSize = !largeScreen ? 100 : Math.floor(percentage);

				if (showSidepanel) {
					if (pane && pane.isExpanded() && pane.getSize() < minSize) {
						pane.resize(minSize);
					}
				}
			}
		});

		resizeObserver.observe(container);

		if (pane) {
			pane.expand();
		}

		await loadCompanyData();

		// 북마크 데이터가 로드된 후 편집 가능한 데이터 설정
		if (bookmark) {
			// 안전하게 타입 변환하여 할당
			editableData = {
				representative: bookmark.representative,
				address: bookmark.address,
				cri_company_size: bookmark.cri_company_size,
				phone_number: bookmark.phone_number,
				establishment_date: bookmark.establishment_date,
				employee_count: bookmark.employee_count,
				fiscal_month: bookmark.fiscal_month,
				main_bank: bookmark.main_bank,
				website: bookmark.website,
				email: bookmark.email
			};
		}

		// 고객 삭제 이벤트 리스너 등록
		companyDeletedListener = (event: any) => {
			const { companyId: deletedCompanyId } = event.detail;

			// 현재 보고 있는 고객이 삭제된 경우 목록 페이지로 이동
			if (deletedCompanyId === id) {
				// 폴더 ID 가져오기
				const folderId = bookmark?.folder_id;

				// 폴더 ID가 있으면 해당 폴더 페이지로, 없으면 기본 목록 페이지로 이동
				if (folderId) {
					goto(`/rooibos/folder/${folderId}/companies`);
				} else {
					goto('/rooibos/mycompanies');
				}
			}
		};

		document.addEventListener('company-deleted', companyDeletedListener);
	});

	// 재무 데이터 로드 중인지 확인하기 위한 플래그
	let isLoadingFinancialData = false;

	// 재무 데이터 가져오기 함수
	async function fetchFinancialData(master_id: string) {
		// 이미 로드 중이면 중복 호출 방지
		if (isLoadingFinancialData) return;

		isLoadingFinancialData = true;

		try {
			// PRIVATE- 또는 SMTP- 접두사 제거
			let cleanMasterId = master_id;
			if (typeof master_id === 'string') {
				// PRIVATE- 접두사 처리
				if (master_id.includes('PRIVATE-')) {
					// PRIVATE- 접두사와 그 뒤에 있을 수 있는 타임스탬프 제거
					const parts = master_id.split('_');
					if (parts.length > 1) {
						cleanMasterId = parts[parts.length - 1]; // 마지막 부분(실제 사업자번호)만 사용
					} else {
						// PRIVATE- 접두사만 제거
						cleanMasterId = master_id.replace('PRIVATE-', '');
					}
				}
				// SMTP- 접두사 처리
				else if (master_id.includes('SMTP-')) {
					cleanMasterId = master_id.replace('SMTP-', '');
				}
			}

			const financialResponse = await fetch(
				`${WEBUI_API_BASE_URL}/rooibos/corpsearch/${cleanMasterId}/financialData`,
				{
					method: 'GET',
					headers: {
						Accept: 'application/json',
						'Content-Type': 'application/json',
						authorization: `Bearer ${localStorage.token}`
					}
				}
			);

			if (!financialResponse.ok) {
				throw new Error(`API 응답 오류: ${financialResponse.status}`);
			}

			const data = await financialResponse.json();

			if (data && data.financial_data) {
				financialData = data.financial_data;
			} else {
				financialData = null;
			}
		} catch (error) {
			console.error('재무 데이터 로딩 실패:', error);
			financialData = null;
		} finally {
			// finally 블록에서 항상 로딩 상태 해제
			isLoadingFinancialData = false;
		}
	}

	async function loadCompanyData() {
		if (!id) {
			id = $page.params.id;
		}
		if (!id) return;

		try {
			const currentUser = get(user);
			const queryParams = new URLSearchParams({
				user_id: currentUser?.id ?? '',
				is_shared: isShared.toString()
			});

			const url = `${WEBUI_API_BASE_URL}/rooibos/mycompanies/${id}?${queryParams.toString()}`;

			const response = await fetch(url, {
				method: 'GET',
				headers: {
					Accept: 'application/json',
					'Content-Type': 'application/json',
					authorization: `Bearer ${localStorage.token}`
				}
			});

			const data = await response.json();

			if (data.success === false) {
				await goto('/');
				return;
			}

			bookmark = data.bookmark[0];
			chatList = data.chatList;

			if (bookmark && currentUser) {
				isShared = isShared || (bookmark.bookmark_user_id !== currentUser.id);
			}

			// 재무 데이터 가져오기
			if (bookmark) {
				// isPrivate 여부에 따라 smtp_id 또는 master_id 사용
				const isPrivate = bookmark.business_registration_number &&
					bookmark.business_registration_number.includes('PRIVATE-');

				const idToUse = isPrivate
					? (bookmark.smtp_id || bookmark.master_id || bookmark.business_registration_number)
					: (bookmark.master_id || bookmark.business_registration_number);

				if (idToUse) {
					fetchFinancialData(idToUse);
				} else {
					console.warn('재무 데이터를 가져올 ID가 없습니다.');
				}
			}

			if (bookmark && bookmark.files) {
				memoItems = bookmark.files.filter((file) =>
					file.meta && file.meta.name && file.meta.name.toLowerCase().endsWith('.txt')
				);
				filteredItems = bookmark.files.filter((file) =>
					!file.meta || !file.meta.name || !file.meta.name.toLowerCase().endsWith('.txt')
				);

				fuse = new Fuse(filteredItems, {
					keys: ['meta.name', 'meta.description']
				});

				memoFuse = new Fuse(memoItems, {
					keys: ['meta.name', 'meta.description']
				});
			}

			if (!bookmark) {
				await goto('/');
				return;
			}

			// 모바일/패드에서는 기본적으로 모든 섹션 접기
			if (isMobileOrTablet) {
				showMemosSection = false;
				showFilesSection = false;
				showChatsSection = false;
			}
			// 메모 아이템이 없으면 메모 섹션 숨기기
			if (memoItems.length === 0) {
				showMemosSection = false;
			}
			// 파일 아이템이 없으면 파일 섹션 숨기기
			if (filteredItems.length === 0) {
				showFilesSection = false;
			}
			// 채팅 목록이 없으면 채팅 섹션 숨기기
			if (!chatList || chatList.length === 0) {
				showChatsSection = false;
			}
		} catch (error) {
			console.error('회사 정보 로드 중 오류:', error);
			toast.error('데이터를 가져오는 중 오류가 발생했습니다.');
			await goto('/');
		}
	}

	onDestroy(() => {
		mediaQuery?.removeEventListener('change', handleMediaQuery);

		// 고객 삭제 이벤트 리스너 제거
		if (companyDeletedListener) {
			document.removeEventListener('company-deleted', companyDeletedListener);
		}
	});

	export let isFullscreen = false;

	function closeCompanyInfo() {
		isFullscreen = false;
	}

	async function createShareId(chatId: string) {
		try {
			const response = await fetch(`${WEBUI_API_BASE_URL}/rooibos/mycompanies/${chatId}/share`, {
				method: 'POST',
				headers: {
					'Content-Type': 'application/json',
					authorization: `Bearer ${localStorage.token}`
				}
			});

			if (!response.ok) {
				throw new Error('Failed to create share ID');
			}

			const data = await response.json();
			return data.share_id;
		} catch (error) {
			console.error('Error creating share ID:', error);
			toast.error('채팅 공유 ID 생성에 실패했습니다.');
			return null;
		}
	}

	async function moveToExistingChat(chat: any) {
		try {
			if (!chat || !chat.id) {
				console.error('Invalid chat data');
				return;
			}

			const isOwner = currentUser && bookmark && currentUser.id === bookmark.bookmark_user_id;

			// 소유자인 경우 원래대로 페이지 이동
			if (isOwner) {
				goto(`/c/${chat.id}`);
				return;
			}

			// 소유자가 아닌 경우만 우측에 표시
			let shareId = chat.share_id;

			if (!shareId) {
				shareId = await createShareId(chat.id);
				if (!shareId) {
					return;
				}
			}

			// 공유된 채팅 데이터 가져오기
			const response = await fetch(
				`${WEBUI_API_BASE_URL}/rooibos/mycompanies/s/${shareId}`,
				{
					method: 'GET',
					headers: {
						'Content-Type': 'application/json',
						authorization: `Bearer ${localStorage.token}`
					}
				}
			);

			const data = await response.json();

			if (data.success) {
				sharedChat = data.data;

				sharedChatUser = await getUserById(localStorage.token, sharedChat.user_id).catch((error) => {
					console.error(error);
					return null;
				});

				const chatContent = sharedChat.chat;

				if (chatContent) {
					sharedChatSelectedModels =
						(chatContent?.models ?? undefined) !== undefined
							? chatContent.models
							: [chatContent.models ?? ''];

					sharedChatHistory =
						(chatContent?.history ?? undefined) !== undefined
							? chatContent.history
							: convertMessagesToHistory(chatContent.messages);

					sharedChatTitle = chatContent.title;
					sharedChatAutoScroll = true;

					await tick();

					if (sharedChatMessages.length > 0) {
						sharedChatHistory.messages[sharedChatMessages.at(-1).id].done = true;
					}

					await tick();

					// 콘텐츠 타입을 채팅으로 설정
					contentType = 'chat';
					scrollToContent();
				}
			} else {
				console.error("채팅을 로드하는 데 실패했습니다:", data.message);
				toast.error("채팅을 로드하는 데 실패했습니다");
			}
		} catch (error) {
			console.error('Error in moveToExistingChat:', error);
			toast.error("채팅을 로드하는 데 실패했습니다");
		}
	}

	$: sharedChatMessages = sharedChatHistory && sharedChatHistory.currentId
			? createMessagesList(sharedChatHistory, sharedChatHistory.currentId)
			: [];

	async function handleAccessControlChange(newAccessControl) {
		if (!bookmark || !bookmark.bookmark_id) return;

		try {
			const response = await fetch(
				`${WEBUI_API_BASE_URL}/rooibos/mycompanies/${bookmark.bookmark_id}/accessControl`,
				{
					method: 'POST',
					headers: {
						'Content-Type': 'application/json',
						authorization: `Bearer ${localStorage.token}`
					},
					body: JSON.stringify({ access_control: newAccessControl })
				}
			);

			const result = await response.json();

			if (response.ok) {
				const updatedAccessControl = result.data.access_control;

				const updatedBookmark = { ...bookmark };

				if (newAccessControl === null) {
					updatedBookmark.access_control = null;
				} else {
					// Keep the user_ids that were set in the UI
					updatedBookmark.access_control = updatedAccessControl;

					// If for some reason the server response doesn't include the user_ids,
					// use the ones from the UI input
					if (updatedBookmark.access_control &&
						newAccessControl &&
						newAccessControl.read &&
						newAccessControl.read.user_ids) {

						if (!updatedBookmark.access_control.read) {
							updatedBookmark.access_control.read = {
								group_ids: [],
								user_ids: []
							};
						}

						updatedBookmark.access_control.read.user_ids = newAccessControl.read.user_ids;
					}

					if (updatedBookmark.access_control &&
						newAccessControl &&
						newAccessControl.write &&
						newAccessControl.write.user_ids) {

						if (!updatedBookmark.access_control.write) {
							updatedBookmark.access_control.write = {
								group_ids: [],
								user_ids: []
							};
						}

						updatedBookmark.access_control.write.user_ids = newAccessControl.write.user_ids;
					}
				}

				bookmark = updatedBookmark;

			} else {
				console.error(result.message);
			}
		} catch (error) {
			toast.error($i18n.t('Failed to update access control'));
			console.error(error);
		}
	}

	const closeContent = () => {
		selectedFileId = null;
		selectedFile = null;
		contentType = 'company';
	};

	const renameFileHandler = async (fileId, newName) => {
		if (!fileId) return;

		try {
			const response = await updateFileFilenameById(localStorage.token, fileId, newName);

			if (response && response.status === 200) {
				await fetchAndUpdateFiles();
			} else {
				toast.error($i18n.t('Failed to rename file.'));
			}
		} catch (error) {
			toast.error($i18n.t('Failed to rename file.'));
		}
	};

	let contentRef: HTMLElement;
	let noteEditor: any; // NoteEditor 컴포넌트 인스턴스 참조 변수 추가

	const scrollToContent = () => {
		if (isMobileOrTablet && contentRef) {
			setTimeout(() => {
				contentRef.scrollIntoView({ behavior: 'smooth', block: 'start' });
			}, 100);
		}
	};

	$: {
		if (filteredItems && filteredItems.length > 0) {
			fuse = new Fuse(filteredItems, {
				keys: ['meta.name', 'meta.description']
			});
		}

		if (memoItems && memoItems.length > 0) {
			memoFuse = new Fuse(memoItems, {
				keys: ['meta.name', 'meta.description']
			});
		}

		if (chatList && chatList.length > 0) {
			chatFuse = new Fuse(chatList, {
				keys: ['title']
			});
		}
	}

	// 검색 쿼리에 따라 필터링된 목록 생성
	$: {
		if (memoItems && memoItems.length > 0) {
			if (memoQuery) {
				if (!memoFuse) {
					memoFuse = new Fuse(memoItems, {
						keys: ['meta.name', 'meta.description']
					});
				}
				filteredMemoItems = memoFuse.search(memoQuery).map((result: any) => result.item);
			} else {
				filteredMemoItems = memoItems;
			}
		} else {
			filteredMemoItems = [];
		}
	}

	$: {
		if (filteredItems && filteredItems.length > 0) {
			if (fileQuery) {
				if (!fuse) {
					fuse = new Fuse(filteredItems, {
						keys: ['meta.name', 'meta.description']
					});
				}
				filteredFileItems = fuse.search(fileQuery).map((result: any) => result.item);
			} else {
				filteredFileItems = filteredItems;
			}
		} else {
			filteredFileItems = [];
		}
	}

	$: {
		if (chatList && chatList.length > 0) {
			if (chatQuery) {
				filteredChatItems = chatList && chatQuery
					? (new Fuse(chatList, { keys: ['title'] }))
							.search(chatQuery)
							.map(result => result.item)
					: chatList || [];
			} else {
				filteredChatItems = chatList;
			}
		} else {
			filteredChatItems = [];
		}
	}

	entityTypeValue = bookmark?.entity_type?.toLowerCase() || entityType || 'company';

	const archiveChatHandler = async (chatId: string) => {

		try {
			const response = await archiveChatById(localStorage.token, chatId);

			if (response.archived) {
				if (chatList) {
					chatList = chatList.filter((chat: any) => chat.id !== chatId);
				}

				filteredChatItems = filteredChatItems.filter((chat: any) => chat.id !== chatId);

				chats.update(current => current ? current.filter(c => c.id !== chatId) : []);

				if (chatQuery) {
					filteredChatItems = chatFuse ?
						chatFuse.search(chatQuery).map((result: any) => result.item) :
						chatList?.filter((chat: any) =>
							chat.title?.toLowerCase().includes(chatQuery.toLowerCase())
						) || [];
				} else {
					filteredChatItems = chatList || [];
				}

				// Fuse 인스턴스 갱신
				if (chatList && chatList.length > 0) {
					chatFuse = new Fuse(chatList, {
						keys: ['title']
					});
				}

			} else {
				toast.error($i18n.t('Failed to archive chat.'));
			}
		} catch (error) {
			console.error('채팅 아카이브 오류:', error);
			toast.error($i18n.t('Failed to archive chat.'));
		}
	};

	// Google Drive 파일 업로드 핸들러
	const uploadGoogleDriveHandler = async () => {
		if ($config?.features?.enable_google_drive_integration) {
			try {
				// 개발 환경에서 테스트 목적으로 임시 메시지 표시
				if (window.location.hostname === 'localhost') {
					toast.info($i18n.t('개발 환경에서는 Google Drive 연동이 제한됩니다. 실제 서버에서 사용해주세요.'));
					return;
				}

				// createPicker 함수가 존재하는지 확인
				if (typeof createPicker !== 'function') {
					toast.error($i18n.t('Google Drive 연동 모듈을 불러올 수 없습니다.'));
					return;
				}

				const picker = await createPicker();

				if (picker) {
					// picker는 파일 정보를 포함하는 객체입니다
					try {
						// 선택된 파일 정보를 서버에 전송
						const response = await fetch(
							`${WEBUI_API_BASE_URL}/chat/files/google-drive`,
							{
								method: 'POST',
								headers: {
									authorization: `Bearer ${localStorage.token}`,
									'Content-Type': 'application/json'
								},
								body: JSON.stringify({
									id: picker.id,
									name: picker.name,
									blob: picker.blob
								})
							}
						);

						if (response.ok) {
							const fileData = await response.json();
							const uploadedFile = {
								id: fileData.id,
								name: picker.name,
								meta: {
									name: picker.name,
									type: picker.blob.type,
									size: picker.blob.size
								},
								size: picker.blob.size,
								created_at: new Date().toISOString(),
								status: 'completed'
							};

							// 북마크에 파일 추가 및 UI 업데이트
							await addFileHandler(fileData.id);
						}
					} catch (error) {
						console.error('Google Drive 파일 업로드 오류:', error);
					}
				}
			} catch (error) {
				console.error('Google Drive 피커 오류:', error);
			}
		}
	};

	// OneDrive 파일 업로드 핸들러
	const uploadOneDriveHandler = async () => {
		if ($config?.features?.enable_onedrive_integration) {
			try {
				const fileData = await pickAndDownloadFile();
				if (fileData) {
					const file = new File([fileData.blob], fileData.name, {
						type: fileData.blob.type || 'application/octet-stream'
					});
					await uploadFileHandler(file);
				}
			} catch (error) {
				console.error('OneDrive Error:', error);
			}
		}
	};

	// 파일이 변경되면 NoteEditor 컴포넌트 내용 업데이트
	// 기존 로직을 제거하고 새로운 함수로 대체
	async function updateNoteEditorContent() {
		// selectedFileId, contentType, selectedFile, noteEditor가 모두 설정되었는지 확인
		if (!selectedFileId || contentType !== 'memo' || !selectedFile || !noteEditor) {
			return;
		}

		// 메모가 아닌 경우나 noteEditor가 준비되지 않은 경우 무시
		if (!selectedFile?.meta?.name?.toLowerCase().endsWith('.txt') ||
			!noteEditor.setContent || !noteEditor.setTitle) {
			return;
		}

		// DOM 업데이트를 위해 tick 사용
		await tick();

		// 제목과 내용 설정
		const title = selectedFile.meta.name.replace('.txt', '');
		const content = selectedFile.data?.content || '<p></p>';

		// noteEditor 메서드 호출 전 다시 한번 인스턴스 확인
		if (noteEditor && noteEditor.setTitle && noteEditor.setContent) {
			noteEditor.setTitle(title);
			await noteEditor.setContent(content);
		}
	}

	// selectedFile이나 contentType이 변경될 때마다 NoteEditor 업데이트 시도
	$: {
		if (selectedFile || contentType) {
			updateNoteEditorContent().catch(err => {
				console.error('NoteEditor 업데이트 중 오류:', err);
			});
		}
	}

	// 파일 자동 다운로드 액션
	const autoDownload = (node) => {
		setTimeout(() => {
			// 클릭 이벤트 발생
			if (node && node.href) {
				// window.open 대신 다운로드 링크를 생성하고 클릭하여 다운로드 확인 메시지 없애기
				const a = document.createElement('a');
				a.href = node.href;
				// PDF 파일인 경우 다운로드 속성 추가
				if (selectedFile?.meta?.name?.toLowerCase().endsWith('.pdf')) {
					a.download = selectedFile?.meta?.name || 'document.pdf';
				}
				a.style.display = 'none';
				document.body.appendChild(a);
				a.click();
				setTimeout(() => {
					document.body.removeChild(a);
				}, 100);
			}
		}, 100);
	};

	// 파일 다운로드 함수 수정 - 깜빡임 방지 (iframe 사용)
	const downloadFile = (fileId, fileName) => {
		// iframe 방식으로 백그라운드에서 다운로드
		const iframeId = 'hidden-downloader';
		let iframe = document.getElementById(iframeId);

		// iframe이 없으면 생성
		if (!iframe) {
			iframe = document.createElement('iframe');
			iframe.id = iframeId;
			iframe.style.display = 'none';
			document.body.appendChild(iframe);
		}

		// iframe의 src 설정하여 다운로드 시작
		const fileUrl = `${WEBUI_API_BASE_URL}/rooibos/mycompanies/files/${fileId}/content`;
		iframe.src = fileUrl;
	};

	// PDF 자동 다운로드 액션
	const autoPDFDownload = (node) => {
		// 컴포넌트가 마운트되면 자동으로 PDF 다운로드 실행
		if (!selectedFile || !selectedFile.id) return {
			destroy() {} // 선택된 파일이 없는 경우 빈 destroy 함수 반환
		};

		const a = document.createElement('a');
		a.href = `${WEBUI_API_BASE_URL}/rooibos/mycompanies/files/${selectedFile.id}/content`;
		a.download = selectedFile?.meta?.name || 'document.pdf';
		a.style.display = 'none';
		document.body.appendChild(a);

		// 짧은 지연 후 클릭 이벤트 발생
		setTimeout(() => {
			a.click();
			setTimeout(() => {
				document.body.removeChild(a);
			}, 100);
		}, 300);

		return {
			destroy() {
				// 컴포넌트가 제거될 때 정리 작업
				if (document.body.contains(a)) {
					document.body.removeChild(a);
				}
			}
		};
	};

	// 파일 선택 함수 추가
	function selectFile(fileId: string | null, type: string | null = null) {
		if (!fileId) {
			selectedFile = null;
			selectedFileId = null;
			return;
		}

		selectedFileId = fileId;

		// contentType은 선택적으로 설정 (명시적으로 지정된 경우만)
		if (type) {
			contentType = type;
		}
	}

	// 기존 deleteFileHandler(fileId) 호출 대신 아래 함수 사용
	function confirmDeleteMemo(id: string) {
		pendingDeleteMemoId = id;
		showDeleteMemoConfirm = true;
	}
	function confirmDeleteFile(id: string) {
		pendingDeleteFileId = id;
		showDeleteFileConfirm = true;
	}
	function confirmDeleteChat(id: string) {
		pendingDeleteChatId = id;
		showDeleteChatConfirm = true;
	}

	// 모달에서 실제 삭제
	function onDeleteMemoConfirmed() {
		if (pendingDeleteMemoId) {
		if (selectedFileId === pendingDeleteMemoId) closeContent();
			deleteFileHandler(pendingDeleteMemoId);
		}
		pendingDeleteMemoId = null;
	}
	function onDeleteFileConfirmed() {
		if (pendingDeleteFileId) {
		if (selectedFileId === pendingDeleteFileId) closeContent();
			deleteFileHandler(pendingDeleteFileId);
		}
		pendingDeleteFileId = null;
	}
	function onDeleteChatConfirmed() {
		if (pendingDeleteChatId) {
			archiveChatHandler(pendingDeleteChatId);
		}
		pendingDeleteChatId = null;
	}

</script>


<SyncConfirmDialog
  bind:show={showDeleteMemoConfirm}
  message={$i18n.t('이 메모를 정말 삭제하시겠습니까?')}
  on:confirm={() => {
    onDeleteMemoConfirmed();
    showDeleteMemoConfirm = false;
  }}
/>

<SyncConfirmDialog
  bind:show={showDeleteFileConfirm}
  message={$i18n.t('이 파일을 정말 삭제하시겠습니까?')}
  on:confirm={() => {
    onDeleteFileConfirmed();
    showDeleteFileConfirm = false;
  }}
/>

<SyncConfirmDialog
  bind:show={showDeleteChatConfirm}
  message={$i18n.t('이 채팅을 정말 삭제하시겠습니까?')}
  on:confirm={() => {
    onDeleteChatConfirmed();
    showDeleteChatConfirm = false;
  }}
/>

<input
	id="files-input"
	bind:files={inputFiles}
	type="file"
	multiple
	hidden
	on:change={async () => {
		if (inputFiles && inputFiles.length > 0) {
			for (const file of inputFiles) {
				await uploadFileHandler(file);
			}

			inputFiles = null;
			const fileInputElement = document.getElementById('files-input');

			if (fileInputElement) {
				fileInputElement.value = '';
			}
		} else {
			toast.error($i18n.t(`File not found.`));
		}
	}}
/>
{#if bookmark}
	<div
		class="sticky border-b border-gray-200 top-0 z-10 shrink-0 px-4 pt-2 pb-1 bg-white dark:bg-gray-900"
	>
		<div class="flex items-center justify-between w-full mb-1">
			<div class="flex items-center min-w-0 max-w-[60%]">
				{#if !$showSidebar}
					<button
						id="sidebar-toggle-button"
						class="cursor-pointer p-1.5 mr-2 flex rounded-xl hover:bg-gray-100 dark:hover:bg-gray-850 transition flex-shrink-0"
						on:click={() => {
							showSidebar.set(!$showSidebar);
						}}
						aria-label="Toggle Sidebar"
					>
						<div class="m-auto self-center">
							<MenuLines />
						</div>
					</button>
				{/if}
				<div class="flex {isMobileOrTablet ? 'flex-col' : 'flex-row items-center'} min-w-0">
					<h1 class="flex-grow text-xl font-bold truncate">
						{bookmark.company_name || '기업 정보'}
						{#if isShared && bookmark.bookmark_user_id && bookmark.bookmark_user_id !== currentUser?.id && !isMobileOrTablet}
							{#await getUserInfo(bookmark.bookmark_user_id) then userInfo}
								<span class="ml-2 text-xs text-gray-500 bg-gray-50 dark:bg-gray-700 px-2 py-0.5 rounded-full whitespace-nowrap">
									공유자: {userInfo.name}
								</span>
							{/await}
						{/if}
					</h1>
					{#if isShared && bookmark.bookmark_user_id && bookmark.bookmark_user_id !== currentUser?.id && isMobileOrTablet}
						{#await getUserInfo(bookmark.bookmark_user_id) then userInfo}
							<div class="mt-2 mb-1 text-xs text-gray-500 bg-gray-50 dark:bg-gray-700 px-2 py-0.5 rounded-full whitespace-nowrap inline-block">
								공유자: {userInfo.name}
							</div>
						{/await}
					{/if}
				</div>
			</div>

			<div class="flex items-center space-x-1 overflow-x-auto flex-shrink-0">
				{#if currentUser.id == bookmark.bookmark_user_id && bookmark}
					<div class="self-center flex-shrink-0">
						<button
							class="flex flex-col items-center hover:bg-gray-100 dark:hover:bg-gray-300 rounded-lg"
							type="button"
							on:click={() => {
								showAccessControlModal = true;
							}}
						>
							<svg xmlns="http://www.w3.org/2000/svg" class="h-5 w-5 text-gray-500" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
								<path stroke-linecap="round" stroke-linejoin="round" d="M8.684 13.342C8.886 12.938 9 12.482 9 12c0-.482-.114-.938-.316-1.342m0 2.684a3 3 0 110-2.684m0 2.684l6.632 3.316m-6.632-6l6.632-3.316m0 0a3 3 0 105.367-2.684 3 3 0 00-5.367 2.684zm0 9.316a3 3 0 105.368 2.684 3 3 0 00-5.368-2.684z" />
							</svg>
							<span class="text-xs text-gray-500 mt-1 whitespace-nowrap">
								{$i18n.t('공유')}
							</span>
						</button>
					</div>
				{/if}
				{#if isPrivateCompany}
					<div class="self-center flex-shrink-0 ml-1">
						<button
							class="flex flex-col items-center hover:bg-gray-100 dark:hover:bg-gray-300 rounded-lg"
							on:click={() => {
								if (companyDetailRef && companyDetailRef.saveData) {
									isSaving = true;
									companyDetailRef.saveData()
										.catch((error) => {
											toast.error('저장 중 오류가 발생했습니다: ' + (error.message || '알 수 없는 오류'));
											console.error('저장 오류:', error);
										})
										.finally(() => {
											isSaving = false;
										});
								} else {
									toast.error('저장 기능을 사용할 수 없습니다. 페이지를 새로고침 후 다시 시도해주세요.');
								}
							}}
							disabled={isSaving}
						>
							<svg xmlns="http://www.w3.org/2000/svg" class="h-5 w-5 text-gray-500" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
								<path
									stroke-linecap="round"
									stroke-linejoin="round"
									d="M11 16h2m6.707-9.293-2.414-2.414A1 1 0 0 0 16.586 4H5a1 1 0 0 0-1 1v14a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1V7.414a1 1 0 0 0-.293-.707ZM16 20v-6a1 1 0 0 0-1-1H9a1 1 0 0 0-1 1v6h8ZM9 4h6v3a1 1 0 0 1-1 1h-4a1 1 0 0 1-1-1V4Z"
								/>
							</svg>
							<span class="text-xs text-gray-500 mt-1 whitespace-nowrap">
								{isSaving ? '저장 중...' : '저장'}
							</span>
						</button>
					</div>
				{/if}
				<ActionButtons companyInfo={bookmark} financialData={financialData} isShared={isShared} type="mycompanyinfo" />
			</div>
		</div>
	</div>
{/if}

<div class="flex flex-col w-full translate-y-1" id="collection-container">
	{#if bookmark}
		<RooibosAccessControlModal
			bind:show={showAccessControlModal}
			bind:accessControl={bookmark.access_control}
			onChange={(newAccessControl) => {
				handleAccessControlChange(newAccessControl);
			}}
			accessRoles={['read', 'write']}
		/>
		<div
			class="company-info-wrapper active {isFullscreen ? 'fullscreen' : ''} flex flex-col w-full mt-4 {isMobileOrTablet ? 'h-auto' : 'h-[calc(100vh-8rem)]'}"
			class:mobile={isMobileOrTablet}
		>
			<!-- 두 열 레이아웃으로 변경 -->
			<div class="flex-1 flex {isMobileOrTablet ? 'flex-col' : 'flex-row'} h-full">
				<!-- 왼쪽 사이드바: 메모/첨부 목록 -->
				<div class="flex-shrink-0 {isMobileOrTablet ? 'w-full mb-4' : 'w-72 max-w-72 pr-3'} flex flex-col gap-1 h-full">
					<!-- 메모 섹션 -->
					<div class="flex flex-col py-1 rounded-2xl border border-gray-50 dark:border-gray-850">
						<div class="px-3 py-1 border-b border-gray-100 dark:border-gray-800 flex justify-between items-center cursor-pointer"
							on:click={() => showMemosSection = !showMemosSection}
						>
							<h2 class="text-sm font-medium flex items-center">
								<svg
									xmlns="http://www.w3.org/2000/svg"
									class="h-4 w-4 mr-1 text-amber-500 dark:text-amber-400"
									fill="none"
									viewBox="0 0 24 24"
									stroke="currentColor"
								>
									<path
										stroke-linecap="round"
										stroke-linejoin="round"
										stroke-width="2"
										d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"
									/>
								</svg>
								메모{#if memoItems.length > 0}<span class="ml-1">({memoItems.length})</span>{/if}
							</h2>
							<button class="text-gray-500 dark:text-gray-300 font-bold">
								{#if showMemosSection}
									<svg xmlns="http://www.w3.org/2000/svg" class="h-5 w-5" viewBox="0 0 20 20" fill="currentColor" stroke-width="2">
										<path fill-rule="evenodd" d="M14.707 12.707a1 1 0 01-1.414 0L10 9.414l-3.293 3.293a1 1 0 01-1.414-1.414l4-4a1 1 0 011.414 0l4 4a1 1 0 010 1.414z" clip-rule="evenodd" />
									</svg>
								{:else}
									<svg xmlns="http://www.w3.org/2000/svg" class="h-5 w-5" viewBox="0 0 20 20" fill="currentColor" stroke-width="2">
										<path fill-rule="evenodd" d="M5.293 7.293a1 1 0 011.414 0L10 10.586l3.293-3.293a1 1 0 111.414 1.414l-4 4a1 1 0 01-1.414 0l-4-4a1 1 0 010-1.414z" clip-rule="evenodd" />
									</svg>
								{/if}
							</button>
						</div>

						{#if showMemosSection}
							<div class="w-full flex flex-col">
								<div class="px-3">
									<div class="flex mb-0.5">
										<div class="self-center ml-1 mr-3">
											<svg
												xmlns="http://www.w3.org/2000/svg"
												viewBox="0 0 20 20"
												fill="currentColor"
												class="w-4 h-4"
											>
												<path
													fill-rule="evenodd"
													d="M9 3.5a5.5 5.5 0 100 11 5.5 5.5 0 000-11zM2 9a7 7 0 1112.452 4.391l3.328 3.329a.75.75 0 11-1.06 1.06l-3.329-3.328A7 7 0 012 9z"
													clip-rule="evenodd"
												/>
											</svg>
										</div>
										<input
											class="w-full text-sm pr-4 py-1 rounded-r-xl outline-none bg-transparent"
											bind:value={memoQuery}
											placeholder="메모 검색"
										/>

										<div>
											<button
												class="ml-1 px-2 py-1 text-sm rounded hover:bg-gray-100 dark:hover:bg-gray-800 {isCreatingMemo ? 'opacity-50 cursor-not-allowed' : ''}"
												disabled={isCreatingMemo}
												on:click={() => {
													if (isCreatingMemo) return; // 중복 클릭 방지
													selectedFileId = null;
													selectedFile = null;
													setTimeout(() => {
														createAndUploadMemo('새 메모', '<p></p>');
													}, 50);
												}}
											>
												{#if isCreatingMemo}
													<svg class="size-5 animate-spin" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
														<circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
														<path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
													</svg>
												{:else}
													<svg
														xmlns="http://www.w3.org/2000/svg"
														viewBox="0 0 24 24"
														fill="none"
														stroke="currentColor"
														stroke-width="2"
														stroke-linecap="round"
														stroke-linejoin="round"
														class="size-5"
													>
														<path d="M12 5v14m-7-7h14" />
													</svg>
												{/if}
											</button>
										</div>
									</div>
								</div>

								{#if memoItems.length > 0}
									<div class="flex overflow-y-auto {isMobileOrTablet ? 'max-h-48' : 'h-full'} w-full scrollbar-hidden text-xs">
										<!-- 메모 목록 커스텀 표시 -->
										<div class="w-full">
											{#each filteredMemoItems as memo}
												<div
													class="mt-1 px-2 py-2 rounded-lg {selectedFileId === memo.id ? 'bg-gray-50 dark:bg-gray-850' : 'bg-transparent'} hover:bg-gray-50 dark:hover:bg-gray-850 transition flex justify-between cursor-pointer
													{memo.isCreating ? 'opacity-70' : ''}"
													on:click={() => {
														if (memo.isCreating) return; // 생성 중일 때는 클릭 불가
														if (selectedFileId === memo.id) {
															// 이미 선택된 메모를 클릭해도 닫지 않음 (closeContent 호출 제거)
														} else {
															selectedFileId = memo.id;
															// selectedFile은 반응형 로직에 의해 자동으로 업데이트됨
															contentType = 'memo';
															scrollToContent(); // 콘텐츠 영역으로 스크롤
														}
													}}
												>
													<div class="flex items-center gap-2 overflow-hidden">
														<div class="font-medium text-sm truncate flex items-center">
															{memo?.meta?.name ? memo.meta.name.replace('.txt', '') : '무제'}
														</div>
														<div class="text-xs text-gray-500 whitespace-nowrap">
															{memo.created_at ? formatDate(memo.created_at) : formatDate(new Date().toISOString())}
														</div>
													</div>
													{#if ((!memo.user_id && currentUser) || (memo.user_id === currentUser.id) || (currentUser && bookmark && currentUser.id === bookmark.bookmark_user_id)) && !memo.isCreating}
													<button
														class="text-gray-400 hover:text-gray-600 dark:hover:text-gray-200 self-center"
														on:click|stopPropagation={() => confirmDeleteMemo(memo.id)}
													>
														<svg xmlns="http://www.w3.org/2000/svg" class="h-4 w-4" viewBox="0 0 20 20" fill="currentColor">
															<path fill-rule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clip-rule="evenodd" />
														</svg>
													</button>
													{:else if memo.isCreating}
													<div class="self-center text-gray-400">
														<svg class="h-4 w-4 animate-spin" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
															<circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
															<path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
														</svg>
													</div>
													{/if}
												</div>
											{/each}
										</div>
									</div>
								{:else}
									<div class="my-3 flex flex-col justify-center text-center text-gray-500 text-xs">
										<div>
											메모가 없습니다
										</div>
									</div>
								{/if}
							</div>
						{/if}
					</div>

					<!-- 첨부파일 섹션 -->
					<div class="flex flex-col py-1 rounded-2xl border border-gray-50 dark:border-gray-850 mt-0.5">
						<div class="px-3 py-1 border-b border-gray-100 dark:border-gray-800 flex justify-between items-center cursor-pointer"
							on:click={() => showFilesSection = !showFilesSection}
						>
							<h2 class="text-sm font-medium flex items-center">
								<svg
									xmlns="http://www.w3.org/2000/svg"
									class="h-4 w-4 mr-1 text-gray-600 dark:text-gray-300"
									fill="none"
									viewBox="0 0 24 24"
									stroke="currentColor"
								>
									<path
										stroke-linecap="round"
										stroke-linejoin="round"
										stroke-width="2"
										d="M18.375 12.739l-7.693 7.693a4.5 4.5 0 01-6.364-6.364l10.94-10.94A3 3 0 1119.5 7.372L8.552 18.32m.009-.01l-.01.01m5.699-9.941l-7.81 7.81a1.5 1.5 0 002.112 2.13"
									/>
								</svg>
								첨부파일{#if filteredItems.length > 0}<span class="ml-1">({filteredItems.length})</span>{/if}
							</h2>
							<button class="text-gray-500 dark:text-gray-300 font-bold">
								{#if showFilesSection}
									<svg xmlns="http://www.w3.org/2000/svg" class="h-5 w-5" viewBox="0 0 20 20" fill="currentColor" stroke-width="2">
										<path fill-rule="evenodd" d="M14.707 12.707a1 1 0 01-1.414 0L10 9.414l-3.293 3.293a1 1 0 01-1.414-1.414l4-4a1 1 0 011.414 0l4 4a1 1 0 010 1.414z" clip-rule="evenodd" />
									</svg>
								{:else}
									<svg xmlns="http://www.w3.org/2000/svg" class="h-5 w-5" viewBox="0 0 20 20" fill="currentColor" stroke-width="2">
										<path fill-rule="evenodd" d="M5.293 7.293a1 1 0 011.414 0L10 10.586l3.293-3.293a1 1 0 111.414 1.414l-4 4a1 1 0 01-1.414 0l-4-4a1 1 0 010-1.414z" clip-rule="evenodd" />
									</svg>
								{/if}
							</button>
						</div>

						{#if showFilesSection}
							<div class="w-full flex flex-col">
								<div class="px-3">
									<div class="flex mb-0.5">
										<div class="self-center ml-1 mr-3">
											<svg
												xmlns="http://www.w3.org/2000/svg"
												viewBox="0 0 20 20"
												fill="currentColor"
												class="w-4 h-4"
											>
												<path
													fill-rule="evenodd"
													d="M9 3.5a5.5 5.5 0 100 11 5.5 5.5 0 000-11zM2 9a7 7 0 1112.452 4.391l3.328 3.329a.75.75 0 11-1.06 1.06l-3.329-3.328A7 7 0 012 9z"
													clip-rule="evenodd"
												/>
											</svg>
										</div>
										<input
											class="w-full text-sm pr-4 py-1 rounded-r-xl outline-none bg-transparent"
											bind:value={fileQuery}
											placeholder="파일 검색"
										/>

										<div>
											<Dropdown>
												<button
													class="ml-1 px-2 py-1 text-sm rounded hover:bg-gray-100 dark:hover:bg-gray-800"
													on:click={() => {}}
												>
													<svg
														xmlns="http://www.w3.org/2000/svg"
														viewBox="0 0 24 24"
														fill="none"
														stroke="currentColor"
														stroke-width="2"
														stroke-linecap="round"
														stroke-linejoin="round"
														class="size-5"
													>
														<path d="M12 5v14m-7-7h14" />
													</svg>
												</button>

												<div slot="content">
													<DropdownMenu.Content
														class="w-full max-w-[200px] rounded-xl px-1 py-1 border border-gray-300/30 dark:border-gray-700/50 z-50 bg-white dark:bg-gray-850 dark:text-white shadow-sm"
														sideOffset={10}
														alignOffset={-8}
														side="bottom"
														align="start"
														transition={flyAndScale}
													>
														<DropdownMenu.Item
															class="flex gap-2 items-center px-3 py-2 text-sm font-medium cursor-pointer hover:bg-gray-50 dark:hover:bg-gray-800 rounded-xl"
															on:click={() => {
																document.getElementById('files-input').click();
															}}
														>
															<DocumentArrowUpSolid />
															<div class="line-clamp-1">{$i18n.t('파일 업로드')}</div>
														</DropdownMenu.Item>

														{#if $config?.features?.enable_google_drive_integration}
															<DropdownMenu.Item
																class="flex gap-2 items-center px-3 py-2 text-sm font-medium cursor-pointer hover:bg-gray-50 dark:hover:bg-gray-800 rounded-xl"
																on:click={() => {
																	uploadGoogleDriveHandler();
																}}
															>
																<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 87.3 78" class="w-5 h-5">
																	<path
																		d="m6.6 66.85 3.85 6.65c.8 1.4 1.95 2.5 3.3 3.3l13.75-23.8h-27.5c0 1.55.4 3.1 1.2 4.5z"
																		fill="#0066da"
																	/>
																	<path
																		d="m43.65 25-13.75-23.8c-1.35.8-2.5 1.9-3.3 3.3l-25.4 44a9.06 9.06 0 0 0 -1.2 4.5h27.5z"
																		fill="#00ac47"
																	/>
																	<path
																		d="m73.55 76.8c1.35-.8 2.5-1.9 3.3-3.3l1.6-2.75 7.65-13.25c.8-1.4 1.2-2.95 1.2-4.5h-27.502l5.852 11.5z"
																		fill="#ea4335"
																	/>
																	<path
																		d="m43.65 25 13.75-23.8c-1.35-.8-2.9-1.2-4.5-1.2h-18.5c-1.6 0-3.15.45-4.5 1.2z"
																		fill="#00832d"
																	/>
																	<path
																		d="m59.8 53h-32.3l-13.75 23.8c1.35.8 2.9 1.2 4.5 1.2h50.8c1.6 0 3.15-.45 4.5-1.2z"
																		fill="#2684fc"
																	/>
																	<path
																		d="m73.4 26.5-12.7-22c-.8-1.4-1.95-2.5-3.3-3.3l-13.75 23.8 16.15 28h27.45c0-1.55-.4-3.1-1.2-4.5z"
																		fill="#ffba00"
																	/>
																</svg>
																<div class="line-clamp-1">{$i18n.t('Google Drive')}</div>
															</DropdownMenu.Item>
														{/if}

														{#if $config?.features?.enable_onedrive_integration}
															<DropdownMenu.Item
																class="flex gap-2 items-center px-3 py-2 text-sm font-medium cursor-pointer hover:bg-gray-50 dark:hover:bg-gray-800 rounded-xl"
																on:click={() => {
																	uploadOneDriveHandler();
																}}
															>
																<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32" class="w-5 h-5" fill="none">
																	<mask
																		id="mask0_87_7796"
																		style="mask-type:alpha"
																		maskUnits="userSpaceOnUse"
																		x="0"
																		y="6"
																		width="32"
																		height="20"
																	>
																		<path
																			d="M7.82979 26C3.50549 26 0 22.5675 0 18.3333C0 14.1921 3.35322 10.8179 7.54613 10.6716C9.27535 7.87166 12.4144 6 16 6C20.6308 6 24.5169 9.12183 25.5829 13.3335C29.1316 13.3603 32 16.1855 32 19.6667C32 23.0527 29 26 25.8723 25.9914L7.82979 26Z"
																			fill="#C4C4C4"
																		/>
																	</mask>
																	<g mask="url(#mask0_87_7796)">
																		<path
																			d="M7.83017 26.0001C5.37824 26.0001 3.18957 24.8966 1.75391 23.1691L18.0429 16.3335L30.7089 23.4647C29.5926 24.9211 27.9066 26.0001 26.0004 25.9915C23.1254 26.0001 12.0629 26.0001 7.83017 26.0001Z"
																			fill="url(#paint0_linear_87_7796)"
																		/>
																		<path
																			d="M25.5785 13.3149L18.043 16.3334L30.709 23.4647C31.5199 22.4065 32.0004 21.0916 32.0004 19.6669C32.0004 16.1857 29.1321 13.3605 25.5833 13.3337C25.5817 13.3274 25.5801 13.3212 25.5785 13.3149Z"
																			fill="url(#paint1_linear_87_7796)"
																		/>
																		<path
																			d="M7.06445 10.7028L18.0423 16.3333L25.5779 13.3148C24.5051 9.11261 20.6237 6 15.9997 6C12.4141 6 9.27508 7.87166 7.54586 10.6716C7.3841 10.6773 7.22358 10.6877 7.06445 10.7028Z"
																			fill="url(#paint2_linear_87_7796)"
																		/>
																		<path
																			d="M1.7535 23.1687L18.0425 16.3331L7.06471 10.7026C3.09947 11.0792 0 14.3517 0 18.3331C0 20.1665 0.657197 21.8495 1.7535 23.1687Z"
																			fill="url(#paint3_linear_87_7796)"
																		/>
																	</g>
																	<defs>
																		<linearGradient
																			id="paint0_linear_87_7796"
																			x1="4.42591"
																			y1="24.6668"
																			x2="27.2309"
																			y2="23.2764"
																			gradientUnits="userSpaceOnUse"
																		>
																			<stop stop-color="#2086B8" />
																			<stop offset="1" stop-color="#46D3F6" />
																		</linearGradient>
																		<linearGradient
																			id="paint1_linear_87_7796"
																			x1="23.8302"
																			y1="19.6668"
																			x2="30.2108"
																			y2="15.2082"
																			gradientUnits="userSpaceOnUse"
																		>
																			<stop stop-color="#1694DB" />
																			<stop offset="1" stop-color="#62C3FE" />
																		</linearGradient>
																		<linearGradient
																			id="paint2_linear_87_7796"
																			x1="8.51037"
																			y1="7.33333"
																			x2="23.3335"
																			y2="15.9348"
																			gradientUnits="userSpaceOnUse"
																		>
																			<stop stop-color="#0D3D78" />
																			<stop offset="1" stop-color="#063B83" />
																		</linearGradient>
																		<linearGradient
																			id="paint3_linear_87_7796"
																			x1="-0.340429"
																			y1="19.9998"
																			x2="14.5634"
																			y2="14.4649"
																			gradientUnits="userSpaceOnUse"
																		>
																			<stop stop-color="#16589B" />
																			<stop offset="1" stop-color="#1464B7" />
																		</linearGradient>
																	</defs>
																</svg>
																<div class="line-clamp-1">{$i18n.t('OneDrive')}</div>
															</DropdownMenu.Item>
														{/if}
													</DropdownMenu.Content>
												</div>
											</Dropdown>
										</div>
									</div>
								</div>

								{#if filteredItems.length > 0}
									<div class="flex overflow-y-auto {isMobileOrTablet ? 'max-h-48' : 'h-full'} w-full scrollbar-hidden text-xs">
										<!-- 첨부파일 목록 커스텀 표시 -->
										<div class="w-full">
											{#each filteredFileItems as file}
												<div
													class="mt-1 px-2 py-2 rounded-lg {selectedFileId === file.id ? 'bg-gray-50 dark:bg-gray-850' : 'bg-transparent'} hover:bg-gray-50 dark:hover:bg-gray-850 transition flex justify-between cursor-pointer
													{file.isCreating ? 'opacity-70' : ''}"
													on:click={() => {
														if (file.isCreating) return; // 생성 중일 때는 클릭 불가

														// Office 파일인 경우 자동 다운로드만 실행하고 화면 전환은 하지 않음
														if (/\.(xlsx|xls|docx|doc|pptx|ppt)$/i.test(file?.meta?.name || '')) {
															downloadFile(file.id, file?.meta?.name || '');
															return;
														}

														// PDF 파일인 경우 모바일이나 iOS 기기에서는 바로 다운로드
														if ((isMobileOrTablet || isIOSDevice) && file?.meta?.name?.toLowerCase().endsWith('.pdf')) {
															// window.open 대신 다운로드 링크를 생성하고 클릭하여 다운로드 확인 메시지 없애기
															const a = document.createElement('a');
															a.href = `${WEBUI_API_BASE_URL}/rooibos/mycompanies/files/${file.id}/content`;
															a.download = file?.meta?.name || 'document.pdf'; // 다운로드 속성 추가하여 확인 메시지 방지
															a.style.display = 'none';
															document.body.appendChild(a);
															a.click();
															setTimeout(() => {
																document.body.removeChild(a);
															}, 100);
															return;
														}

														if (selectedFileId === file.id) {
															// 이미 선택된 파일을 클릭해도 닫지 않음 (closeContent 호출 제거)
														} else {
															selectedFileId = file.id;
															// selectedFile은 반응형 로직에 의해 자동으로 업데이트됨
															contentType = 'file';
															scrollToContent(); // 콘텐츠 영역으로 스크롤
														}
													}}
												>
													<div class="flex-1 overflow-hidden">
														<div class="font-medium text-sm truncate flex items-center">
															{file?.meta?.name || file?.name || '파일명 없음'}
														</div>
														<div class="flex items-center gap-2 text-xs text-gray-500">
															<span>{file.created_at ? formatDate(file.created_at) : ''}</span>
															<span>{formatFileSize(file?.size || file?.meta?.size || 0)}</span>
														</div>
													</div>
													{#if ((!file.user_id && currentUser) || (file.user_id === currentUser.id) || (currentUser && bookmark && currentUser.id === bookmark.bookmark_user_id)) && !file.isCreating}
													<button
														class="text-gray-400 hover:text-gray-600 dark:hover:text-gray-200 self-center"
														on:click|stopPropagation={() => confirmDeleteFile(file.id)}
													>
														<svg xmlns="http://www.w3.org/2000/svg" class="h-4 w-4" viewBox="0 0 20 20" fill="currentColor">
															<path fill-rule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clip-rule="evenodd" />
														</svg>
													</button>
													{:else if file.isCreating}
													<div class="self-center text-gray-400">
														<svg class="h-4 w-4 animate-spin" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
															<circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
															<path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
														</svg>
													</div>
													{/if}
												</div>
											{/each}
										</div>
									</div>
								{:else}
									<div class="my-3 flex flex-col justify-center text-center text-gray-500 text-xs">
										<div>
											첨부파일이 없습니다
										</div>
									</div>
								{/if}
							</div>
						{/if}
					</div>

					<!-- 채팅 리스트 섹션 -->
					{#if chatList && chatList.length > 0}
						<div class="flex flex-col border border-gray-50 dark:border-gray-850 rounded-2xl {isMobileOrTablet ? 'mb-4' : 'mt-0.5'}">
							<div class="px-3 py-1 border-b border-gray-100 dark:border-gray-800 flex justify-between items-center cursor-pointer"
								on:click={() => showChatsSection = !showChatsSection}
							>
								<h2 class="text-sm font-medium flex items-center">
									<svg
										xmlns="http://www.w3.org/2000/svg"
										class="h-4 w-4 mr-1 text-teal-500 dark:text-teal-400"
										fill="none"
										viewBox="0 0 24 24"
										stroke="currentColor"
									>
										<path
												stroke-linecap="round"
												stroke-linejoin="round"
												stroke-width="2"
												d="m16.862 4.487 1.687-1.688a1.875 1.875 0 1 1 2.652 2.652L10.582 16.07a4.5 4.5 0 0 1-1.897 1.13L6 18l.8-2.685a4.5 4.5 0 0 1 1.13-1.897l8.932-8.931Zm0 0L19.5 7.125M18 14v4.75A2.25 2.25 0 0 1 15.75 21H5.25A2.25 2.25 0 0 1 3 18.75V8.25A2.25 2.25 0 0 1 5.25 6H10"
										/>
									</svg>
									채팅{#if chatList && chatList.length > 0}<span class="ml-1">({chatList.length})</span>{/if}
								</h2>
								<button class="text-gray-500 dark:text-gray-300 font-bold">
									{#if showChatsSection}
										<svg xmlns="http://www.w3.org/2000/svg" class="h-5 w-5" viewBox="0 0 20 20" fill="currentColor" stroke-width="2">
											<path fill-rule="evenodd" d="M14.707 12.707a1 1 0 01-1.414 0L10 9.414l-3.293 3.293a1 1 0 01-1.414-1.414l4-4a1 1 0 011.414 0l4 4a1 1 0 010 1.414z" clip-rule="evenodd" />
										</svg>
									{:else}
										<svg xmlns="http://www.w3.org/2000/svg" class="h-5 w-5" viewBox="0 0 20 20" fill="currentColor" stroke-width="2">
											<path fill-rule="evenodd" d="M5.293 7.293a1 1 0 011.414 0L10 10.586l3.293-3.293a1 1 0 111.414 1.414l-4 4a1 1 0 01-1.414 0l-4-4a1 1 0 010-1.414z" clip-rule="evenodd" />
										</svg>
									{/if}
								</button>
							</div>
							{#if showChatsSection}
								<div class="w-full flex flex-col">
									<div class="px-3">
										<div class="flex mb-0.5">
											<div class="self-center ml-1 mr-3">
												<svg
													xmlns="http://www.w3.org/2000/svg"
													viewBox="0 0 20 20"
													fill="currentColor"
													class="w-4 h-4"
												>
													<path
														fill-rule="evenodd"
														d="M9 3.5a5.5 5.5 0 100 11 5.5 5.5 0 000-11zM2 9a7 7 0 1112.452 4.391l3.328 3.329a.75.75 0 11-1.06 1.06l-3.329-3.328A7 7 0 012 9z"
														clip-rule="evenodd"
													/>
												</svg>
											</div>
											<input
												class="w-full text-sm pr-4 py-1 rounded-r-xl outline-none bg-transparent"
												bind:value={chatQuery}
												placeholder="채팅 검색"
											/>
										</div>
									</div>
									<div class="overflow-y-auto p-2">
										{#each filteredChatItems as chat}
											<div
												class="mb-1 w-full text-left rounded bg-gray-50 dark:bg-gray-800 p-1 cursor-pointer text-xs flex justify-between items-center"
											>
												<div
													class="truncate flex-1"
													on:click={() => moveToExistingChat(chat)}
												>
													{chat.title}
												</div>
												{#if currentUser && bookmark && currentUser.id === bookmark.bookmark_user_id}
												<button
													class="text-gray-400 hover:text-gray-600 dark:hover:text-gray-200 self-center ml-2"
													on:click|stopPropagation={() => {
														confirmDeleteChat(chat.id);
													}}
												>
													<svg xmlns="http://www.w3.org/2000/svg" class="h-4 w-4" viewBox="0 0 20 20" fill="currentColor">
														<path fill-rule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clip-rule="evenodd" />
													</svg>
												</button>
												{/if}
											</div>
										{/each}
									</div>
								</div>
							{/if}
						</div>
					{/if}
				</div>

				<!-- 오른쪽 콘텐츠 영역 -->
				<div class="flex-1 flex flex-col h-full {isMobileOrTablet ? '' : 'ml-3'}" bind:this={contentRef}>
					{#if contentType === 'company'}
						<!-- 기업 상세 정보 표시 -->
						<div class="p-4 space-y-2 h-full overflow-auto">
							<CompanyDetail
								company={bookmark}
								{financialData}
								isPrivateCompany={bookmark.company_type === 'private' || isPrivateCompany}
								entityType={bookmark?.entity_type?.toUpperCase() || entityType?.toUpperCase()}
								bind:this={companyDetailRef}
							/>
						</div>
					{:else if contentType === 'memo' && selectedFile}
						<!-- 메모 콘텐츠 표시 -->
						<div class="flex-1 flex flex-col h-full">
							<div class="flex justify-between items-center w-full py-2 px-4 bg-white dark:bg-gray-900">
								<div class="text-lg font-medium truncate">
									<input
										type="text"
										class="w-full bg-transparent border-none outline-none px-0 font-medium"
										value={selectedFile?.meta?.name ? selectedFile.meta.name.replace('.txt', '') : '무제'}
										on:blur={(e) => {
											if (e.target.value.trim() !== '') {
												// 기존 이름과 다른 경우에만 업데이트
												const cleanedName = e.target.value.replace(/\.txt$/i, '');
												const newFilename = cleanedName + '.txt';

												if (newFilename !== selectedFile.meta.name) {
													selectedFile.meta.name = newFilename;

													// 왼쪽 메모 목록에도 즉시 업데이트
													memoItems = memoItems.map(memo => {
														if (memo.id === selectedFile.id) {
															return { ...memo, meta: { ...memo.meta, name: newFilename } };
														}
														return memo;
													});

													// Fuse 인스턴스 업데이트
													memoFuse = new Fuse(memoItems, {
														keys: ['meta.name', 'meta.description']
													});

													updateFileContentHandler();
												}
											}
										}}
									/>
								</div>
								<button
									class="ml-2 p-1 rounded hover:bg-gray-100 dark:hover:bg-gray-800"
									on:click={() => {
										selectedFileId = null;
										selectedFile = null;
										contentType = 'company';
									}}
								>
									<svg xmlns="http://www.w3.org/2000/svg" class="h-5 w-5" viewBox="0 0 20 20" fill="currentColor">
										<path fill-rule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clip-rule="evenodd" />
									</svg>
								</button>
							</div>
							<div class="flex-1 overflow-auto p-4">
								<NoteEditor
									bind:this={noteEditor}
									initialTitle={selectedFile?.meta?.name ? selectedFile.meta.name.replace('.txt', '') : '무제'}
									initialContent={selectedFile?.data?.content || '<p></p>'}
									selectedFile={selectedFile}
									on:change={(e) => {
										if (selectedFile && selectedFile.data) {
											selectedFile.data.content = e.detail;
											updateFileContent(selectedFile, e.detail);
										}
									}}
									on:titleChange={(e) => {
										if (selectedFile && selectedFile.meta) {
											const cleanedName = e.detail.replace(/\.txt$/i, '');
											const newFilename = cleanedName + '.txt';

											// 기존 이름과 다른 경우에만 업데이트
											if (selectedFile.meta.name !== newFilename) {
												selectedFile.meta.name = newFilename;

												// 왼쪽 메모 목록에도 즉시 업데이트
												memoItems = memoItems.map(memo => {
													if (memo.id === selectedFile.id) {
														return { ...memo, meta: { ...memo.meta, name: newFilename } };
													}
													return memo;
												});

												// Fuse 인스턴스 업데이트
												memoFuse = new Fuse(memoItems, {
													keys: ['meta.name', 'meta.description']
												});

												updateFileContentHandler();
											}
										}
									}}
								/>
							</div>
						</div>
					{:else if contentType === 'file' && selectedFile}
						<!-- 파일 콘텐츠 표시 -->
						<div class="flex flex-col w-full h-full">
							<div class="flex justify-between items-center w-full py-2 px-4 bg-white dark:bg-gray-900">
								<div class="text-lg font-medium truncate">
									<span class="line-clamp-1">
										{selectedFile?.meta?.name || selectedFile?.name || '파일명 없음'}
									</span>
								</div>
								<button
									class="ml-2 p-1 rounded hover:bg-gray-100 dark:hover:bg-gray-800"
									on:click={() => {
										selectedFileId = null;
										selectedFile = null;
										contentType = 'company';
									}}
								>
									<svg xmlns="http://www.w3.org/2000/svg" class="h-5 w-5" viewBox="0 0 20 20" fill="currentColor">
										<path fill-rule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clip-rule="evenodd" />
									</svg>
								</button>
							</div>

							<div class="flex-1 w-full h-full max-h-full bg-transparent outline-hidden overflow-y-auto scrollbar-hidden p-4">
								{#if selectedFile?.meta?.name?.toLowerCase().endsWith('.jpg') || selectedFile?.meta?.name?.toLowerCase().endsWith('.jpeg') || selectedFile?.meta?.name?.toLowerCase().endsWith('.png') || selectedFile?.meta?.name?.toLowerCase().endsWith('.gif')}
									<!-- 이미지 파일인 경우 -->
									<div class="flex justify-center h-full">
										<img
											src={`${WEBUI_API_BASE_URL}/rooibos/mycompanies/files/${selectedFile.id}/content`}
											alt={selectedFile?.meta?.name || selectedFile?.name}
											class="object-contain"
											style="max-width: 100%; max-height: 100%;"
										/>
									</div>
								{:else if selectedFile?.meta?.name?.toLowerCase().endsWith('.pdf')}
									<!-- PDF 파일인 경우 -->
									<div class="h-full">
										{#if !isMobileOrTablet && !isIOSDevice}
											<!-- 데스크탑 환경(iOS 기기 제외)에서는 iframe으로 PDF 표시 -->
											<iframe
												src={`${WEBUI_API_BASE_URL}/rooibos/mycompanies/files/${selectedFile.id}/content`}
												title={selectedFile?.meta?.name || selectedFile?.name}
												class="w-full h-full border-0"
											></iframe>
										{:else}
											<!-- 모바일/패드 환경 또는 iOS 기기에서는 다운로드 방식으로 열기 -->
											<div class="flex flex-col items-center justify-center h-full p-4" use:autoPDFDownload>
												<div class="text-gray-500">PDF 파일을 열고 있습니다...</div>
											</div>
										{/if}
									</div>
								{:else}
									<!-- 기타 모든 파일 - Office 파일은 자동 다운로드 시도 -->
									<div class="h-full">
										{#if /\.(xlsx|xls|docx|doc|pptx|ppt)$/i.test(selectedFile?.meta?.name || '')}
											<!-- Office 파일인 경우 숨겨진 다운로드 링크 제공 -->
											<a
												href={`${WEBUI_API_BASE_URL}/rooibos/mycompanies/files/${selectedFile.id}/content`}
												target="_blank"
												rel="noopener"
												download={selectedFile?.meta?.name}
												class="hidden"
												use:autoDownload
											></a>
										{/if}

										<!-- 파일 내용 표시 -->
										<div class="whitespace-pre-wrap p-4">
											{#if selectedFile?.data?.content}
												{selectedFile.data.content}
											{:else}
												<div class="flex items-center justify-center h-full">
													<div>{selectedFile?.meta?.name || selectedFile?.name || '파일명 없음'}</div>
												</div>
											{/if}
										</div>
									</div>
								{/if}
							</div>
						</div>
					{:else if contentType === 'chat' && sharedChat}
						<!-- 채팅 내용 표시 -->
						<div class="flex flex-col h-full dark:bg-gray-900 text-gray-700 dark:text-gray-100">
							<div class="flex justify-between items-center px-5 py-4 border-b border-gray-200 dark:border-gray-700">
								<div class="text-xl font-semibold line-clamp-1 pr-2">
									{sharedChatTitle}
								</div>
								<button
									class="self-center p-1.5 hover:bg-gray-100 dark:hover:bg-gray-800 rounded-md transition-colors flex-shrink-0"
									on:click={() => {
										sharedChat = null;
										contentType = 'company';
									}}
								>
									<svg
										xmlns="http://www.w3.org/2000/svg"
										viewBox="0 0 24 24"
										fill="currentColor"
										class="w-5 h-5"
									>
										<path
											fill-rule="evenodd"
											d="M5.47 5.47a.75.75 0 011.06 0L12 10.94l5.47-5.47a.75.75 0 111.06 1.06L13.06 12l5.47 5.47a.75.75 0 11-1.06 1.06L12 13.06l-5.47 5.47a.75.75 0 01-1.06-1.06L10.94 12 5.47 6.53a.75.75 0 010-1.06z"
											clip-rule="evenodd"
										/>
									</svg>
								</button>
							</div>
							<div class="flex-1 overflow-auto">
								{#if sharedChat}
									<Messages
										className="h-full flex pt-3 pb-6 px-1"
										user={sharedChatUser}
										chatId={sharedChat.id}
										readOnly={true}
										selectedModels={sharedChatSelectedModels}
										processing=""
										bind:history={sharedChatHistory}
										bind:messages={sharedChatMessages}
										bind:autoScroll={sharedChatAutoScroll}
										bottomPadding={false}
										sendPrompt={() => {}}
										continueResponse={() => {}}
										regenerateResponse={() => {}}
									/>
								{:else}
									<div class="h-full flex w-full">
										<div class="m-auto text-center">
											<div class="text-gray-500 mb-4">채팅 내용을 불러오는 중입니다...</div>
										</div>
									</div>
								{/if}
							</div>
						</div>
					{/if}
				</div>
			</div>
		</div>
	{:else}
		<div class="w-full h-full flex justify-center items-center" style="min-height: calc(100vh - 10rem);">
			<Spinner />
		</div>
	{/if}
</div>
