<script lang="ts">
	import Drive from '$rooibos/components/drive/Drive.svelte';
	import { page } from '$app/stores';
	import { goto } from '$app/navigation';

	// Get the folder ID from the page parameters
	$: folderId = $page.params.id;

	// Define the event types
	interface FolderClickEvent {
		detail: {
			folder: {
				id: string;
			};
		};
	}

	interface FileClickEvent {
		detail: {
			file: {
				id: string;
				name: string;
			};
		};
	}

	function handleFolderClick(event: FolderClickEvent) {
		// Update folder ID when a folder is clicked
		folderId = event.detail.folder.id;
		goto(`/rooibos/drive/${folderId}`);
	}

	function handleFileClick(event: FileClickEvent) {
		// Handle file click - could open a preview or download
		const file = event.detail.file;
		console.log('File clicked:', file);
		// You could add file preview functionality here
	}
</script>


<Drive
	id={folderId}
	on:folderClick={handleFolderClick}
	on:fileClick={handleFileClick}
/>

