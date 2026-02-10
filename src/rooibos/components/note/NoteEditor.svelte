<!-- NoteEditor.svelte -->
<script lang="ts">
	import { onMount, onDestroy, createEventDispatcher } from 'svelte';
	import { Editor } from '@tiptap/core';
	import { Plugin, PluginKey, TextSelection, NodeSelection } from 'prosemirror-state';
	import { Decoration, DecorationSet } from 'prosemirror-view';
	import { Extension } from '@tiptap/core';
	import { Collaboration } from '@tiptap/extension-collaboration';
	import { CollaborationCursor } from '@tiptap/extension-collaboration-cursor';
	import * as Y from 'yjs';
	import { getExtensions } from './tiptapExtension';
	import BubbleMenu from './BubbleMenu.svelte';
	import CollaboratorsList from './CollaboratorsList.svelte';
	import { showLineMenu } from './LineMenu.svelte';
	import { HocuspocusProvider } from '@hocuspocus/provider';
	import { get } from 'svelte/store';
	import { user } from '$lib/stores';
	import Placeholder from '@tiptap/extension-placeholder';
	import { WEBUI_API_BASE_URL } from '$lib/constants';

	const dispatch = createEventDispatcher();

	interface ExtendedHocuspocusProvider extends HocuspocusProvider {
		websocket?: WebSocket;
	}

	interface ExtendedNode extends Node {
		parent?: {
			type?: {
				name?: string;
			}
		};
		type?: {
			name?: string;
		};
	}

	interface HTMLDivElementWithCleanup extends HTMLDivElement {
		cleanupListeners?: () => void;
	}

	interface Note {
		title?: string;
		content?: any;
	}

	interface EditorState {
		bold: boolean;
		italic: boolean;
		underline: boolean;
		strike: boolean;
		textStyle: boolean;
		highlight: boolean;
		link: boolean;
		textAlignLeft: boolean;
		textAlignCenter: boolean;
		textAlignRight: boolean;
		heading3: boolean;
	}

	interface Position {
		x: number;
		y: number;
	}

	interface ActiveUser {
		id: string;
		name: string;
		color: string;
		avatar?: string;
	}

	interface SaveError {
		message: string;
		code?: number;
	}

	export let initialTitle: string = '';
	export let initialContent: any = '';
	export let selectedFile: any;

	function getFileId(): string {
		if (!selectedFile) return "";
		return selectedFile.id || "";
	}

	function getOriginalFilename(): string {
		if (!selectedFile) return "";
		return selectedFile.filename || selectedFile.name || "";
	}

	let editor: Editor | null = null;
	let editorElement: HTMLDivElementWithCleanup | null = null;
	let showSidebar = false;
	let note: Note = {};
	let manualTitleEdited = false;
	let saveTimeout: ReturnType<typeof setTimeout> | null = null;
	let bubbleMenuElement: HTMLElement | null = null;
	let isLineMenuOpen = false;

	let provider: ExtendedHocuspocusProvider | null = null;
	let activeUsers: ActiveUser[] = [];
	let websocketCheckInterval: ReturnType<typeof setInterval> | null = null;
	let initialSyncComplete = false;  // 초기 동기화 완료 여부 추적
	let localContentUpdate: string | null = null;    // 로컬 업데이트 추적
	let isSaving = false;             // 저장 중 상태 추적

	let editorState: EditorState = {
		bold: false,
		italic: false,
		underline: false,
		strike: false,
		textStyle: false,
		highlight: false,
		link: false,
		textAlignLeft: false,
		textAlignCenter: false,
		textAlignRight: false,
		heading3: false
	};

	const { id: noteId } = selectedFile;

	let colorPickerPosition: Position = { x: 0, y: 0 };
	let highlightPickerPosition: Position = { x: 0, y: 0 };
	let alignmentDropdownPosition: Position = { x: 0, y: 0 };

	let showLinkInput = false;
	let linkInputPosition: Position = { x: 0, y: 0 };
	let linkInputValue = '';

	let showColorPicker = false;
	let showHighlightPicker = false;
	let showAlignmentOptions = false;

	let styleEl: HTMLStyleElement | null = null;
	let yActiveUsersObserver: ((event: Y.YMapEvent<any>) => void) | null = null;
	let providerSyncedListener: (() => void) | null = null;
	let providerErrorListener: ((error: Error | unknown) => void) | null = null;
	let wsErrorListener: ((error: Event) => void) | null = null;

	// 마우스 이벤트 핸들러를 명명된 함수로 정의
	function onMouseMove(): void {
		if (bubbleMenuElement && bubbleMenuElement.style.visibility === 'visible') {
			adjustBubbleMenuPosition();
		}
	}

	function adjustBubbleMenuPosition(): void {
		if (!bubbleMenuElement) return;

		// 화면 경계와의 여백
		const margin = 20;
		const viewportWidth = window.innerWidth;

		// 스타일 초기화
		bubbleMenuElement.style.transform = '';

		// 버블 메뉴의 너비 제한
		const maxWidth = viewportWidth - (margin * 2);
		bubbleMenuElement.style.maxWidth = `${maxWidth}px`;

		// 위치 확인 후 경계를 벗어나면 위치 조정
		const rect = bubbleMenuElement.getBoundingClientRect();
		if (rect.right > viewportWidth - margin) {
			const offset = rect.right - (viewportWidth - margin);
			bubbleMenuElement.style.transform = `translateX(-${offset}px)`;
		}
	}

	function updateEditorState(): void {
		if (!editor) return;

		if (isLineMenuOpen) {
			if (bubbleMenuElement) {
				bubbleMenuElement.style.visibility = 'hidden';
				bubbleMenuElement.style.display = 'none';
			}
		} else if (editor.state.selection.empty) {
			if (bubbleMenuElement) {
				bubbleMenuElement.style.visibility = 'hidden';
				bubbleMenuElement.style.display = 'none';
			}
		} else {
			if (bubbleMenuElement) {
				bubbleMenuElement.style.visibility = 'visible';
				bubbleMenuElement.style.display = 'flex';

				setTimeout(adjustBubbleMenuPosition, 0);
			}
		}

		editorState = {
			bold: editor.isActive('bold'),
			italic: editor.isActive('italic'),
			underline: editor.isActive('underline'),
			strike: editor.isActive('strike'),
			textStyle: editor.isActive('textStyle'),
			highlight: editor.isActive('highlight'),
			link: editor.isActive('link'),
			textAlignLeft: editor.isActive({ textAlign: 'left' }),
			textAlignCenter: editor.isActive({ textAlign: 'center' }),
			textAlignRight: editor.isActive({ textAlign: 'right' }),
			heading3: editor.isActive('heading', { level: 3 })
		};
	}

	function forceBubbleMenuDisplay(): void {
		if (!bubbleMenuElement || !editor || isLineMenuOpen) return;
		if (!(editor.state.selection instanceof TextSelection) || editor.state.selection.empty) return;

		// 버블 메뉴 표시 설정
		bubbleMenuElement.style.visibility = 'visible';
		bubbleMenuElement.style.display = 'flex';

		// 위치 조정을 위해 약간 지연
		setTimeout(() => {
			adjustBubbleMenuPosition();
			updateEditorState();
		}, 10);
	}

	async function translateSelectedText(): Promise<void> {
		if (!editor) return;

		const { from, to } = editor.state.selection;
		if (from === to) return;

		const selectedText = editor.state.doc.textBetween(from, to);

		try {
			const translatedText = await fetch('https://api.example.com/translate', {
				method: 'POST',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify({ text: selectedText, target: 'en' })
			})
				.then((res) => res.json())
				.then((data) => data.translatedText);

			editor.chain().focus().deleteSelection().insertContent(translatedText).run();
			updateEditorState();
		} catch (error) {
			console.error('번역 중 오류 발생:', error);
		}
	}

	function toggleBold(): void {
		if (!editor) return;
		editor.chain().focus().toggleBold().run();
		updateEditorState();
	}

	function toggleItalic(): void {
		if (!editor) return;
		editor.chain().focus().toggleItalic().run();
		updateEditorState();
	}

	function toggleUnderline(): void {
		if (!editor) return;
		editor.chain().focus().toggleUnderline().run();
		updateEditorState();
	}

	function toggleStrike(): void {
		if (!editor) return;
		editor.chain().focus().toggleStrike().run();
		updateEditorState();
	}

	function toggleColorPicker(event: MouseEvent): void {
		event.stopPropagation();

		// 버튼 위치 가져오기 (원래 방식대로)
		const buttonRect = (event.currentTarget as HTMLElement).getBoundingClientRect();
		colorPickerPosition = {
			x: buttonRect.left,
			y: buttonRect.bottom + 90  // 90px 아래로 위치 변경
		};

		// 화면 우측 경계 확인 및 조정
		const viewportWidth = window.innerWidth;
		const colorPickerWidth = 240; // 대략적인 컬러 피커 너비
		if (buttonRect.left + colorPickerWidth > viewportWidth - 20) {
			colorPickerPosition.x = Math.max(20, viewportWidth - colorPickerWidth - 20);
		}

		showColorPicker = !showColorPicker;
		showHighlightPicker = false;
		showAlignmentOptions = false;
	}

	function toggleHighlightPicker(event: MouseEvent): void {
		event.stopPropagation();

		// 버튼 위치 가져오기 (원래 방식대로)
		const buttonRect = (event.currentTarget as HTMLElement).getBoundingClientRect();
		highlightPickerPosition = {
			x: buttonRect.left,
			y: buttonRect.bottom + 90  // 90px 아래로 위치 변경
		};

		// 화면 우측 경계 확인 및 조정
		const viewportWidth = window.innerWidth;
		const highlightPickerWidth = 120; // 하이라이트 피커 너비
		if (buttonRect.left + highlightPickerWidth > viewportWidth - 20) {
			highlightPickerPosition.x = Math.max(20, viewportWidth - highlightPickerWidth - 20);
		}

		showHighlightPicker = !showHighlightPicker;
		showColorPicker = false;
		showAlignmentOptions = false;
	}

	function toggleHighlight(): void {
		if (!editor) return;

		const isHighlighted = editor.isActive('highlight');

		if (isHighlighted) {
			editor.chain().focus().unsetHighlight().run();
		} else {
			editor.chain().focus().setHighlight({ color: '#FFFF00' }).run();
		}

		updateEditorState();
	}

	function toggleAlignmentOptions(event: MouseEvent): void {
		event.stopPropagation();
		const buttonRect = (event.currentTarget as HTMLElement).getBoundingClientRect();
		alignmentDropdownPosition = {
			x: buttonRect.left,
			y: buttonRect.bottom + 10
		};

		// 화면 우측 경계 확인 및 조정
		const viewportWidth = window.innerWidth;
		const dropdownWidth = 40; // 대략적인 정렬 드롭다운 너비
		if (buttonRect.left + dropdownWidth > viewportWidth - 20) {
			alignmentDropdownPosition.x = Math.max(20, viewportWidth - dropdownWidth - 20);
		}

		showAlignmentOptions = !showAlignmentOptions;
		showColorPicker = false;
		showHighlightPicker = false;
	}

	function setColor(color: string): void {
		if (!editor) return;
		editor.chain().focus().setColor(color).run();
		showColorPicker = false;
		updateEditorState();
	}

	function setHighlight(color: string): void {
		if (!editor) return;
		editor.chain().focus().toggleHighlight({ color }).run();
		showHighlightPicker = false;
		updateEditorState();
	}

	function removeHighlight(): void {
		if (!editor) return;
		editor.chain().focus().unsetHighlight().run();
		updateEditorState();
	}

	function setTextAlignLeft(): void {
		if (!editor) return;

		const { from, to } = editor.state.selection;

		editor.chain()
			.focus()
			.unsetTextAlign()
			.setTextAlign('left')
			.run();

		editor.commands.setTextSelection({ from, to });

		showAlignmentOptions = false;
		checkAlignmentState();
		updateEditorState();
	}

	function setTextAlignCenter(): void {
		if (!editor) return;

		const { from, to } = editor.state.selection;

		editor.chain()
			.focus()
			.unsetTextAlign()
			.setTextAlign('center')
			.run();

		editor.commands.setTextSelection({ from, to });

		showAlignmentOptions = false;
		checkAlignmentState();
		updateEditorState();
	}

	function setTextAlignRight(): void {
		if (!editor) return;

		const { from, to } = editor.state.selection;

		editor.chain()
			.focus()
			.unsetTextAlign()
			.setTextAlign('right')
			.run();

		editor.commands.setTextSelection({ from, to });

		showAlignmentOptions = false;
		checkAlignmentState();
		updateEditorState();
	}

	function checkAlignmentState(): void {
		if (!editor) return;

		try {
			const isLeftAligned = editor.isActive({ textAlign: 'left' });
			const isCenterAligned = editor.isActive({ textAlign: 'center' });
			const isRightAligned = editor.isActive({ textAlign: 'right' });

			editorState = {
				...editorState,
				textAlignLeft: isLeftAligned,
				textAlignCenter: isCenterAligned,
				textAlignRight: isRightAligned
			};

		} catch (error) {
			console.error('정렬 상태 확인 중 오류:', error);
		}
	}

	function removeFormat(): void {
		if (!editor) return;

		try {
			// 기존 선택 영역 저장
			const { from, to } = editor.state.selection;

			// 서식 제거 명령 실행
			editor.chain()
				.focus()
				.unsetAllMarks()
				.clearNodes()
				.setTextAlign('left')
				.run();

			// 선택 영역 복원 (필요한 경우)
			if (from !== to) {
				editor.commands.setTextSelection({ from, to });
			}

			// 상태 업데이트
			editorState = {
				...editorState,
				bold: false,
				italic: false,
				underline: false,
				strike: false,
				textStyle: false,
				highlight: false,
				link: false,
				textAlignLeft: true,
				textAlignCenter: false,
				textAlignRight: false,
				heading3: false
			};

			// 정렬 상태 확인은 지연시켜 실행
			setTimeout(() => {
				if (editor) {
					try {
						checkAlignmentState();
						updateEditorState();
					} catch (error) {
						console.warn('서식 제거 후 상태 업데이트 중 오류:', error);
					}
				}
			}, 50);

		} catch (error) {
			console.error('서식 제거 중 오류:', error);
			// 오류 발생 시에도 에디터 상태를 안전하게 초기화
			try {
				if (editor) {
					updateEditorState();
				}
			} catch (e) {
				console.warn('에디터 상태 복구 중 오류:', e);
			}
		}
	}

	function setLink(): void {
		if (!editor) return;

		const selection = editor.state.selection;
		const hasLink = editor.isActive('link');

		if (selection.empty && !hasLink) {
			return;
		}

		if (!bubbleMenuElement) return;

		const bubbleRect = bubbleMenuElement.getBoundingClientRect();
		linkInputPosition = {
			x: bubbleRect.left,
			y: bubbleRect.bottom + 90  // 90px 아래로 위치 변경
		};

		// 화면 우측 경계 확인 및 조정
		const viewportWidth = window.innerWidth;
		const linkInputWidth = 300; // 대략적인 링크 입력 너비
		if (bubbleRect.left + linkInputWidth > viewportWidth - 20) {
			linkInputPosition.x = Math.max(20, viewportWidth - linkInputWidth - 20);
		}

		const previousUrl = editor.getAttributes('link').href || '';
		linkInputValue = previousUrl;

		showLinkInput = true;
		showColorPicker = false;
		showHighlightPicker = false;
		showAlignmentOptions = false;

		setTimeout(() => {
			const linkInput = document.getElementById('link-input');
			if (linkInput) linkInput.focus();
		}, 10);
	}

	function applyLink(): void {
		if (!editor) return;

		const { from, to } = editor.state.selection;
		if (from === to) {
			editor
				.chain()
				.focus()
				.insertContent(`<a href="${linkInputValue}" target="_blank">${linkInputValue}</a>`)
				.run();
		} else {
			editor.chain().focus().unsetLink().setLink({ href: linkInputValue, target: '_blank' }).run();
		}

		showLinkInput = false;
		updateEditorState();
	}

	function handleLinkInputKeydown(event: KeyboardEvent): void {
		if (event.key === 'Enter') {
			event.preventDefault();
			applyLink();
		} else if (event.key === 'Escape') {
			event.preventDefault();
			cancelLinkInput();
		}
	}

	function cancelLinkInput(): void {
		if (!editor) return;

		// 링크가 있는지 확인하고 취소 시 링크 제거
		const hasLink = editor.isActive('link');
		if (hasLink) {
			editor.chain().focus().unsetLink().run();
			updateEditorState();
		}

		showLinkInput = false;
		linkInputValue = '';
	}

	function closeAllDropdowns(): void {
		showColorPicker = false;
		showHighlightPicker = false;
		showAlignmentOptions = false;

		const lineMenu = document.getElementById('line-menu-popup');
		if (lineMenu) {
			lineMenu.remove();
			isLineMenuOpen = false;
		}

		if (editor) {
			editor.view.dispatch(editor.state.tr.setMeta('toggleLineHighlight', null));
		}
	}

	function closeLineMenu(e: MouseEvent): void {
		if (!e.target) return;

		const target = e.target as HTMLElement;
		const isLineIconClick = target.closest('.line-icon') !== null;
		const isLineMenuClick = target.closest('#line-menu-popup') !== null;

		if (!isLineIconClick && !isLineMenuClick) {
			const lineMenu = document.getElementById('line-menu-popup');
			if (lineMenu) {
				lineMenu.remove();
				isLineMenuOpen = false;

				setTimeout(() => {
					forceBubbleMenuDisplay();
				}, 50);
			}
		}
	}

	function handleTitleChange(e: CustomEvent<string>): void {
		dispatch('titleChange', e.detail);
	}

	function openSidebar(): void {
		showSidebar = true;
	}

	function closeSidebar(): void {
		showSidebar = false;
	}

	function setupCollaboration(): ExtendedHocuspocusProvider {
		const documentName = `note:${noteId}`;
		const currentUser = get(user);

		const token = localStorage.getItem('token') || '';

		const providerInstance = new HocuspocusProvider({
			url: window.location.hostname === 'localhost'
				? 'ws://localhost:8444'
				: 'wss://hocuspocus.conting.ai/ws',
			name: documentName,
			token: token,
			connect: true,
			onAuthenticated: () => {
				console.log('Collaboration server authenticated successfully');
			},
			onSynced: () => {
				console.log('Document synchronized successfully');
				if (!initialSyncComplete) {
					initialSyncComplete = true;
					console.log('Initial sync completed');
				} else {
					// 초기 동기화 이후의 동기화 처리 (로컬 변경 내용이 덮어씌워지지 않도록)
					console.log('Resynced document, preserving local changes');
					if (localContentUpdate && editor) {
						// 중요한 로컬 업데이트가 있는 경우에만 적용
						saveDocumentContent();
					}
				}
			},
			onClose: () => {
				console.error('Connection closed, will attempt to reconnect');
				setTimeout(() => {
					if (providerInstance) {
						providerInstance.connect();
					}
				}, 3000);
			},
			onMessage: (message) => {
				// 메시지 로깅 (필요시)
			}
		});

		// 오류 이벤트 처리 리스너 추가 - 명명된 함수로 변경
		providerErrorListener = (error: Error | unknown) => {
			console.error('Collaboration error:', error);
			// 추가적인 오류 처리가 필요하면 여기에 구현
		};
		providerInstance.on('error', providerErrorListener);

		// 웹소켓 에러 이벤트 리스너 추가 - 명명된 함수로 변경
		if ('websocket' in providerInstance) {
			const ws = (providerInstance as any).websocket;
			if (ws) {
				wsErrorListener = (error: Event) => {
					console.error('Raw WebSocket error event:', error);
				};
				ws.addEventListener('error', wsErrorListener);
			}
		}

		startWebsocketCheck(providerInstance);

		const yActiveUsers = providerInstance.document.getMap('activeUsers');
		// 명명된 함수로 변경하여 나중에 해제할 수 있도록 함
		yActiveUsersObserver = () => {
			activeUsers = Array.from(yActiveUsers.values()) as ActiveUser[];
		};
		yActiveUsers.observe(yActiveUsersObserver);

		return providerInstance;
	}

	function startWebsocketCheck(providerInstance: ExtendedHocuspocusProvider): void {
		if (websocketCheckInterval) {
			clearInterval(websocketCheckInterval);
		}

		websocketCheckInterval = setInterval(() => {
			if ('websocket' in providerInstance) {
				const ws = (providerInstance as any).websocket;
				if (ws) {
					const states = ['CONNECTING', 'OPEN', 'CLOSING', 'CLOSED'];
					console.log('WebSocket status:', states[ws.readyState]);

					if (ws.readyState === WebSocket.CLOSED) {
						console.log('WebSocket is closed. Attempting to reconnect...');
						providerInstance.connect();
					}
				}
			}
		}, 10000);
	}

	function stopWebsocketCheck(): void {
		if (websocketCheckInterval) {
			clearInterval(websocketCheckInterval);
			websocketCheckInterval = null;
		}
	}

	const lineMenuExtension = Extension.create({
		name: 'lineMenu',
		addProseMirrorPlugins() {
			const extensionThis = this;
			return [
				new Plugin({
					key: new PluginKey('lineMenu'),
					state: {
						init() {
							return { highlightedPos: null };
						},
						apply(tr, value) {
							const highlight = tr.getMeta('toggleLineHighlight');
							if (highlight !== undefined) {
								return { highlightedPos: highlight };
							}
							return value;
						}
					},
					props: {
						decorations(state) {
							const { doc } = state;
							const pluginState = this.getState(state);
							const highlightedPos = pluginState ? pluginState.highlightedPos : null;
							const decorations: any[] = [];

							doc.descendants((node, pos) => {
								if (node.isBlock && !node.isText) {
									if (node.type.name === 'taskItem') {
										return true;
									}

									if (node.type.name === 'listItem') {
										return true;
									}

									if (node.type.name === 'bulletList' || node.type.name === 'orderedList') {
										return true;
									}

									if (node.type.name === 'taskList' || node.type.name === 'blockquote') {
										return true;
									}

									// node를 unknown으로 먼저 변환 후 ExtendedNode로 변환
									const extNode = node as unknown as ExtendedNode;
									if (extNode.parent && (
										extNode.parent.type?.name === 'bulletList' ||
										extNode.parent.type?.name === 'orderedList' ||
										extNode.parent.type?.name === 'taskList'
									)) {
										return true;
									}

									const classes = ['line-block'];
									if (highlightedPos === pos) {
										classes.push('line-highlight');
									}
									const blockDeco = Decoration.node(pos, pos + node.nodeSize, {
										class: classes.join(' '),
										'data-pos': pos.toString()
									});
									decorations.push(blockDeco);

									const lineIcon = document.createElement('div');
									lineIcon.className = 'line-icon';
									lineIcon.setAttribute('data-pos', pos.toString());
									lineIcon.innerHTML = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg"><circle cx="12" cy="12" r="1" fill="currentColor"/><circle cx="12" cy="6" r="1" fill="currentColor"/><circle cx="12" cy="18" r="1" fill="currentColor"/></svg>';

									if (node.type.name === 'heading' && node.attrs.level === 1) {
										lineIcon.classList.add('heading1-line-icon');
									}

									if (node.type.name === 'heading' && node.attrs.level === 2) {
										lineIcon.classList.add('heading2-line-icon');
									}

									if (node.type.name === 'heading' && node.attrs.level === 3) {
										lineIcon.classList.add('heading3-line-icon');
									}

									if (node.type.name === 'codeBlock') {
										lineIcon.classList.add('codeBlock-line-icon');
									}

									lineIcon.addEventListener('click', (e) => {
										e.preventDefault();
										e.stopPropagation();

										try {
											const editorInstance = extensionThis.editor || editor;
											if (!editorInstance) return;

											if (document.activeElement instanceof HTMLElement) {
												document.activeElement.blur();
											}

											const existingMenu = document.getElementById('line-menu-popup');
											if (existingMenu) {
												existingMenu.remove();
												isLineMenuOpen = false;
											}

											if (isLineMenuOpen && editorInstance.state.selection instanceof NodeSelection &&
												editorInstance.state.selection.from === pos) {
												isLineMenuOpen = false;
												return;
											}

											isLineMenuOpen = true;

											const newHighlightedPos = pos;
											const transaction = editorInstance.state.tr
												.setSelection(NodeSelection.create(editorInstance.state.doc, pos))
												.setMeta('toggleLineHighlight', newHighlightedPos);
											editorInstance.view.dispatch(transaction);

											showLineMenu(
												e.clientX,
												e.clientY,
												editorInstance,
												node,
												pos,
												() => {
													isLineMenuOpen = false;
													setTimeout(() => {
														forceBubbleMenuDisplay();
													}, 50);
												}
											);

											// 모바일에서 키보드가 나타나지 않도록 에디터 포커스 제거
											if (window.innerWidth <= 768) {
												editorInstance.commands.blur();
											}
										} catch (error) {
											console.error('라인 메뉴 표시 중 오류:', error);
										}
									});

									const decorationWidget = Decoration.widget(pos, lineIcon, {
										side: -1,
										key: `line-menu-${pos}`,
									});
									decorations.push(decorationWidget);
								}
								return true;
							});
							return DecorationSet.create(doc, decorations);
						}
					},
				}),
			];
		},
	});

	// 외부에서의 내용 변경 여부를 추적하는 플래그
	let isExternalContentChange = false;

	function initEditor(content: any, provider: ExtendedHocuspocusProvider): Editor {
		const currentUser = get(user);
		const getRandomColor = (): string => {
			const colors = [
				'#f44336', '#e91e63', '#9c27b0', '#673ab7', '#3f51b5',
				'#2196f3', '#03a9f4', '#00bcd4', '#009688', '#4caf50',
				'#8bc34a', '#cddc39', '#ffc107', '#ff9800', '#ff5722'
			];
			return colors[Math.floor(Math.random() * colors.length)];
		};
		const sessionColor = getRandomColor();

		// Y.js 문서에 초기 내용 적용 (이미 적용되어 있는 경우 건너뛰기)
		if (content && typeof content === 'object' && !Array.isArray(content)) {
			// content가 Y.js 업데이트인 경우 적용
			try {
				const updateArray = new Uint8Array(Object.values(content));
				Y.applyUpdate(provider.document, updateArray);
				console.log('Applied initial Y.js update from content object');
			} catch (error) {
				console.error('Failed to apply Y.js update:', error);
			}
		}

		if (!editorElement) return null as unknown as Editor;

		// 커스텀 placeholder 확장 생성
		const placeholderExtension = Extension.create({
			name: 'customPlaceholder',

			addProseMirrorPlugins() {
				return [
					new Plugin({
						props: {
							decorations: (state) => {
								const { doc, selection } = state;
								const decorations: any[] = [];
								const { $head } = selection;

								// $head가 유효한지 확인
								if (!$head) return null;

								// 현재 커서가 있는 노드만 처리
								const currentNode = $head.parent;
								const currentPos = $head.pos - $head.parentOffset;

								// 현재 노드가 비어있는 텍스트 블록인 경우에만 placeholder 표시
								if (currentNode && currentNode.type.isTextblock && currentNode.content.size === 0) {
									const placeholder = document.createElement('span');
									placeholder.className = 'placeholder-text';
									placeholder.textContent = '메모할 내용을 입력하세요...';

									const decoration = Decoration.widget(currentPos, placeholder, {
										key: 'placeholder',
										side: 1 // 커서 오른쪽에 배치
									});

									decorations.push(decoration);
								}

								return DecorationSet.create(doc, decorations);
							}
						}
					})
				];
			}
		});

		const editorInstance = new Editor({
			element: editorElement,
			extensions: [
				...getExtensions({
					bubbleMenuElement: bubbleMenuElement as HTMLElement,
					adjustBubbleMenuPosition
				}),
				Collaboration.configure({
					document: provider.document
				}),
				CollaborationCursor.configure({
					provider,
					user: {
						name: currentUser?.name || 'Anonymous',
						color: sessionColor
					}
				}),
				lineMenuExtension,
				placeholderExtension,
			],
			content: '',  // 초기 콘텐츠를 빈 값으로 설정 (Y.js가 관리)
			autofocus: true,
			editorProps: {
				attributes: {
					class: 'ProseMirrorNote',
				},
			},
			onSelectionUpdate({ editor }) {
				setTimeout(() => {
					updateEditorState();
				}, 0);
			},
			onUpdate({ editor, transaction }) {
				// 외부 변경인 경우 처리하지 않음
				if (isExternalContentChange) {
					isExternalContentChange = false;
					return;
				}

				// 에디터 내용이 변경될 때마다 호출됨
				localContentUpdate = editor.getHTML();

				// Debounce를 적용하여 변경 사항 저장
				if (saveTimeout) {
					clearTimeout(saveTimeout);
				}

				saveTimeout = setTimeout(() => {
					saveDocumentContent();
				}, 1000);  // 1초 디바운스로 변경 (더 빠른 저장)

				dispatch('change', editor.getHTML());
			}
		});

		return editorInstance;
	}

	// 문서 저장 함수 개선 - DB와 파일 시스템 모두에 저장하도록 합니다
	function saveDocumentContent() {
		if (isSaving || !editor) return;

		try {
			isSaving = true;
			let content = '';

			// 안전하게 HTML 콘텐츠 가져오기
			try {
				content = editor.getHTML();
				if (!content) {
					console.warn('에디터 콘텐츠가 비어있습니다');
					content = '<p></p>'; // 최소한의 유효한 HTML
				}
			} catch (e) {
				console.error('에디터 콘텐츠 가져오기 오류:', e);
				content = '<p></p>'; // 오류 시 기본 콘텐츠
				isSaving = false;
				return; // 심각한 오류 시 저장 중단
			}

			// Y.js 문서의 현재 상태를 바이너리 업데이트로 가져오기
			let update: Uint8Array;
			try {
				if (provider && provider.document) {
					update = Y.encodeStateAsUpdate(provider.document);
				} else {
					console.warn('provider가 사용불가 - 저장 중단');
					isSaving = false;
					return;
				}
			} catch (e) {
				console.error('Y.js 업데이트 가져오기 오류:', e);
				isSaving = false;
				return; // 심각한 오류 시 저장 중단
			}

			console.log('Saving document content', {
				contentLength: content.length,
				updateSize: update.length,
				fileId: getFileId()
			});

			// 실제 저장 로직 구현
			if (selectedFile && selectedFile.id) {
				let dbUpdateSuccess = false;
				let fileUpdateSuccess = false;
				let saveError: SaveError | null = null;
				let retryCount = 0;
				const MAX_RETRIES = 2; // 최대 재시도 횟수

				// 로컬 스토리지에 백업 저장 - 복구용
				try {
					localStorage.setItem(`note_content_backup:${selectedFile.id}`, content);
					localStorage.setItem(`note_timestamp_backup:${selectedFile.id}`, new Date().toISOString());
				} catch (e) {
					console.warn('로컬 스토리지 백업 저장 실패:', e);
				}

				// 파일 시스템에 저장하는 함수 - 단순화된 버전
				const saveToFileSystem = async (): Promise<boolean> => {
					const methods = [
						// 방법 1: 파일 내용 직접 업데이트 API
						async () => {
							console.log('방법 1: 파일 내용 직접 업데이트 시도');
							const response = await fetch(`${WEBUI_API_BASE_URL}/rooibos/mycompanies/files/${selectedFile.id}/content/update`, {
								method: 'POST',
								headers: {
									'Content-Type': 'text/html; charset=utf-8',
									'Authorization': `Bearer ${localStorage.getItem('token') || ''}`
								},
								body: content
							});
							return response.ok;
						},
						
						// 방법 2: FormData를 사용한 파일 업데이트
						async () => {
							console.log('방법 2: FormData를 사용한 파일 업데이트 시도');
							const fileName = `${selectedFile.id}.html`;
							const blob = new Blob([content], { type: 'text/html; charset=utf-8' });
							const file = new File([blob], fileName, { type: 'text/html; charset=utf-8' });
							
							const formData = new FormData();
							formData.append('file', file);
							formData.append('update_only', 'true');
							formData.append('file_id', selectedFile.id);
							
							const response = await fetch(`${WEBUI_API_BASE_URL}/rooibos/mycompanies/files/update_content`, {
								method: 'POST',
								headers: {
									'Authorization': `Bearer ${localStorage.getItem('token') || ''}`
								},
								body: formData
							});
							return response.ok;
						},
						
						// 방법 3: 파일 생성 API 사용
						async () => {
							console.log('방법 3: 파일 생성 API를 사용한 저장 시도');
							const fileName = `${selectedFile.id}.html`;
							const blob = new Blob([content], { type: 'text/html; charset=utf-8' });
							const file = new File([blob], fileName, { type: 'text/html; charset=utf-8' });
							
							const formData = new FormData();
							formData.append('file', file);
							formData.append('replace', 'true');
							formData.append('file_id', selectedFile.id);
							
							const response = await fetch(`${WEBUI_API_BASE_URL}/rooibos/mycompanies/files`, {
								method: 'POST',
								headers: {
									'Authorization': `Bearer ${localStorage.getItem('token') || ''}`
								},
								body: formData
							});
							return response.ok;
						}
					];
					
					// 각 방법을 순차적으로 시도
					for (const method of methods) {
						try {
							const success = await method();
							if (success) {
								return true;
							}
							console.warn(`저장 방법 실패, 다음 방법 시도 중...`);
						} catch (error) {
							console.error('저장 시도 중 오류:', error);
						}
					}
					
					// 모든 방법이 실패한 경우
					console.error('모든 저장 방법 실패');
					return false;
				};

				// 파일 내용이 제대로 저장되었는지 확인하는 함수
				const verifyFileContent = async (): Promise<boolean> => {
					try {
						console.log('파일 내용 확인 중...');
						const fileResponse = await fetch(`${WEBUI_API_BASE_URL}/rooibos/mycompanies/files/${selectedFile.id}/content`, {
							method: 'GET',
							headers: {
								'Authorization': `Bearer ${localStorage.getItem('token') || ''}`
							}
						});

						if (fileResponse.ok) {
							const fileContent = await fileResponse.text();
							console.log('파일 내용 확인 결과 - 길이:', fileContent.length);

							// 내용이 다른 경우에만 경고 출력
							if (fileContent.trim() !== content.trim()) {
								console.warn('파일 내용이 데이터베이스 내용과 다릅니다');
								return false;
							}
							console.log('파일 내용이 데이터베이스 내용과 일치합니다');
							return true;
						}
						console.warn('파일 내용 확인 실패:', fileResponse.status);
						return false;
					} catch (error) {
						console.error('파일 내용 확인 중 오류:', error);
						return false;
					}
				};

				// DB 저장과 파일 시스템 저장을 병렬로 실행하여 성능 향상
				Promise.all([
					// 1. DB 저장
					fetch(`${WEBUI_API_BASE_URL}/rooibos/mycompanies/files/${selectedFile.id}/data/content/update`, {
						method: 'POST',
						headers: {
							'Content-Type': 'application/json',
							'Authorization': `Bearer ${localStorage.getItem('token') || ''}`
						},
						body: JSON.stringify({
							content: content
						})
					})
					.then(response => {
						if (response.ok) {
							dbUpdateSuccess = true;
							return response.json();
						}
						console.error('데이터베이스 콘텐츠 업데이트 실패:', response.statusText);
						throw new Error('데이터베이스 콘텐츠 업데이트 실패');
					}),
					
					// 2. 파일 시스템 저장
					saveToFileSystem().then(success => {
						fileUpdateSuccess = success;
						if (!success) {
							// 첫 시도 실패 시 재시도
							return new Promise<boolean>(resolve => {
								setTimeout(async () => {
									const retrySuccess = await saveToFileSystem();
									fileUpdateSuccess = retrySuccess;
									resolve(retrySuccess);
								}, 500);
							});
						}
						return success;
					})
				])
				.then(async ([dbResult, fileResult]) => {
					// 3. 저장 결과 처리
					console.log('저장 결과:', {
						dbSuccess: dbUpdateSuccess, 
						fileSuccess: fileUpdateSuccess
					});
					
					// 저장 성공 후 파일 내용 확인 (필요한 경우)
					if (fileUpdateSuccess) {
						const contentMatch = await verifyFileContent();
						if (!contentMatch) {
							console.warn('파일 저장은 성공했지만 내용이 일치하지 않습니다.');
							// 불일치 시 재시도는 하지 않음 - 이미 저장은 성공했기 때문
						}
					}
					
					// 3. Y.js 업데이트 저장 (로컬 스토리지)
					if (selectedFile.id) {
						try {
							localStorage.setItem(`note_updates:${selectedFile.id}`, JSON.stringify(Array.from(update)));
							localStorage.setItem(`note_content:${selectedFile.id}`, content);
							localStorage.setItem(`note_timestamp:${selectedFile.id}`, new Date().toISOString());
						} catch (e) {
							console.warn('로컬 스토리지 업데이트 저장 실패:', e);
						}
					}
					
					// 4. 저장 결과 로깅 및 이벤트 디스패치
					try {
						dispatch('save', {
							content: content,
							update: Array.from(update),
							fileId: selectedFile.id,
							success: dbUpdateSuccess && fileUpdateSuccess,
							error: saveError
						});
					} catch (e) {
						console.warn('저장 이벤트 디스패치 오류:', e);
					}
				})
				.catch(err => {
					saveError = {
						message: err instanceof Error ? err.message : String(err)
					};
					console.error('저장 프로세스 오류:', err);
					if (!dbUpdateSuccess) {
						console.warn('노트 저장 실패 - 사용자에게 알림 없음');
					}
				})
				.finally(() => {
					isSaving = false;
				});
			} else {
				console.warn('선택된 파일 없음, 콘텐츠 저장 불가');
				isSaving = false;
			}
		} catch (error) {
			console.error('saveDocumentContent 실행 중 예상치 못한 오류:', error);
			isSaving = false;
		}
	}

	// 이전에 저장된 문서 상태를 복구하는 함수
	function recoverSavedContent() {
		if (!selectedFile || !selectedFile.id || !editor) return false;

		try {
			// 1. 로컬 스토리지에서 저장된 업데이트 확인
			const savedUpdates = localStorage.getItem(`note_updates:${selectedFile.id}`);
			const savedContent = localStorage.getItem(`note_content:${selectedFile.id}`);
			const savedTimestamp = localStorage.getItem(`note_timestamp:${selectedFile.id}`);

			if (savedContent && savedTimestamp) {
				const lastSaved = new Date(savedTimestamp);
				const now = new Date();
				// 24시간 이내에 저장된 데이터만 복구 시도
				if (now.getTime() - lastSaved.getTime() < 24 * 60 * 60 * 1000) {
					console.log('Found recent saved content, attempting to recover');

					if (savedUpdates) {
						try {
							// Y.js 업데이트를 적용하여 복구
							const updates = JSON.parse(savedUpdates);
							const updateArray = new Uint8Array(updates);

							if (provider) {
								Y.applyUpdate(provider.document, updateArray);
								console.log('Applied Y.js updates from localStorage');
								return true;
							}
						} catch (e) {
							console.warn('Failed to apply Y.js updates from localStorage:', e);
						}
					}

					// Y.js 업데이트 적용 실패 시 HTML 콘텐츠로 복구 시도
					if (savedContent && editor) {
						editor.commands.setContent(savedContent);
						console.log('Recovered content from localStorage');
						return true;
					}
				} else {
					console.log('Saved content is too old, not recovering');
					// 오래된 데이터 정리
					localStorage.removeItem(`note_updates:${selectedFile.id}`);
					localStorage.removeItem(`note_content:${selectedFile.id}`);
					localStorage.removeItem(`note_timestamp:${selectedFile.id}`);
				}
			}
		} catch (e) {
			console.warn('Error recovering saved content:', e);
		}

		return false;
	}

	// 백엔드에서 최신 콘텐츠 가져오기
	async function fetchLatestContent() {
		if (!selectedFile || !selectedFile.id) return false;

		try {
			console.log('Starting content fetch for file:', selectedFile.id, 'with name:', selectedFile.meta?.name);

			// 0. 페이지가 처음 로드될 때 직접 상태 확인
			console.log('Current editor state:', editor ? 'editor exists' : 'no editor',
				'Current content length:', editor ? editor.getHTML().length : 0);

			// 1. 먼저 데이터베이스 내용 API 직접 시도 (가장 신뢰할 수 있는 소스부터 시작)
			try {
				console.log('Attempting to fetch from data/content endpoint first');
				const dataResponse = await fetch(`${WEBUI_API_BASE_URL}/rooibos/mycompanies/files/${selectedFile.id}/data/content`, {
					method: 'GET',
					headers: {
						'Authorization': `Bearer ${localStorage.getItem('token') || ''}`
					}
				});

				if (dataResponse.ok) {
					const jsonData = await dataResponse.json();
					console.log('Data content response successful, content length:', jsonData.content ? jsonData.content.length : 0);

					if (jsonData && jsonData.content && editor) {
						// HTML 내용인지 확인
						const content = jsonData.content;
						if (content.trim().startsWith('<') && content.trim().endsWith('>')) {
							console.log('Setting HTML content from database');
							editor.commands.setContent(content);
						} else {
							// 일반 텍스트로 설정
							console.log('Setting text content from database as paragraph');
							editor.commands.setContent(`<p>${content}</p>`);
						}

						// 로컬 스토리지 업데이트
						localStorage.setItem(`note_content:${selectedFile.id}`, content);
						localStorage.setItem(`note_timestamp:${selectedFile.id}`, new Date().toISOString());
						console.log('Content has been set to editor from database');

						return true;
					}
				} else {
					console.warn('Could not load from data/content endpoint:', dataResponse.status, dataResponse.statusText);
				}
			} catch (e) {
				console.warn('Error loading from data/content endpoint:', e);
			}

			// 2. 파일 시스템에서 가져오기 시도
			try {
				// 파일 내용을 직접 불러오는 API 호출
				console.log('Attempting to fetch from file content endpoint');

				const fileResponse = await fetch(`${WEBUI_API_BASE_URL}/rooibos/mycompanies/files/${selectedFile.id}/content`, {
					method: 'GET',
					headers: {
						'Authorization': `Bearer ${localStorage.getItem('token') || ''}`
					}
				});

				if (fileResponse.ok) {
					console.log('File content response received:', fileResponse.status, fileResponse.statusText);
					// 응답 형식에 따라 처리 방법 다르게 적용
					const contentType = fileResponse.headers.get('content-type');
					console.log('Content-Type:', contentType);

					// 텍스트 응답으로 처리 시도
					try {
						let text = await fileResponse.text();
						console.log('Received content from file system, length:', text.length);

						// 공백 제거 및 빈 파일 체크
						if (!text || text.trim().length === 0) {
							console.warn('Empty content received from file system');
							return false;
						}

						if (editor) {
							// HTML 내용인지 확인
							if (text.trim().startsWith('<') && text.trim().endsWith('>')) {
								console.log('Setting HTML content from file system');
								editor.commands.setContent(text);
							} else {
								// 일반 텍스트로 설정 (줄바꿈 처리)
								text = text.replace(/\r?\n/g, '<br/>');
								console.log('Setting text content from file system with line breaks');
								editor.commands.setContent(`<p>${text}</p>`);
							}

							// 로컬 스토리지 업데이트
							localStorage.setItem(`note_content:${selectedFile.id}`, text);
							localStorage.setItem(`note_timestamp:${selectedFile.id}`, new Date().toISOString());
							console.log('Content has been set to editor from file system');

							return true;
						}
					} catch (e) {
						console.warn('Failed to process file content as text:', e);
					}
				} else {
					console.warn('Could not load from file system:', fileResponse.status, fileResponse.statusText);
				}
			} catch (e) {
				console.warn('Error loading from file system:', e);
			}

			// 3. 최종적으로 전체 데이터 가져오기 시도
			console.log('Attempting to fetch from full file endpoint');
			try {
				const response = await fetch(`${WEBUI_API_BASE_URL}/rooibos/mycompanies/files/${selectedFile.id}`, {
					method: 'GET',
					headers: {
						'Authorization': `Bearer ${localStorage.getItem('token') || ''}`
					}
				});

				if (response.ok) {
					const fileData = await response.json();
					console.log('File full data response received, data content available:',
						fileData && fileData.data && fileData.data.content ? 'yes' : 'no');

					if (fileData && fileData.data && fileData.data.content && editor) {
						// 백엔드에서 가져온 콘텐츠로 에디터 업데이트
						const content = fileData.data.content;
						if (content.trim().startsWith('<') && content.trim().endsWith('>')) {
							editor.commands.setContent(content);
						} else {
							editor.commands.setContent(`<p>${content}</p>`);
						}
						console.log('Content loaded from database full data');

						// 로컬 스토리지 업데이트
						localStorage.setItem(`note_content:${selectedFile.id}`, fileData.data.content);
						localStorage.setItem(`note_timestamp:${selectedFile.id}`, new Date().toISOString());

						return true;
					} else {
						console.warn('File data exists but no content field found');
					}
				} else {
					console.error('Failed to fetch content from full file endpoint:', response.status, response.statusText);
				}
			} catch (e) {
				console.error('Error fetching from full file endpoint:', e);
			}
		} catch (e) {
			console.error('Error in fetchLatestContent:', e);
		}

		// 모든 방법 실패 시 로컬 스토리지의 내용을 사용하려고 시도
		try {
			const savedContent = localStorage.getItem(`note_content:${selectedFile.id}`);
			console.log('Checking localStorage for content, available:', savedContent ? 'yes' : 'no');
			if (savedContent && editor) {
				if (savedContent.trim().startsWith('<') && savedContent.trim().endsWith('>')) {
					editor.commands.setContent(savedContent);
				} else {
					editor.commands.setContent(`<p>${savedContent}</p>`);
				}
				console.log('Content loaded from localStorage');
				return true;
			}
		} catch (e) {
			console.error('Error loading from localStorage:', e);
		}

		console.warn('All content loading methods failed for file:', selectedFile.id);
		return false;
	}

	// 이벤트 리스너 변수 선언
	let beforeUnloadListener: ((e: BeforeUnloadEvent) => void) | null = null;

	onMount(async () => {
		try {
			// ProseMirror 스타일을 ProseMirrorNote에 복제하는 함수
			function cloneProseMirrorStyles() {
				let clonedCSS = '';
				const styleSheets = document.styleSheets;

				for (let i = 0; i < styleSheets.length; i++) {
					try {
						const sheet = styleSheets[i];
						const rules = sheet.cssRules || sheet.rules;
						if (!rules) continue;

						for (let j = 0; j < rules.length; j++) {
							const rule = rules[j];
							if (rule.type === CSSRule.STYLE_RULE) {
								// CSS 규칙을 안전하게 변환
								const cssRule = rule as CSSStyleRule;
								if (cssRule.selectorText && cssRule.selectorText.includes('.ProseMirror')) {
									const newSelector = cssRule.selectorText.replace(/\.ProseMirror/g, '.ProseMirrorNote');
									clonedCSS += `${newSelector} { ${cssRule.style?.cssText || ''} }\n`;
								}
							}
						}
					} catch (e) {
						console.log("스타일 복제 중 오류 무시:", e instanceof Error ? e.message : String(e));
					}
				}

				if (clonedCSS) {
					// 이전에 생성한 스타일 요소가 있다면 제거
					if (styleEl) {
						styleEl.remove();
					}
					styleEl = document.createElement('style');
					styleEl.textContent = clonedCSS;
					document.head.appendChild(styleEl);
				}
			}

			// 커스텀 플레이스홀더 추가 함수
			function addCustomPlaceholder() {
				const editorEl = document.querySelector('.ProseMirrorNote');
				if (!editorEl) return;

				// 에디터 내용이 비어있는지 확인하는 함수
				const isEditorEmpty = () => {
					const textContent = editorEl.textContent || '';
					return textContent.trim() === '';
				};

				// 초기 상태 확인 및 placeholder 처리
				if (isEditorEmpty()) {
					const para = document.createElement('p');
					para.classList.add('editor-placeholder');
					para.textContent = '메모할 내용을 입력하세요...';
					editorEl.appendChild(para);

					// 에디터에 포커스가 갈 때 placeholder 제거
					editorEl.addEventListener('focus', function() {
						const placeholder = editorEl.querySelector('.editor-placeholder');
						if (placeholder) {
							placeholder.remove();
						}
					}, true);

					// 키 입력이 시작될 때 placeholder 제거
					editorEl.addEventListener('keydown', function() {
						const placeholder = editorEl.querySelector('.editor-placeholder');
						if (placeholder) {
							placeholder.remove();
						}
					}, { once: true });
				}

				// 다음 렌더링 사이클에서 에디터가 비어있는지 다시 확인
				setTimeout(() => {
					if (isEditorEmpty()) {
						const existingPlaceholder = editorEl.querySelector('.editor-placeholder');
						if (!existingPlaceholder) {
							const para = document.createElement('p');
							para.classList.add('editor-placeholder');
							para.textContent = '내용을 입력하세요...';
							editorEl.appendChild(para);
						}
					}
				}, 100);
			}

			// 이벤트 리스너 추가
			beforeUnloadListener = () => {
				// 페이지 이탈 시 저장 중인 데이터가 있으면 즉시 저장
				if (saveTimeout) {
					clearTimeout(saveTimeout);
					saveDocumentContent();
				}
			};

			window.addEventListener('beforeunload', beforeUnloadListener);

			provider = setupCollaboration();

			let storedUpdate = initialContent;
			let shouldApplyHtmlContent = false;

			// 초기 콘텐츠 처리 로직 개선
			if (storedUpdate && typeof storedUpdate === 'string') {
				if (storedUpdate.trim().startsWith('<') && storedUpdate.trim().endsWith('>')) {
					console.log('HTML content detected, will apply after editor initialization');
					shouldApplyHtmlContent = true;
				} else {
					try {
						storedUpdate = JSON.parse(storedUpdate);
						console.log('Parsed content as JSON');
					} catch (e) {
						console.log('Content parsing error (not JSON):', e);
						shouldApplyHtmlContent = true;
					}
				}
			}

			// Y.js 문서에 초기 업데이트 적용 (객체인 경우)
			if (storedUpdate && typeof storedUpdate === 'object' && !Array.isArray(storedUpdate)) {
				try {
					const updateArray = new Uint8Array(Object.values(storedUpdate));
					Y.applyUpdate(provider.document, updateArray);
					console.log('Applied initial Y.js update to document');
				} catch (error) {
					console.error('Failed to apply initial update:', error);
				}
			}

			editor = initEditor(storedUpdate, provider);

			// 에디터가 생성된 후에 스타일 복제 실행
			setTimeout(cloneProseMirrorStyles, 100);

			// 에디터 초기화 후 플레이스홀더 추가
			setTimeout(addCustomPlaceholder, 200);

			// 내용이 로드된 후 콘텐츠 복구 시도 (우선순위: Y.js 업데이트 > 로컬 스토리지 > 백엔드 API)
			if (shouldApplyHtmlContent && typeof storedUpdate === 'string') {
				const yXmlFragment = provider.document.getXmlFragment('prosemirror');
				if (yXmlFragment.length === 0) {
					console.log('Applying HTML content after provider sync');

					// 에디터가 준비되면 HTML 콘텐츠 설정
					const applyHtmlContent = async () => {
						if (editor && initialSyncComplete) {
							console.log('Setting HTML content after sync');

							// 1. 먼저 로컬 저장소에서 복구 시도
							const recovered = recoverSavedContent();

							// 2. 로컬 저장소 복구 실패 시 백엔드에서 최신 내용 가져오기 시도
							if (!recovered) {
								console.log('Attempting to fetch content from backend');
								const fetched = await fetchLatestContent();

								// 3. 백엔드 가져오기 실패 시 초기 내용 사용
								if (!fetched && storedUpdate) {
									console.log('Using initial content as fallback');
									editor.commands.setContent(storedUpdate);
								}
							}

							setTimeout(addCustomPlaceholder, 200);

							// 초기 내용 설정 후 저장 요청
							setTimeout(() => {
								saveDocumentContent();
							}, 500);
						}
					};

					// provider synced 이벤트에 대한 명명된 함수 정의
					providerSyncedListener = async () => {
						if (!initialSyncComplete) {
							initialSyncComplete = true;
							await applyHtmlContent();
						}
					};

					// 초기 동기화 완료 이벤트에 콘텐츠 설정 로직 연결
					if (initialSyncComplete) {
						await applyHtmlContent();
					} else {
						provider.on('synced', providerSyncedListener);
					}
				}
			} else {
				// storedUpdate가 없거나 JSON인 경우 직접 콘텐츠를 가져와봄
				setTimeout(async () => {
					if (editor) {
						// 백엔드에서 내용 가져오기 시도
						const fetched = await fetchLatestContent();
						if (fetched) {
							console.log('Content loaded from backend during initialization');
						}
					}
				}, 500);
			}

			console.log('Editor 생성 완료:', editor);
			console.log('Editor 명령어:', editor?.commands);

			document.addEventListener('click', closeAllDropdowns);
			window.addEventListener('resize', adjustBubbleMenuPosition);
			window.addEventListener('mousemove', onMouseMove);

			document.addEventListener('click', closeLineMenu);

			if (editorElement) {
				const handleEditorClick = (e: MouseEvent) => {
					if (!e.target) return;

					const target = e.target as HTMLElement;
					const isLineIconClick = target.closest('.line-icon') !== null;
					const isLineMenuClick = target.closest('#line-menu-popup') !== null;

					if (window.innerWidth <= 768) {
						document.querySelectorAll('.line-icon.visible').forEach(icon => icon.classList.remove('visible'));

						const lineBlock = target.closest('.line-block');

						if (lineBlock) {
							const blockPos = lineBlock.getAttribute('data-pos');
							const lineIcon = document.querySelector(`.line-icon[data-pos="${blockPos}"]`);
							if (lineIcon) {
								lineIcon.classList.add('visible');
							}
						}
					}

					if (!isLineIconClick && !isLineMenuClick) {
						const lineMenu = document.getElementById('line-menu-popup');
						if (lineMenu) {
							lineMenu.remove();
							isLineMenuOpen = false;
							setTimeout(() => {
								forceBubbleMenuDisplay();
							}, 50);
						}
					}
				};

				editorElement.addEventListener('click', handleEditorClick);

				const preventDefaultContextMenu = (e: Event) => {
					e.preventDefault();
					return false;
				};

				editorElement.addEventListener('contextmenu', preventDefaultContextMenu);

				if (editorElement) {
					editorElement.cleanupListeners = () => {
						editorElement?.removeEventListener('click', handleEditorClick);
						editorElement?.removeEventListener('contextmenu', preventDefaultContextMenu);
					};
				}
			}

			setTimeout(() => {
				updateEditorState();
			}, 100);

			// 내용 로드 후에 커서 위치를 처음으로 설정
			setTimeout(() => {
				if (editor) {
					try {
						// 에디터가 빈 경우 직접 내용 페치 시도
						if (editor.isEmpty) {
							console.log('Editor is empty on mount, trying direct content fetch');
							fetchLatestContent().then(success => {
								if (success) {
									console.log('Successfully loaded content after initial mount');
									// 내용이 로드된 후 저장 처리
									setTimeout(() => {
										saveDocumentContent();
									}, 1000);
								} else {
									console.warn('Failed to load content after initial mount');
								}
							});
						}

						// 커서를 문서 시작 위치로 이동 (사용자 경험 개선)
						editor.commands.focus('start');

						// 에디터 초기화 완료 이벤트 발생
						dispatch('mount');
					} catch (e) {
						console.error('Error setting initial cursor position:', e);
					}
				}
			}, 800);  // 초기화 완료 후 내용 확인
		} catch (error) {
			console.error('에디터 초기화 중 오류:', error);
		}
	});

	onDestroy(() => {
		// beforeunload 이벤트 리스너 제거
		if (beforeUnloadListener) {
			window.removeEventListener('beforeunload', beforeUnloadListener);
		}

		// 페이지 이탈 시 최종 내용 저장
		if (saveTimeout) {
			clearTimeout(saveTimeout);
			saveTimeout = null;

			// 즉시 저장 실행 (isSaving이 false일 때만)
			if (!isSaving) {
				saveDocumentContent();
			}
		}

		if (editor) {
			editor.destroy();
		}

		// provider 및 관련 이벤트 정리
		if (provider) {
			// Y.js activeUsers 옵저버 해제
			if (yActiveUsersObserver) {
				provider.document.getMap('activeUsers').unobserve(yActiveUsersObserver);
			}

			// provider 이벤트 리스너 해제
			if (providerErrorListener) {
				provider.off('error', providerErrorListener);
			}

			if (providerSyncedListener) {
				provider.off('synced', providerSyncedListener);
			}

			// 웹소켓 이벤트 리스너 해제
			if ('websocket' in provider && wsErrorListener) {
				const ws = (provider as any).websocket;
				if (ws) {
					ws.removeEventListener('error', wsErrorListener);
				}
			}

			provider.destroy();
		}

		stopWebsocketCheck();

		document.removeEventListener('click', closeAllDropdowns);
		document.removeEventListener('click', closeLineMenu);
		window.removeEventListener('resize', adjustBubbleMenuPosition);
		window.removeEventListener('mousemove', onMouseMove);

		if (editorElement && editorElement.cleanupListeners) {
			editorElement.cleanupListeners();
		}

		// 스타일 요소 제거
		if (styleEl) {
			styleEl.remove();
		}

		const lineMenu = document.getElementById('line-menu-popup');
		if (lineMenu) {
			lineMenu.remove();
		}
	});

	export function getContent() {
		if (!editor) return '';

		// 저장되지 않은 변경사항이 있다면 저장
		if (saveTimeout) {
			clearTimeout(saveTimeout);
			saveDocumentContent();
		}

		return editor.getHTML();
	}

	export function getTitle() {
		return initialTitle;
	}

	/**
	 * 에디터 콘텐츠를 변경하는 메서드
	 * @param newContent 새로운 내용
	 * @returns 성공 여부
	 */
	export async function setContent(newContent: any): Promise<boolean> {
		if (!editor) return false;

		try {
			// 이전 저장 작업 취소
			if (saveTimeout) {
				clearTimeout(saveTimeout);
				saveTimeout = null;
			}

			// 현재 선택 상태 및 스크롤 위치 저장
			const editorView = editor.view;
			const hadFocus = editorView.hasFocus();
			const scrollPos = editorView.dom.scrollTop;

			// 파일 전환 시에만 내용 교체 (현재 내용과 다른 경우만)
			if (editor.getHTML() !== newContent) {
				// 외부 변경 플래그 설정
				isExternalContentChange = true;

				// 다양한 타입의 콘텐츠 처리
				if (typeof newContent === 'string') {
					// HTML 문자열인 경우
					if (newContent.trim().startsWith('<') && newContent.trim().endsWith('>')) {
						editor.commands.setContent(newContent);
					} else {
						// Y.js 업데이트로 파싱 시도
						try {
							const updateObj = JSON.parse(newContent);
							const updateArray = new Uint8Array(Object.values(updateObj));

							// 기존 Y.doc 초기화
							provider?.document.transact(() => {
								const yXmlFragment = provider?.document.getXmlFragment('prosemirror');
								if (yXmlFragment) {
									yXmlFragment.delete(0, yXmlFragment.length);
								}
							});

							// 새로운 업데이트 적용
							if (provider) {
								Y.applyUpdate(provider.document, updateArray);
							}
						} catch (e) {
							// 파싱 실패하면 그냥 텍스트로 설정
							editor.commands.setContent(newContent);
						}
					}
				} else if (typeof newContent === 'object' && !Array.isArray(newContent)) {
					// Y.js 업데이트 객체인 경우
					try {
						const updateArray = new Uint8Array(Object.values(newContent));

						// 기존 Y.doc 초기화
						provider?.document.transact(() => {
							const yXmlFragment = provider?.document.getXmlFragment('prosemirror');
							if (yXmlFragment) {
								yXmlFragment.delete(0, yXmlFragment.length);
							}
						});

						// 새로운 업데이트 적용
						if (provider) {
							Y.applyUpdate(provider.document, updateArray);
						}
					} catch (e) {
						console.error('Y.js 업데이트 적용 실패:', e);
						return false;
					}
				} else {
					// 지원하지 않는 형식
					console.error('지원하지 않는 콘텐츠 형식:', typeof newContent);
					return false;
				}

				// 스크롤 위치 복원
				setTimeout(() => {
					if (editorView && editorView.dom) {
						editorView.dom.scrollTop = scrollPos;
					}

					// 포커스 복원 (마지막에 실행)
					if (hadFocus) {
						editor?.commands.focus('end');
					}

					// 플래그 재설정
					isExternalContentChange = false;
				}, 10);
			}

			return true;
		} catch (error) {
			console.error('콘텐츠 설정 중 오류 발생:', error);
			isExternalContentChange = false;
			return false;
		}
	}

	/**
	 * 에디터 타이틀을 변경하는 메서드
	 * @param newTitle 새로운 타이틀
	 */
	export function setTitle(newTitle: string): void {
		initialTitle = newTitle;
		dispatch('titleChange', newTitle);
	}

</script>

<CollaboratorsList users={activeUsers} />

<div class="notion-page-container bg-white dark:bg-gray-900">
	<div class="editor-wrapper" bind:this={editorElement}></div>

	<BubbleMenu
		bind:menuElement={bubbleMenuElement}
		{editorState}
		onToggleBold={toggleBold}
		onToggleItalic={toggleItalic}
		onToggleUnderline={toggleUnderline}
		onToggleStrike={toggleStrike}
		onToggleColorPicker={toggleColorPicker}
		onToggleHighlightPicker={toggleHighlightPicker}
		onToggleAlignmentOptions={toggleAlignmentOptions}
		onSetLink={setLink}
		onTranslate={translateSelectedText}
		onRemoveFormat={removeFormat}
		{showColorPicker}
		{showHighlightPicker}
		{showAlignmentOptions}
		{showLinkInput}
		{colorPickerPosition}
		{highlightPickerPosition}
		{alignmentDropdownPosition}
		{linkInputPosition}
		bind:linkInputValue
		{setColor}
		{setHighlight}
		{removeHighlight}
		{setTextAlignLeft}
		{setTextAlignCenter}
		{setTextAlignRight}
		{applyLink}
		{handleLinkInputKeydown}
		cancelLinkInput={cancelLinkInput}
	/>
</div>

{#if showSidebar && false}
	<!-- RightSidebar component is not available or not needed -->
{/if}

<style>
	:global(.line-highlight) {
		background-color: #ffff99;
	}

	:global(.tippy-box[data-theme~='bubble-menu-theme']) {
		background-color: transparent !important;
		box-shadow: none !important;
		transform: translateY(-15px) !important;
		visibility: visible !important;
		display: flex !important;
		z-index: 9999 !important;
	}

	.notion-page-container {
		max-width: 1000px;
		width: 100%;
		margin: 0 auto;
		padding: 0.5rem 0.5rem;
		font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell,
			'Open Sans', 'Helvetica Neue', sans-serif;
		color: #2e2e2e;
	}

	:global(.dark) .notion-page-container {
		color: #e5e7eb; /* gray-200 */
	}

	.editor-wrapper {
		min-height: 500px;
		width: 100%;
		outline: none;
		border: none;
		padding: 0;
		background-color: inherit;
		color: inherit;
		-webkit-touch-callout: none;
		-webkit-user-select: none;
		-khtml-user-select: none;
		-moz-user-select: none;
		-ms-user-select: none;
		user-select: none;
	}

	.editor-wrapper:focus {
		outline: none;
	}

	:global(.tippy-box[data-theme~='bubble-menu-theme'] .tippy-content) {
		padding: 0;
	}

	:global(.tippy-box[data-theme~='bubble-menu-theme'] .tippy-arrow) {
		display: none;
	}

	:global(.custom-link) {
		color: #0366d6;
		text-decoration: underline;
		cursor: pointer;
	}

	:global(.dark) :global(.custom-link) {
		color: #58a6ff;
	}

	:global(.custom-link:hover) {
		text-decoration: none;
	}

	:global(.collaboration-cursor__caret) {
		border-left: 1px solid;
		border-right: 1px solid;
		margin-left: -1px;
		margin-right: -1px;
		pointer-events: none;
		position: relative;
		word-break: normal;
	}

	:global(.collaboration-cursor__label) {
		border-radius: 4px;
		color: #fff;
		font-size: 14px;
		font-style: normal;
		font-weight: 600;
		padding: 0.1rem 0.3rem;
		position: absolute;
		top: -1.8em;
		left: 0;
		user-select: none;
		white-space: nowrap;
		box-shadow: 0 1px 3px rgba(0, 0, 0, 0.2);
		transform: translateY(-2px);
		z-index: 100;
	}

	:global(.ProseMirrorNote) {
		background-color: inherit;
		color: inherit;
		width: 100%;
		padding: 0.25rem;
		min-height: 70vh;
		cursor: text;
		-webkit-touch-callout: none;
		-webkit-user-select: text;
		-khtml-user-select: text;
		-moz-user-select: text;
		-ms-user-select: text;
		user-select: text;
	}

	:global(.dark) :global(.ProseMirrorNote) {
		color: #e5e7eb;
	}

	:global(.dark) :global(.line-highlight) {
		background-color: rgba(255, 255, 0, 0.2);
	}

	:global(.blockquote) {
		border-left: 4px solid #e5e5e5;
		padding-left: 1rem;
		margin-left: 0;
		margin-right: 0;
		font-style: italic;
		color: #666;
	}

	:global(.dark) :global(.blockquote) {
		border-left-color: #4a5568;
		color: #a0aec0;
	}

	/* Placeholder 스타일 */
	:global(.placeholder-text) {
		color: #adb5bd;
		font-style: italic;
		pointer-events: none;
		user-select: none;
		position: relative;
		display: inline;
	}

	:global(.dark) :global(.placeholder-text) {
		color: #6b7280;
	}

	/* 기존 placeholder 스타일은 더 이상 필요 없음 */
	:global(.ProseMirror p.is-empty::before) {
		content: none;
	}

	:global(.editor-placeholder) {
		display: none;
	}

	@media (max-width: 768px) {
		:global(.line-icon) {
			opacity: 0;
			transition: opacity 0.3s;
		}
		:global(.line-icon.visible) {
			opacity: 1;
		}
	}

</style>
