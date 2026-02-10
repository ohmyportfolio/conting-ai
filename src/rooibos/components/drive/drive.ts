export interface DriveFile {
    id: string;
    name: string;
    meta?: {
        content_type?: string;
        name?: string;
        size?: number;
    };
    size?: number;
    created_at: number;
    updated_at: number;
}

export interface PaginationMetadata {
    total: number;
    page: number;
    page_size: number;
    total_pages: number;
}

export interface DriveFilesResponse {
    files: DriveFile[];
    pagination: PaginationMetadata;
}

export interface DriveFolder {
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

export interface DriveFolders {
    [key: string]: DriveFolder;
}

export type ViewMode = 'grid' | 'list';
export type SortBy = 'name' | 'date' | 'size' | 'type';
export type SortDirection = 'asc' | 'desc';