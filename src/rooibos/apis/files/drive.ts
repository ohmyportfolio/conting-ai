import { WEBUI_API_BASE_URL } from '$lib/constants';

// API URL을 환경에 따라 결정하는 함수
const getApiBaseUrl = () => {
    const isLocalhost = window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1';
    return isLocalhost ? 'http://localhost:8080/api/v1' : WEBUI_API_BASE_URL;
};

// 공통 에러 처리 함수
const handleApiError = async (response: Response): Promise<never> => {
    const errorText = await response.text();
    try {
        const errorJson = JSON.parse(errorText);
        throw new Error(errorJson.detail || errorJson.message || '알 수 없는 오류가 발생했습니다.');
    } catch (parseError) {
        if (errorText.toLowerCase().includes('<!doctype html>')) {
            throw new Error('서버 오류가 발생했습니다. 잠시 후 다시 시도해주세요.');
        }
        throw new Error(`서버 오류: ${errorText.substring(0, 100)}...`);
    }
};

// 공통 API 호출 함수
const fetchApi = async (
    endpoint: string,
    options: RequestInit
): Promise<any> => {
    try {
        const baseUrl = getApiBaseUrl();
        const apiUrl = `${baseUrl}/rooibos/drive/${endpoint}`;
        console.log('Using API URL:', apiUrl);

        const response = await fetch(apiUrl, {
            ...options,
            headers: {
                Accept: 'application/json',
                ...options.headers,
                authorization: `Bearer ${localStorage.token}`
            }
        });

        if (!response.ok) {
            await handleApiError(response);
        }

        return await response.json();
    } catch (err) {
        console.error('API Error:', err);
        if (err instanceof Error) {
            throw new Error(err.message);
        }
        throw new Error('알 수 없는 오류가 발생했습니다.');
    }
};

/**
 * Upload a file to the drive
 * @param token Authentication token
 * @param file File to upload
 * @param folderId Optional folder ID to upload to
 * @param process Optional flag to process the file after upload (default: true)
 * @returns Uploaded file data
 */
export const uploadDriveFile = async (token: string, file: File, folderId: string | null = null, process: boolean = true) => {
    const formData = new FormData();
    formData.append('file', file);

    // Build query parameters
    const params = new URLSearchParams();
    if (folderId) params.append('folder_id', folderId);
    params.append('process', process.toString());

    const queryString = params.toString();
    const queryParam = queryString ? `?${queryString}` : '';

    return fetchApi(`files/upload${queryParam}`, {
        method: 'POST',
        body: formData
    });
};

/**
 * Get files in a drive folder with pagination
 * @param token Authentication token
 * @param folderId Folder ID
 * @param searchQuery Optional search query
 * @param page Page number (default: 1)
 * @param pageSize Number of items per page (default: 20)
 * @returns List of files in the folder with pagination metadata
 */
export const getDriveFiles = async (
    token: string,
    folderId: string | null = null,
    searchQuery: string | null = null,
    page: number = 1,
    pageSize: number = 20
) => {
    const params = new URLSearchParams();
    if (folderId) params.append('folder_id', folderId);
    if (searchQuery) params.append('search_query', searchQuery);
    params.append('page', page.toString());
    params.append('page_size', pageSize.toString());

    const queryString = params.toString();
    const endpoint = `files${queryString ? `?${queryString}` : ''}`;

    return fetchApi(endpoint, {
        method: 'GET',
        headers: {
            'Content-Type': 'application/json'
        }
    });
};

/**
 * Delete a file from the drive
 * @param token Authentication token
 * @param fileId File ID to delete
 * @returns Result of the deletion
 */
export const deleteDriveFile = async (token: string, fileId: string) => {
    return fetchApi(`files/${fileId}`, {
        method: 'DELETE',
        headers: {
            'Content-Type': 'application/json'
        }
    });
};

/**
 * Rename a file in the drive
 * @param token Authentication token
 * @param fileId File ID to rename
 * @param newName New file name
 * @returns Updated file data
 */
export const renameDriveFile = async (token: string, fileId: string, newName: string) => {
    return fetchApi(`files/${fileId}/rename`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json'
        },
        body: JSON.stringify({
            filename: newName
        })
    });
};

/**
 * Download a file from the drive
 * @param token Authentication token
 * @param fileId File ID to download
 * @returns Blob of the file content
 */
export const downloadDriveFile = async (token: string, fileId: string) => {
    try {
        const baseUrl = getApiBaseUrl();
        const apiUrl = `${baseUrl}/rooibos/drive/files/${fileId}/content`;

        const response = await fetch(apiUrl, {
            method: 'GET',
            headers: {
                authorization: `Bearer ${token}`
            }
        });

        if (!response.ok) {
            await handleApiError(response);
        }

        return response.blob();
    } catch (err) {
        console.error('Download Error:', err);
        if (err instanceof Error) {
            throw new Error(err.message);
        }
        throw new Error('파일 다운로드 중 오류가 발생했습니다.');
    }
};
