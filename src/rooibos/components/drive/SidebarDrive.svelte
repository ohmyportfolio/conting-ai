<script lang="ts">
	import { toast } from 'svelte-sonner';
	import { v4 as uuidv4 } from 'uuid';
	import { getContext } from 'svelte';
	import { user, showSidebar, mobile } from '$lib/stores';
	import { folderUpdateTrigger, triggerFolderUpdate } from '$rooibos/stores';
	import { createNewRooibosFolder, getRooibosFolders } from '$rooibos/apis/folder/folder';
	import DriveFolder from '$rooibos/components/drive/DriveFolder.svelte';
	import DriveFolderMenu from '$rooibos/components/drive/DriveFolderMenu.svelte';
	import { goto } from '$app/navigation';
	import { page } from '$app/stores';

	// 폴더 인터페이스 정의
	interface RooibosFolder {
		id: string;
		name: string;
		parent_id: string | null;
		created_at: number;
		updated_at: number;
		type: string;
		childrenIds?: string[];
		isTrash?: boolean;
		isShared?: boolean;
	}

	interface RooibosFolders {
		[key: string]: RooibosFolder;
	}

    export let collapsible = true;
    export let open = true;
    
	let rooibosFolders: RooibosFolders = {}; 

	const initRooibosFolders = async () => {
		const folderList = await getRooibosFolders(localStorage.token, $user?.id).catch((error) => {
			toast.error(`${error}`);
			return [];
		});

		rooibosFolders = {};

		// 폴더 초기화
		for (const folder of folderList) {
			rooibosFolders[folder.id] = { ...(rooibosFolders[folder.id] || {}), ...folder };
		}

		// 부모-자식 관계 설정
		for (const folder of folderList) {
			if (folder.parent_id) {
				if (!rooibosFolders[folder.parent_id]) {
					rooibosFolders[folder.parent_id] = {
						id: folder.parent_id,
						name: '',
						parent_id: null,
						created_at: Date.now(),
						updated_at: Date.now(),
						type: 'corp'
					}; // 부모 폴더가 없으면 생성
				}

				rooibosFolders[folder.parent_id].childrenIds = rooibosFolders[folder.parent_id].childrenIds
					? [...rooibosFolders[folder.parent_id].childrenIds, folder.id]
					: [folder.id];

				// 업데이트 시간 기준으로 정렬
				if (rooibosFolders[folder.parent_id].childrenIds) {
					rooibosFolders[folder.parent_id].childrenIds.sort((a: string, b: string) => {
						return rooibosFolders[b].updated_at - rooibosFolders[a].updated_at;
					});
				}
			}
		}

	};

	const createRooibosFolder = async (name = 'Untitled', type = 'corp') => {
		if (name === '') {
			toast.error('폴더 이름을 입력해주세요.');
			return;
		}

		const rootFolders = Object.values(rooibosFolders).filter((folder: RooibosFolder) => folder.parent_id === null && folder.type === type);
		if (rootFolders.find((folder: RooibosFolder) => folder.name.toLowerCase() === name.toLowerCase())) {
			let i = 1;
			while (
				rootFolders.find((folder: RooibosFolder) => folder.name.toLowerCase() === `${name} ${i}`.toLowerCase())
			) {
				i++;
			}
			name = `${name} ${i}`;
		}

		// 임시 폴더 추가
		const tempId = uuidv4();
		rooibosFolders = {
			...rooibosFolders,
			[tempId]: {
				id: tempId,
				name: name,
				created_at: Date.now(),
				updated_at: Date.now(),
				type: type,
				parent_id: null
			}
		};

		const res = await createNewRooibosFolder(localStorage.token, name, $user?.id, type).catch(
			(error) => {
				toast.error(`${error}`);
				return null;
			}
		);

		if (res) {
			// 폴더가 생성되면 전역 트리거 업데이트
			triggerFolderUpdate();
			await initRooibosFolders();
		}
	};

	const handleFolderDelete = async (event) => {
		console.log('delete folder');
		await initRooibosFolders();
	};
	
	// 폴더 클릭 시 모바일에서 사이드바 접기
	const handleFolderClick = () => {
		if ($mobile) {
			showSidebar.set(false);
		}
	};

	// 폴더 업데이트 감지 구독
	folderUpdateTrigger.subscribe(async () => {
		await initRooibosFolders();
	});

	// 초기 폴더 로드
	initRooibosFolders();
</script>

<DriveFolder
	collapsible={collapsible}
	className="px-2 mt-0.5"
	name="드라이브"
	onAdd={() => createRooibosFolder('Untitled', 'drive')}
	onAddLabel={'새 폴더'}
	open={open}
>
	<DriveFolderMenu
		folders={Object.values(rooibosFolders)
			.filter((folder) => folder.type === 'drive')
			.reduce((acc, folder) => {
				acc[folder.id] = folder;
				return acc;
			}, {})}
		parentId={null}
		on:delete={handleFolderDelete}
		on:folderClick={handleFolderClick}
	/>
</DriveFolder> 