import { File, FileText, Image, Video, Music, Archive, Database, FileCode } from 'lucide-svelte';
import type { DriveFile } from './drive';

export function getFileIcon(file: DriveFile) {
    const fileType = file?.meta?.content_type || '';
    const fileName = file?.name || file?.meta?.name || '';
    const extension = fileName.split('.').pop()?.toLowerCase() || '';

    if (fileType.startsWith('image/') || ['jpg', 'jpeg', 'png', 'gif', 'svg', 'webp'].includes(extension)) {
        return Image;
    } else if (fileType.startsWith('video/') || ['mp4', 'webm', 'avi', 'mov', 'wmv'].includes(extension)) {
        return Video;
    } else if (fileType.startsWith('audio/') || ['mp3', 'wav', 'ogg', 'flac'].includes(extension)) {
        return Music;
    } else if (['zip', 'rar', '7z', 'tar', 'gz'].includes(extension)) {
        return Archive;
    } else if (['csv', 'xls', 'xlsx', 'json'].includes(extension)) {
        return Database;
    } else if (['html', 'css', 'js', 'ts', 'jsx', 'tsx', 'py', 'java', 'c', 'cpp'].includes(extension)) {
        return FileCode;
    } else if (extension === 'pdf' || fileType === 'application/pdf') {
        return FileText;
    } else if (['doc', 'docx', 'txt', 'rtf', 'md'].includes(extension)) {
        return FileText;
    } else {
        return File;
    }
}

export function formatFileSize(bytes: number): string {
    if (bytes === 0) return '0 B';
    const k = 1024;
    const sizes = ['B', 'KB', 'MB', 'GB', 'TB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
}

export function formatDate(date: Date): string {
    return new Intl.DateTimeFormat('ko-KR', {
        year: 'numeric',
        month: 'long',
        day: 'numeric',
        hour: '2-digit',
        minute: '2-digit'
    }).format(date);
} 