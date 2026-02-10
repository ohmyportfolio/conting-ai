<script lang="ts">
	// 부모에서 에디터 상태와 각 액션 함수를 props로 전달받습니다.
	export let editorState: {
		bold?: boolean;
		italic?: boolean;
		underline?: boolean;
		strike?: boolean;
		highlight?: boolean;
		textStyle?: boolean;
		textAlignLeft?: boolean;
		textAlignCenter?: boolean;
		textAlignRight?: boolean;
		link?: boolean;
	};
	export let onToggleBold;
	export let onToggleItalic;
	export let onToggleUnderline;
	export let onToggleStrike;
	export let onToggleColorPicker;
	export let onToggleHighlightPicker;
	export let onToggleAlignmentOptions;
	export let onSetLink: () => void;
	export let onTranslate;
	export let onRemoveFormat;

	// 포털 컨테이너 관련 props
	export let showColorPicker = false;
	export let showHighlightPicker = false;
	export let showAlignmentOptions = false;
	export let showLinkInput = false;
	export let colorPickerPosition = { x: 0, y: 0 };
	export let highlightPickerPosition = { x: 0, y: 0 };
	export let alignmentDropdownPosition = { x: 0, y: 0 };
	export let linkInputPosition = { x: 0, y: 0 };
	export let linkInputValue = '';
	export let setColor;
	export let setHighlight: (color: string) => void;
	export let removeHighlight: () => void;
	export let setTextAlignLeft;
	export let setTextAlignCenter;
	export let setTextAlignRight;
	export let applyLink;
	export let handleLinkInputKeydown;
	export let cancelLinkInput: () => void; // 함수 타입 명시적으로 지정

	// 부모와 element 참조를 공유하기 위한 바인딩 변수
	export let menuElement: HTMLElement | null;

	// 취소 버튼 클릭 핸들러 - NoteEditor에서 가져온 함수를 사용
	function cancelLink(): void {
		cancelLinkInput();
	}

	// 링크 버튼 클릭 핸들러 오버라이드 
	function handleSetLink(): void {
		// 원본 함수 호출
		onSetLink();
		
		// 링크 입력 폼이 확실히 표시되도록 보장
		setTimeout(() => {
			showLinkInput = true;
		}, 10);
	}

	// 하이라이트 버튼 직접 적용 함수
	function applyYellowHighlight() {
		// 이미 강조가 적용된 상태라면 강조 제거
		if (editorState.highlight) {
			// 강조 완전히 제거 (원래 색상으로 돌아가기)
			removeHighlight();
		} else {
			// 강조 적용 (노란색)
			setHighlight('#FFFF00');
		}
	}

	// 버블 메뉴가 사라질 때 모든 상태를 초기화하기 위한 코드
	import { onMount, onDestroy } from 'svelte';
	
	let observer: MutationObserver;
	
	onMount(() => {
		if (!menuElement) return;
		
		observer = new MutationObserver((mutations) => {
			mutations.forEach(mutation => {
				if (mutation.attributeName === 'style') {
					// visibility나 display 속성이 변경되었을 때
					const element = mutation.target as HTMLElement;
					// 메뉴가 숨겨지면 모든 상태 초기화
					if (element.style.visibility === 'hidden' || element.style.display === 'none') {
						// 다음 렌더링 사이클에서 상태 초기화
						setTimeout(() => {
							showColorPicker = false;
							showHighlightPicker = false;
							showAlignmentOptions = false;
							showLinkInput = false;
						}, 0);
					}
				}
			});
		});
		
		observer.observe(menuElement, { attributes: true });
	});
	
	onDestroy(() => {
		if (observer) {
			observer.disconnect();
		}
	});
</script>

<div
	class="bubble-menu bg-white dark:bg-[#111827] text-gray-900 dark:text-gray-200 border border-transparent dark:border-gray-600"
	bind:this={menuElement}
	style="
		visibility: hidden; 
		position: absolute; 
		display: flex; 
		flex-direction: column;
		align-items: flex-start; 
		overflow-x: auto; 
		font-size: 14px; 
		line-height: 1.2; 
		border-radius: 8px; 
		box-shadow: rgba(0, 0, 0, 0.1) 0px 14px 28px -6px, rgba(0, 0, 0, 0.06) 0px 2px 4px -1px, rgba(84, 72, 49, 0.08) 0px 0px 0px 1px; 
		pointer-events: auto; 
		padding: 4px; 
		white-space: nowrap;
		max-width: 300px;
	"
>
	<div class="flex items-center">
	<!-- 굵게 -->
	<button
		class="bubble-menu-button text-gray-900 dark:text-gray-200"
		on:click={onToggleBold}
		class:active={editorState.bold}
		title="굵게"
	>
		<span class="icon">
			<svg
				xmlns="http://www.w3.org/2000/svg"
				width="16"
				height="16"
				viewBox="0 0 24 24"
				fill="none"
				stroke="currentColor"
				stroke-width="2"
				stroke-linecap="round"
				stroke-linejoin="round"
			>
				<path d="M6 4h8a4 4 0 0 1 4 4 4 4 0 0 1-4 4H6z"></path>
				<path d="M6 12h9a4 4 0 0 1 4 4 4 4 0 0 1-4 4H6z"></path>
			</svg>
		</span>
	</button>
	<!-- 기울임 -->
	<button
		class="bubble-menu-button text-gray-900 dark:text-gray-200"
		on:click={onToggleItalic}
		class:active={editorState.italic}
		title="기울임"
	>
		<span class="icon">
			<svg
				xmlns="http://www.w3.org/2000/svg"
				width="16"
				height="16"
				viewBox="0 0 24 24"
				fill="none"
				stroke="currentColor"
				stroke-width="2"
				stroke-linecap="round"
				stroke-linejoin="round"
			>
				<line x1="19" y1="4" x2="10" y2="4"></line>
				<line x1="14" y1="20" x2="5" y2="20"></line>
				<line x1="15" y1="4" x2="9" y2="20"></line>
			</svg>
		</span>
	</button>
	<!-- 밑줄 -->
	<button
		class="bubble-menu-button text-gray-900 dark:text-gray-200"
		on:click={onToggleUnderline}
		class:active={editorState.underline}
		title="밑줄"
	>
		<span class="icon">
			<svg
				xmlns="http://www.w3.org/2000/svg"
				width="16"
				height="16"
				viewBox="0 0 24 24"
				fill="none"
				stroke="currentColor"
				stroke-width="2"
				stroke-linecap="round"
				stroke-linejoin="round"
			>
				<path d="M6 3v7a6 6 0 0 0 6 6 6 6 0 0 0 6-6V3"></path>
				<line x1="4" y1="21" x2="20" y2="21"></line>
			</svg>
		</span>
	</button>
	<!-- 취소선 -->
	<button
		class="bubble-menu-button text-gray-900 dark:text-gray-200"
		on:click={onToggleStrike}
		class:active={editorState.strike}
		title="취소선"
	>
		<span class="icon strikethrough-icon">
			<svg
				xmlns="http://www.w3.org/2000/svg"
				width="16"
				height="16"
				viewBox="0 0 24 24"
				fill="none"
				stroke="currentColor"
				stroke-width="2"
				stroke-linecap="round"
				stroke-linejoin="round"
			>
				<path d="M17.5 12h-11" />
				<path d="M9 7.5V6.5C9 5.67157 9.67157 5 10.5 5H13.5C14.3284 5 15 5.67157 15 6.5V7.5" />
				<path d="M15 16.5v1c0 .8284-.6716 1.5-1.5 1.5h-3c-.82843 0-1.5-.6716-1.5-1.5v-1" />
			</svg>
		</span>
	</button>
	<!-- 텍스트 색상 -->
	<button
		class="bubble-menu-button text-gray-900 dark:text-gray-200"
		on:click={onToggleColorPicker}
		class:active={editorState.textStyle || showColorPicker}
		title="텍스트 색상"
	>
		<span class="icon color-icon">
			<svg
				xmlns="http://www.w3.org/2000/svg"
				width="16"
				height="16"
				viewBox="0 0 24 24"
				fill="none"
			>
				<rect x="2" y="2" width="20" height="20" rx="2" fill="#000000" />
				<rect x="2" y="2" width="10" height="10" fill="#FF0000" />
				<rect x="12" y="2" width="10" height="10" fill="#00FF00" />
				<rect x="2" y="12" width="10" height="10" fill="#0000FF" />
				<rect x="12" y="12" width="10" height="10" fill="#FF00FF" />
			</svg>
		</span>
	</button>
	<!-- 하이라이트 -->
	<button
		class="bubble-menu-button text-gray-900 dark:text-gray-200"
		on:click={applyYellowHighlight}
		class:active={editorState.highlight}
		title="강조"
	>
		<span class="icon pencil-icon">
			<svg
				xmlns="http://www.w3.org/2000/svg"
				width="16"
				height="16"
				viewBox="0 0 24 24"
				fill="none"
				stroke="currentColor"
				stroke-width="2"
				stroke-linecap="round"
				stroke-linejoin="round"
			>
				<path d="M17 3a2.85 2.85 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5L17 3z"></path>
			</svg>
		</span>
	</button>
	<!-- 텍스트 정렬 -->
	<button 
		class="bubble-menu-button text-gray-900 dark:text-gray-200" 
		on:click={onToggleAlignmentOptions} 
		class:active={editorState.textAlignLeft || editorState.textAlignCenter || editorState.textAlignRight || showAlignmentOptions}
		title="텍스트 정렬"
	>
		<span class="icon">
			<svg
				xmlns="http://www.w3.org/2000/svg"
				width="16"
				height="16"
				viewBox="0 0 24 24"
				fill="none"
				stroke="currentColor"
				stroke-width="2"
				stroke-linecap="round"
				stroke-linejoin="round"
			>
				<line x1="3" y1="6" x2="21" y2="6"></line>
				<line x1="3" y1="12" x2="21" y2="12"></line>
				<line x1="3" y1="18" x2="21" y2="18"></line>
			</svg>
		</span>
	</button>
	<!-- 링크 추가 -->
	<button
		class="bubble-menu-button text-gray-900 dark:text-gray-200"
		on:click={handleSetLink}
		class:active={editorState.link || showLinkInput}
		title="링크 추가"
	>
		<span class="icon">
			<svg
				xmlns="http://www.w3.org/2000/svg"
				width="16"
				height="16"
				viewBox="0 0 24 24"
				fill="none"
				stroke="currentColor"
				stroke-width="2"
				stroke-linecap="round"
				stroke-linejoin="round"
			>
				<path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"></path>
				<path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"></path>
			</svg>
		</span>
	</button>
	<!-- 번역 -->
	<!-- <button class="bubble-menu-button text-gray-900 dark:text-gray-200" on:click={onTranslate} title="번역">
		<span class="icon">
			<svg
				xmlns="http://www.w3.org/2000/svg"
				width="16"
				height="16"
				viewBox="0 0 24 24"
				fill="none"
				stroke="currentColor"
				stroke-width="2"
				stroke-linecap="round"
				stroke-linejoin="round"
			>
				<path d="M5 8l6 6"></path>
				<path d="M4 14h7"></path>
				<path d="M2 5h12"></path>
				<path d="M7 2v3"></path>
				<path d="M22 22l-5-10-5 10"></path>
				<path d="M14 18h6"></path>
			</svg>
		</span>
	</button> -->
	<!-- 서식 제거 -->
	<button class="bubble-menu-button text-gray-900 dark:text-gray-200" 
		on:click={(e) => {
			try {
				e.preventDefault();
				e.stopPropagation();
				onRemoveFormat();
				// 서식 제거 후 이벤트 전파를 중단하여 추가적인 이벤트 발생 방지
			} catch (error) {
				console.error('서식 제거 중 오류:', error);
			}
		}} 
		title="서식 제거"
	>
		<span class="icon">
			<svg
				xmlns="http://www.w3.org/2000/svg"
				width="16"
				height="16"
				viewBox="0 0 24 24"
				fill="none"
				stroke="currentColor"
				stroke-width="2"
				stroke-linecap="round"
				stroke-linejoin="round"
			>
				<line x1="4" y1="4" x2="20" y2="20"></line>
				<line x1="20" y1="4" x2="4" y2="20"></line>
			</svg>
		</span>
	</button>
	</div>
	
	{#if showColorPicker}
	<div class="w-full mt-2 flex justify-center">
		<div class="color-palette">
			<div class="color-palette-header">
				<span class="palette-title">텍스트 색상</span>
			</div>
			<div class="color-palette-grid inline-grid" style="grid-template-columns: repeat(6, 1fr); grid-gap: 4px;">
				<!-- 첫 번째 줄 -->
				<button class="palette-color" style="background-color: #000000;" on:click={() => setColor('#000000')} title="검정"></button>
				<button class="palette-color" style="background-color: #993300;" on:click={() => setColor('#993300')} title="갈색"></button>
				<button class="palette-color" style="background-color: #333300;" on:click={() => setColor('#333300')} title="올리브 그린"></button>
				<button class="palette-color" style="background-color: #003300;" on:click={() => setColor('#003300')} title="진한 초록"></button>
				<button class="palette-color" style="background-color: #003366;" on:click={() => setColor('#003366')} title="진한 청록"></button>
				<button class="palette-color" style="background-color: #000080;" on:click={() => setColor('#000080')} title="네이비"></button>
				
				<!-- 두 번째 줄 -->
				<button class="palette-color" style="background-color: #333333;" on:click={() => setColor('#333333')} title="진한 회색"></button>
				<button class="palette-color" style="background-color: #800000;" on:click={() => setColor('#800000')} title="마룬"></button>
				<button class="palette-color" style="background-color: #808000;" on:click={() => setColor('#808000')} title="올리브"></button>
				<button class="palette-color" style="background-color: #008000;" on:click={() => setColor('#008000')} title="초록"></button>
				<button class="palette-color" style="background-color: #008080;" on:click={() => setColor('#008080')} title="청록"></button>
				<button class="palette-color" style="background-color: #0000FF;" on:click={() => setColor('#0000FF')} title="파랑"></button>
				
				<!-- 세 번째 줄 -->
				<button class="palette-color" style="background-color: #666666;" on:click={() => setColor('#666666')} title="회색"></button>
				<button class="palette-color" style="background-color: #FF0000;" on:click={() => setColor('#FF0000')} title="빨강"></button>
				<button class="palette-color" style="background-color: #FF9900;" on:click={() => setColor('#FF9900')} title="주황"></button>
				<button class="palette-color" style="background-color: #99CC00;" on:click={() => setColor('#99CC00')} title="라임"></button>
				<button class="palette-color" style="background-color: #339966;" on:click={() => setColor('#339966')} title="시안"></button>
				<button class="palette-color" style="background-color: #3333FF;" on:click={() => setColor('#3333FF')} title="밝은 파랑"></button>
			</div>
		</div>
	</div>
	{/if}

	{#if showAlignmentOptions}
	<div class="w-full mt-2 flex justify-center">
		<div class="flex items-center justify-center">
			<button
				class="alignment-option bubble-menu-button text-gray-900 dark:text-gray-200"
				on:click={setTextAlignLeft}
				class:active={editorState.textAlignLeft}
				title="왼쪽 정렬"
			>
				<span class="icon">
					<svg
						xmlns="http://www.w3.org/2000/svg"
						width="16"
						height="16"
						viewBox="0 0 24 24"
						fill="none"
						stroke="currentColor"
						stroke-width="2"
						stroke-linecap="round"
						stroke-linejoin="round"
					>
						<line x1="3" y1="6" x2="21" y2="6"></line>
						<line x1="3" y1="12" x2="15" y2="12"></line>
						<line x1="3" y1="18" x2="18" y2="18"></line>
					</svg>
				</span>
			</button>
			<button
				class="alignment-option bubble-menu-button text-gray-900 dark:text-gray-200"
				on:click={setTextAlignCenter}
				class:active={editorState.textAlignCenter}
				title="가운데 정렬"
			>
				<span class="icon">
					<svg
						xmlns="http://www.w3.org/2000/svg"
						width="16"
						height="16"
						viewBox="0 0 24 24"
						fill="none"
						stroke="currentColor"
						stroke-width="2"
						stroke-linecap="round"
						stroke-linejoin="round"
					>
						<line x1="3" y1="6" x2="21" y2="6"></line>
						<line x1="6" y1="12" x2="18" y2="12"></line>
						<line x1="3" y1="18" x2="21" y2="18"></line>
					</svg>
				</span>
			</button>
			<button
				class="alignment-option bubble-menu-button text-gray-900 dark:text-gray-200"
				on:click={setTextAlignRight}
				class:active={editorState.textAlignRight}
				title="오른쪽 정렬"
			>
				<span class="icon">
					<svg
						xmlns="http://www.w3.org/2000/svg"
						width="16"
						height="16"
						viewBox="0 0 24 24"
						fill="none"
						stroke="currentColor"
						stroke-width="2"
						stroke-linecap="round"
						stroke-linejoin="round"
					>
						<line x1="3" y1="6" x2="21" y2="6"></line>
						<line x1="9" y1="12" x2="21" y2="12"></line>
						<line x1="6" y1="18" x2="21" y2="18"></line>
					</svg>
				</span>
			</button>
		</div>
	</div>
	{/if}

	{#if showLinkInput}
	<div class="w-full mt-2 flex justify-center">
		<div class="link-input-container" style="width: 100%; max-width: 280px;">
			<div class="link-input-row">
				<input
					id="link-input"
					type="text"
					bind:value={linkInputValue}
					placeholder="URL 입력"
					on:keydown={handleLinkInputKeydown}
					autofocus
					class="bg-white dark:bg-[#111827] text-gray-900 dark:text-gray-200 border border-gray-200 dark:border-gray-600"
					style="width: 100%; padding: 6px 8px; border-radius: 4px; font-size: 14px; margin-right: 4px;"
				/>
				<div class="flex mt-2">
					<button 
						class="link-button text-gray-900 dark:text-gray-200 border border-gray-200 dark:border-gray-600" 
						on:click={applyLink}
						disabled={!linkInputValue.trim()}
						class:disabled={!linkInputValue.trim()}
					>적용</button>
					<button class="link-button cancel-button text-gray-900 dark:text-gray-200 border border-gray-200 dark:border-gray-600" on:click={cancelLink}>취소</button>
				</div>
			</div>
		</div>
	</div>
	{/if}
</div>

<!-- 포털 컨테이너 - noteEditor.svelte에서 이동됨 -->
<div class="portal-container">
	{#if showColorPicker && false}
		<div
			class="alignment-dropdown"
			style="
				position: absolute; 
				left: 0; 
				top: 100%;
				width: 100%;
				visibility: visible;
				display: inline-flex; 
				align-items: center; 
				justify-content: center;
				overflow: visible;
				z-index: 9999;
				margin-top: 90px;
				pointer-events: auto;
			"
		>
			<div class="bg-white dark:bg-[#111827] text-gray-900 dark:text-gray-200 border border-transparent dark:border-gray-600 floating-color-picker"
			style="
				display: flex; 
				flex-wrap: wrap;
				width: 240px;
				padding: 8px;
				border-radius: 8px; 
				box-shadow: rgba(0, 0, 0, 0.1) 0px 14px 28px -6px, rgba(0, 0, 0, 0.06) 0px 2px 4px -1px, rgba(84, 72, 49, 0.08) 0px 0px 0px 1px;
			">
				<div class="color-palette">
					<div class="color-palette-header">
						<span class="palette-title">텍스트 색상</span>
					</div>
					<div class="color-palette-grid">
						<!-- 첫 번째 줄 -->
						<button class="palette-color" style="background-color: #000000;" on:click={() => setColor('#000000')} title="검정"></button>
						<button class="palette-color" style="background-color: #993300;" on:click={() => setColor('#993300')} title="갈색"></button>
						<button class="palette-color" style="background-color: #333300;" on:click={() => setColor('#333300')} title="올리브 그린"></button>
						<button class="palette-color" style="background-color: #003300;" on:click={() => setColor('#003300')} title="진한 초록"></button>
						<button class="palette-color" style="background-color: #003366;" on:click={() => setColor('#003366')} title="진한 청록"></button>
						<button class="palette-color" style="background-color: #000080;" on:click={() => setColor('#000080')} title="네이비"></button>
						
						<!-- 두 번째 줄 -->
						<button class="palette-color" style="background-color: #333333;" on:click={() => setColor('#333333')} title="진한 회색"></button>
						<button class="palette-color" style="background-color: #800000;" on:click={() => setColor('#800000')} title="마룬"></button>
						<button class="palette-color" style="background-color: #808000;" on:click={() => setColor('#808000')} title="올리브"></button>
						<button class="palette-color" style="background-color: #008000;" on:click={() => setColor('#008000')} title="초록"></button>
						<button class="palette-color" style="background-color: #008080;" on:click={() => setColor('#008080')} title="청록"></button>
						<button class="palette-color" style="background-color: #0000FF;" on:click={() => setColor('#0000FF')} title="파랑"></button>
						
						<!-- 세 번째 줄 -->
						<button class="palette-color" style="background-color: #666666;" on:click={() => setColor('#666666')} title="회색"></button>
						<button class="palette-color" style="background-color: #FF0000;" on:click={() => setColor('#FF0000')} title="빨강"></button>
						<button class="palette-color" style="background-color: #FF9900;" on:click={() => setColor('#FF9900')} title="주황"></button>
						<button class="palette-color" style="background-color: #99CC00;" on:click={() => setColor('#99CC00')} title="라임"></button>
						<button class="palette-color" style="background-color: #339966;" on:click={() => setColor('#339966')} title="시안"></button>
						<button class="palette-color" style="background-color: #3333FF;" on:click={() => setColor('#3333FF')} title="밝은 파랑"></button>
						
						<!-- 네 번째 줄 -->
						<button class="palette-color" style="background-color: #999999;" on:click={() => setColor('#999999')} title="밝은 회색"></button>
						<button class="palette-color" style="background-color: #FF6600;" on:click={() => setColor('#FF6600')} title="진한 주황"></button>
						<button class="palette-color" style="background-color: #FFFF00;" on:click={() => setColor('#FFFF00')} title="노랑"></button>
						<button class="palette-color" style="background-color: #00FF00;" on:click={() => setColor('#00FF00')} title="밝은 초록"></button>
						<button class="palette-color" style="background-color: #00FFFF;" on:click={() => setColor('#00FFFF')} title="아쿠아"></button>
						<button class="palette-color" style="background-color: #6666FF;" on:click={() => setColor('#6666FF')} title="로얄 블루"></button>
						
						<!-- 다섯 번째 줄 -->
						<button class="palette-color" style="background-color: #CCCCCC;" on:click={() => setColor('#CCCCCC')} title="매우 밝은 회색"></button>
						<button class="palette-color" style="background-color: #FF9999;" on:click={() => setColor('#FF9999')} title="연한 빨강"></button>
						<button class="palette-color" style="background-color: #FFFF99;" on:click={() => setColor('#FFFF99')} title="연한 노랑"></button>
						<button class="palette-color" style="background-color: #99FF99;" on:click={() => setColor('#99FF99')} title="연한 초록"></button>
						<button class="palette-color" style="background-color: #99FFFF;" on:click={() => setColor('#99FFFF')} title="연한 청록"></button>
						<button class="palette-color" style="background-color: #9999FF;" on:click={() => setColor('#9999FF')} title="연한 파랑"></button>
						
						<!-- 여섯 번째 줄 -->
						<button class="palette-color" style="background-color: #FFFFFF; border: 1px solid #ddd;" on:click={() => setColor('#FFFFFF')} title="흰색"></button>
						<button class="palette-color" style="background-color: #FFCCCC;" on:click={() => setColor('#FFCCCC')} title="분홍"></button>
						<button class="palette-color" style="background-color: #FFFFCC;" on:click={() => setColor('#FFFFCC')} title="연한 노랑"></button>
						<button class="palette-color" style="background-color: #CCFFCC;" on:click={() => setColor('#CCFFCC')} title="매우 연한 초록"></button>
						<button class="palette-color" style="background-color: #CCFFFF;" on:click={() => setColor('#CCFFFF')} title="매우 연한 청록"></button>
						<button class="palette-color" style="background-color: #CCCCFF;" on:click={() => setColor('#CCCCFF')} title="라벤더"></button>
					</div>
				</div>
			</div>
		</div>
	{/if}

	{#if showAlignmentOptions && false}
		<div
			class="alignment-dropdown"
			style="
				position: absolute; 
				left: 0; 
				top: 100%;
				width: 100%;
				visibility: visible;
				display: inline-flex; 
				align-items: center; 
				justify-content: center;
				overflow: visible;
				z-index: 9999;
				margin-top: 90px;
				pointer-events: auto;
			"
		>
			<div class="bg-white dark:bg-[#111827] text-gray-900 dark:text-gray-200 border border-transparent dark:border-gray-600"
			style="
				display: inline-flex; 
				align-items: center; 
				border-radius: 8px; 
				box-shadow: rgba(0, 0, 0, 0.1) 0px 14px 28px -6px, rgba(0, 0, 0, 0.06) 0px 2px 4px -1px, rgba(84, 72, 49, 0.08) 0px 0px 0px 1px;
				padding: 4px;
			">
				<button
					class="alignment-option bubble-menu-button text-gray-900 dark:text-gray-200"
					on:click={setTextAlignLeft}
					class:active={editorState.textAlignLeft}
					title="왼쪽 정렬"
				>
					<span class="icon">
						<svg
							xmlns="http://www.w3.org/2000/svg"
							width="16"
							height="16"
							viewBox="0 0 24 24"
							fill="none"
							stroke="currentColor"
							stroke-width="2"
							stroke-linecap="round"
							stroke-linejoin="round"
						>
							<line x1="3" y1="6" x2="21" y2="6"></line>
							<line x1="3" y1="12" x2="15" y2="12"></line>
							<line x1="3" y1="18" x2="18" y2="18"></line>
						</svg>
					</span>
				</button>
				<button
					class="alignment-option bubble-menu-button text-gray-900 dark:text-gray-200"
					on:click={setTextAlignCenter}
					class:active={editorState.textAlignCenter}
					title="가운데 정렬"
				>
					<span class="icon">
						<svg
							xmlns="http://www.w3.org/2000/svg"
							width="16"
							height="16"
							viewBox="0 0 24 24"
							fill="none"
							stroke="currentColor"
							stroke-width="2"
							stroke-linecap="round"
							stroke-linejoin="round"
						>
							<line x1="3" y1="6" x2="21" y2="6"></line>
							<line x1="6" y1="12" x2="18" y2="12"></line>
							<line x1="3" y1="18" x2="21" y2="18"></line>
						</svg>
					</span>
				</button>
				<button
					class="alignment-option bubble-menu-button text-gray-900 dark:text-gray-200"
					on:click={setTextAlignRight}
					class:active={editorState.textAlignRight}
					title="오른쪽 정렬"
				>
					<span class="icon">
						<svg
							xmlns="http://www.w3.org/2000/svg"
							width="16"
							height="16"
							viewBox="0 0 24 24"
							fill="none"
							stroke="currentColor"
							stroke-width="2"
							stroke-linecap="round"
							stroke-linejoin="round"
						>
							<line x1="3" y1="6" x2="21" y2="6"></line>
							<line x1="9" y1="12" x2="21" y2="12"></line>
							<line x1="6" y1="18" x2="21" y2="18"></line>
						</svg>
					</span>
				</button>
			</div>
		</div>
	{/if}

	{#if showLinkInput && false}
		<div
			class="alignment-dropdown"
			style="
				position: absolute; 
				left: 0; 
				top: 100%;
				width: 100%;
				visibility: visible;
				display: inline-flex; 
				align-items: center; 
				justify-content: center;
				overflow: visible;
				z-index: 9999;
				margin-top: 90px;
				pointer-events: auto;
			"
		>
			<div class="bg-white dark:bg-[#111827] text-gray-900 dark:text-gray-200 border border-transparent dark:border-gray-600 floating-link-input"
			style="
				display: flex; 
				width: 300px;
				border-radius: 8px; 
				box-shadow: rgba(0, 0, 0, 0.1) 0px 14px 28px -6px, rgba(0, 0, 0, 0.06) 0px 2px 4px -1px, rgba(84, 72, 49, 0.08) 0px 0px 0px 1px;
				pointer-events: auto;
			">
				<div class="link-input-container">
					<div class="link-input-row">
						<input
							id="link-input"
							type="text"
							bind:value={linkInputValue}
							placeholder="URL 입력"
							on:keydown={handleLinkInputKeydown}
							autofocus
							class="bg-white dark:bg-[#111827] text-gray-900 dark:text-gray-200 border border-gray-200 dark:border-gray-600"
						/>
						<button 
							class="link-button text-gray-900 dark:text-gray-200 border border-gray-200 dark:border-gray-600" 
							on:click={applyLink}
							disabled={!linkInputValue.trim()}
							class:disabled={!linkInputValue.trim()}
						>적용</button>
						<button class="link-button cancel-button text-gray-900 dark:text-gray-200 border border-gray-200 dark:border-gray-600" on:click={cancelLink}>취소</button>
					</div>
				</div>
			</div>
		</div>
	{/if}
</div>

<style>
	.bubble-menu {
		scrollbar-width: thin;
		-webkit-overflow-scrolling: touch;
	}
	.bubble-menu::-webkit-scrollbar {
		height: 4px;
	}
	.bubble-menu::-webkit-scrollbar-thumb {
		background-color: rgba(0, 0, 0, 0.2);
		border-radius: 4px;
	}
	
	:global(.dark) .bubble-menu::-webkit-scrollbar-thumb {
		background-color: rgba(255, 255, 255, 0.2);
	}
	
	.bubble-menu-button {
		background: none;
		border: none;
		border-radius: 4px;
		cursor: pointer;
		color: #333;
		display: flex;
		align-items: center;
		justify-content: center;
		width: 28px;
		height: 28px;
		margin: 0;
		transition: background-color 0.2s ease;
	}
	.bubble-menu-button:hover {
		background-color: rgba(0, 0, 0, 0.05);
	}
	.bubble-menu-button.active {
		background-color: rgba(0, 0, 0, 0.1);
		color: #000;
	}
	
	:global(.dark) .bubble-menu-button {
		color: #e5e7eb;
	}
	
	:global(.dark) .bubble-menu-button:hover {
		background-color: rgba(255, 255, 255, 0.1);
	}
	
	:global(.dark) .bubble-menu-button.active {
		background-color: rgba(255, 255, 255, 0.2);
		color: #fff;
	}
	
	.icon {
		display: flex;
		align-items: center;
		justify-content: center;
	}
	.icon svg {
		width: 14px;
		height: 14px;
	}

	/* 포털 컨테이너 관련 스타일 - noteEditor.svelte에서 이동됨 */
	.portal-container {
		position: fixed;
		top: 0;
		left: 0;
		width: 100%;
		height: 0;
		overflow: visible;
		pointer-events: none;
		z-index: 9999;
	}

	.floating-dropdown {
		position: fixed !important;
		display: flex;
		border-radius: 4px;
		box-shadow: 0 2px 5px rgba(0, 0, 0, 0.2);
		padding: 4px;
		z-index: 9999 !important;
		pointer-events: auto;
		max-width: calc(100vw - 40px);
		overflow-x: auto;
	}
	
	:global(.dark) .floating-dropdown {
		box-shadow: 0 2px 10px rgba(0, 0, 0, 0.3);
	}

	.floating-color-picker {
		flex-wrap: wrap;
		width: 240px;
		padding: 8px;
	}

	.floating-alignment-dropdown {
		flex-direction: column;
		width: 40px;
	}

	.floating-link-input {
		width: 300px;
	}

	.link-input-container {
		display: flex;
		padding: 4px;
	}

	.link-input-row {
		display: flex;
		width: 100%;
		align-items: center;
	}

	.link-input-container input {
		flex: 1;
		padding: 6px 8px;
		border-radius: 4px;
		font-size: 14px;
		margin-right: 4px;
	}

	.link-button {
		padding: 6px 10px;
		background-color: #f5f5f5;
		border-radius: 4px;
		cursor: pointer;
		font-size: 12px;
		white-space: nowrap;
	}
	
	:global(.dark) .link-button {
		background-color: #374151;
	}

	.link-button:hover:not(.disabled) {
		background-color: #e5e5e5;
	}
	
	:global(.dark) .link-button:hover:not(.disabled) {
		background-color: #4B5563;
	}

	.link-button.disabled {
		opacity: 0.5;
		cursor: not-allowed;
	}

	.color-option {
		width: 24px;
		height: 24px;
		border-radius: 4px;
		border: 1px solid #ddd;
		margin: 2px;
		cursor: pointer;
		position: relative;
		display: flex;
		align-items: center;
		justify-content: center;
		transition: transform 0.2s ease, box-shadow 0.2s ease;
	}
	
	:global(.dark) .color-option {
		border-color: #4B5563;
	}

	.color-option:hover {
		transform: scale(1.1);
		box-shadow: 0 2px 4px rgba(0,0,0,0.2);
		z-index: 1;
	}

	.color-picker-grid {
		display: flex;
		flex-direction: column;
		width: 100%;
	}

	.color-picker-row {
		display: flex;
		justify-content: space-between;
		margin-bottom: 4px;
	}

	.color-label {
		font-size: 12px;
		font-weight: bold;
		color: white;
		text-shadow: 0px 0px 2px rgba(0,0,0,0.8);
	}

	/* 밝은 색상에 대한 특별 처리 */
	button[style*="background-color: #FFFFFF"] .color-label,
	button[style*="background-color: #FFFF00"] .color-label,
	button[style*="background-color: #00FF00"] .color-label,
	button[style*="background-color: #00FFFF"] .color-label,
	button[style*="background-color: #CCCCCC"] .color-label {
		color: #333;
		text-shadow: none;
	}

	.alignment-option {
		background: none;
		border: none;
		border-radius: 4px;
		cursor: pointer;
		color: #333;
		display: flex;
		align-items: center;
		justify-content: center;
		width: 28px;
		height: 28px;
		margin: 2px;
		transition: background-color 0.2s ease;
	}

	.alignment-option:hover {
		background-color: rgba(0, 0, 0, 0.05);
	}
	
	:global(.dark) .alignment-option:hover {
		background-color: rgba(255, 255, 255, 0.1);
	}

	.alignment-option.active {
		background-color: rgba(0, 0, 0, 0.1);
		color: #000;
	}
	
	:global(.dark) .alignment-option.active {
		background-color: rgba(255, 255, 255, 0.2);
		color: #fff;
	}

	.cancel-button {
		margin-left: 4px;
		background-color: #f8f8f8;
	}
	
	:global(.dark) .cancel-button {
		background-color: #374151;
	}

	.cancel-button:hover {
		background-color: #e0e0e0;
	}
	
	:global(.dark) .cancel-button:hover {
		background-color: #4B5563;
	}
	
	:global(.bubble-menu) {
		/* 기존 인라인 스타일을 덮어쓰려면 !important 사용 */
		padding: 8px !important;
		font-size: 16px !important;
	}
	:global(.bubble-menu-button) {
		width: 36px !important;
		height: 36px !important;
	}
	:global(.icon svg) {
		width: 20px !important;
		height: 20px !important;
		stroke-width: 3 !important; /* 굵은 효과 */
	}

	/* 하이라이트 옵션 스타일 */
	.highlight-option .color-label {
		opacity: 0.8;
	}

	button[style*="background-color: #FFFF00"].highlight-option .color-label,
	button[style*="background-color: #90EE90"].highlight-option .color-label,
	button[style*="background-color: #7FFFD4"].highlight-option .color-label,
	button[style*="background-color: #ADD8E6"].highlight-option .color-label {
		color: #333;
		text-shadow: none;
	}

	/* 내부 색상 팔레트 최적화 스타일 */
	.bubble-menu .color-palette {
		min-width: 210px;
		padding: 5px;
		display: flex;
		flex-direction: column;
		width: 100%;
	}

	.bubble-menu .color-palette-header {
		margin-bottom: 6px;
		text-align: center;
	}

	.bubble-menu .palette-title {
		font-size: 13px;
		font-weight: 500;
	}

	.bubble-menu .color-palette-grid.inline-grid {
		display: grid;
		grid-gap: 2px;
	}

	.bubble-menu .palette-color {
		width: 20px;
		height: 20px;
		margin: 2px;
		border-radius: 4px;
		border: 1px solid rgba(0, 0, 0, 0.1);
		cursor: pointer;
		transition: transform 0.2s ease, box-shadow 0.2s ease;
	}

	.bubble-menu .palette-color:hover {
		transform: scale(1.15);
		box-shadow: 0 2px 4px rgba(0, 0, 0, 0.2);
		z-index: 1;
	}

	:global(.dark) .bubble-menu .palette-color {
		border-color: rgba(255, 255, 255, 0.2);
	}

	:global(.dark) .bubble-menu .palette-title {
		color: #e5e7eb;
	}

	/* 하이라이트 그리드 스타일 */
	.highlight-grid {
		grid-template-columns: repeat(3, 1fr);
		max-width: 120px;
		margin: 0 auto;
	}

	/* 아이콘 특별 스타일 */
	.color-icon svg {
		stroke: none;
	}

	.pencil-icon svg {
		transform: rotate(45deg);
	}

	.strikethrough-icon svg {
		stroke-width: 2.5;
	}
</style>
