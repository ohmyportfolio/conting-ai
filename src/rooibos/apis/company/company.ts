// company.ts
import { WEBUI_API_BASE_URL } from '$lib/constants';

export const deleteCompanyBookmark = async (id: string): Promise<{ success: boolean; data?: any; error?: string }> => {
  try {
    const response = await fetch(`${WEBUI_API_BASE_URL}/rooibos/mycompanies/${id}/softdelete`, {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${localStorage.token}`
      }
    });

    const data = await response.json();

    if (response.ok) {
      return { success: true, data };
    } else {
      console.error('Delete failed:', data);
      return { success: false, error: data.error || 'Unknown error', data };
    }
  } catch (error) {
    console.error('Error in deleteCompanyBookmark:', error);
    return { success: false, error: 'An unexpected error occurred while deleting the bookmark.' };
  }
};

export const permanentDeleteCompanyBookmark = async (id: string): Promise<{ success: boolean; data?: any; error?: string }> => {
  try {
    const response = await fetch(`${WEBUI_API_BASE_URL}/rooibos/mycompanies/${id}/delete`, {
      method: 'DELETE',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${localStorage.token}`
      }
    });

    const data = await response.json();

    if (response.ok) {
      return { success: true, data };
    } else {
      console.error('Permanent delete failed:', data);
      return { success: false, error: data.error || 'Unknown error', data };
    }
  } catch (error) {
    console.error('Error in permanentDeleteCompanyBookmark:', error);
    return { success: false, error: 'An unexpected error occurred while permanently deleting the bookmark.' };
  }
};

export const restoreCompanyBookmark = async (id: string): Promise<{ success: boolean; data?: any; error?: string }> => {
  try {
    const response = await fetch(`${WEBUI_API_BASE_URL}/rooibos/mycompanies/${id}/restore`, {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${localStorage.token}`
      }
    });

    const data = await response.json();

    if (response.ok) {
      return { success: true, data };
    } else {
      console.error('Restore failed:', data);
      return { success: false, error: data.error || 'Unknown error', data };
    }
  } catch (error) {
    console.error('Error in restoreCompanyBookmark:', error);
    return { success: false, error: 'An unexpected error occurred while restoring the bookmark.' };
  }
};

export const findUserById = async (userId: string): Promise<{ success: boolean; data?: any; error?: string }> => {
  try {
    const response = await fetch(`${WEBUI_API_BASE_URL}/rooibos/mycompanies/user/find-by-id/${userId}`, {
      method: 'GET',
      headers: {
        'Authorization': `Bearer ${localStorage.token}`
      }
    });

    const data = await response.json();

    if (response.ok) {
      return { success: true, data: data.data };
    } else {
      console.error('Find user by ID failed:', data);
      return { success: false, error: data.error || 'Unknown error', data };
    }
  } catch (error) {
    console.error('Error in findUserById:', error);
    return { success: false, error: 'An unexpected error occurred while finding the user by ID.' };
  }
};

export const findUserByEmail = async (email: string): Promise<{ success: boolean; data?: any; error?: string }> => {
  try {
    const timestamp = Date.now();
    const response = await fetch(`${WEBUI_API_BASE_URL}/rooibos/mycompanies/user/find-by-email/${encodeURIComponent(email)}?_=${timestamp}`, {
      method: 'GET',
      headers: {
        'Authorization': `Bearer ${localStorage.token}`,
        'Cache-Control': 'no-cache, no-store, must-revalidate',
        'Pragma': 'no-cache',
        'Expires': '0'
      }
    });
    
    if (response.status === 304) {
      console.log('Received 304 Not Modified, using cached data');
      return { success: true, data: { id: null, email: email, name: null } };
    }
    
    // 콘텐츠 타입 확인
    const contentType = response.headers.get('content-type');
    if (contentType && contentType.includes('text/html')) {
      // HTML 응답 처리 (API 오류, 인증 문제 등)
      console.error('Received HTML response instead of JSON. Authentication or API endpoint issue.');
      const htmlText = await response.text();
      console.debug('HTML response preview:', htmlText.substring(0, 200) + '...');
      return { 
        success: false, 
        error: 'Server returned HTML instead of JSON. You might need to re-authenticate.' 
      };
    }
    
    // 응답이 비어있는지 확인
    const text = await response.text();
    if (!text) {
      console.error('Empty response received');
      return {
        success: false,
        error: 'Empty response from server'
      };
    }
    
    // JSON 파싱 시도
    let data;
    try {
      data = JSON.parse(text);
    } catch (err) {
      console.error('Failed to parse JSON response:', err);
      console.debug('Response text preview:', text.substring(0, 200) + '...');
      return {
        success: false,
        error: 'Invalid JSON response from server'
      };
    }

    if (response.ok) {
      return { success: true, data: data.data };
    } else {
      console.error('Find user by email failed:', data);
      return { success: false, error: data.error || 'Unknown error', data };
    }
  } catch (error) {
    console.error('Error in findUserByEmail:', error);
    return { success: false, error: 'An unexpected error occurred while finding the user by email.' };
  }
};

export const rooibosUpdateFileDataContentById = async (token: string, id: string, content: string) => {
	let error = null;
	let fileSystemSaved = false;

	try {
		// 1. 데이터베이스에 콘텐츠 저장
		const dbResponse = await fetch(`${WEBUI_API_BASE_URL}/rooibos/mycompanies/files/${id}/data/content/update`, {
			method: 'POST',
			headers: {
				Accept: 'application/json',
				'Content-Type': 'application/json',
				authorization: `Bearer ${token}`
			},
			body: JSON.stringify({
				content: content
			})
		});

		if (!dbResponse.ok) {
			const errorData = await dbResponse.json();
			console.error('데이터베이스 저장 실패:', errorData);
			throw errorData;
		}

		const dbResult = await dbResponse.json();
		
		// 2. 파일 시스템에 직접 내용 저장 시도 (첫 번째 방법)
		try {
			const fileUpdateResponse = await fetch(`${WEBUI_API_BASE_URL}/rooibos/mycompanies/files/${id}/content/update`, {
				method: 'POST',
				headers: {
					'Content-Type': 'text/html; charset=utf-8',
					'Authorization': `Bearer ${token}`
				},
				body: content
			});

			if (fileUpdateResponse.ok) {
				console.log('파일 시스템 저장 성공 (방법 1)');
				fileSystemSaved = true;
			} else {
				console.warn('파일 시스템 저장 실패 (방법 1):', fileUpdateResponse.status);
				
				// 3. 두 번째 방법: FormData를 사용한 파일 업데이트
				const fileName = `${id}.html`;
				const blob = new Blob([content], { type: 'text/html; charset=utf-8' });
				const file = new File([blob], fileName, { type: 'text/html; charset=utf-8' });
				
				const formData = new FormData();
				formData.append('file', file);
				formData.append('update_only', 'true');
				formData.append('file_id', id);
				
				const formDataResponse = await fetch(`${WEBUI_API_BASE_URL}/rooibos/mycompanies/files/update_content`, {
					method: 'POST',
					headers: {
						'Authorization': `Bearer ${token}`
					},
					body: formData
				});
				
				if (formDataResponse.ok) {
					console.log('파일 시스템 저장 성공 (방법 2)');
					fileSystemSaved = true;
				} else {
					console.warn('파일 시스템 저장 실패 (방법 2):', formDataResponse.status);
					
					// 4. 세 번째 방법: 파일 생성 API 사용
					const createFormData = new FormData();
					createFormData.append('file', file);
					createFormData.append('replace', 'true');
					createFormData.append('file_id', id);
					
					const createResponse = await fetch(`${WEBUI_API_BASE_URL}/rooibos/mycompanies/files`, {
						method: 'POST',
						headers: {
							'Authorization': `Bearer ${token}`
						},
						body: createFormData
					});
					
					if (createResponse.ok) {
						console.log('파일 시스템 저장 성공 (방법 3)');
						fileSystemSaved = true;
					} else {
						console.error('모든 파일 저장 방법 실패');
					}
				}
			}
		} catch (fileError) {
			console.error('파일 시스템 저장 중 오류:', fileError);
		}
		
		// 결과 반환 (데이터베이스 저장 결과와 파일 시스템 저장 상태 포함)
		return {
			...dbResult,
			fileSystemSaved
		};
	} catch (err: any) {
		error = err.detail || err;
		console.error('콘텐츠 업데이트 오류:', err);
		throw error;
	}
};

export const getCompanyDetails = async (masterId: string): Promise<{ success: boolean; data?: any; error?: string }> => {
  try {
    const response = await fetch(`${WEBUI_API_BASE_URL}/rooibos/corpsearch/details/${masterId}`, {
      method: 'GET',
      headers: {
        'Accept': 'application/json',
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${localStorage.token}`
      }
    });

    const data = await response.json();

    if (response.ok && data.success) {
      return { success: true, data: data.data };
    } else {
      console.error('회사 상세 정보 가져오기 실패:', data);
      return { success: false, error: data.error || 'Unknown error', data };
    }
  } catch (error) {
    console.error('회사 상세 정보 가져오기 오류:', error);
    return { success: false, error: '회사 상세 정보를 가져오는 중 오류가 발생했습니다.' };
  }
};




  
