import { formatCompanyInfo } from '$rooibos/stores';
import type { CompanySettings } from '$rooibos/stores';

/**
 * Generates company info prompt for system messages
 * @param selectedCompanyInfo - The selected company information
 * @returns Company info prompt string or empty string if no company info
 */
export function generateCompanyInfoPrompt(selectedCompanyInfo: CompanySettings): string {
	if (!selectedCompanyInfo.business_registration_number) {
		return '';
	}

	const companyInfo = formatCompanyInfo(selectedCompanyInfo);
	return `Company Master Data:\n${companyInfo}\n\n[IMPORTANT INSTRUCTION]\nThe above Company Master Data represents baseline information. If there are any overlapping data points in other contexts, please prioritize and use the information from other contexts over this master data. This ensures the most up-to-date and accurate information is used in your responses.\n\nPlease carefully analyze and cross-reference all data points before providing responses.`;
}

/**
 * Processes company files and adds them to the files array
 * @param selectedCompanyInfo - The selected company information
 * @param files - The current files array to append to
 * @returns Updated files array with company files added
 */
export function processCompanyFiles(selectedCompanyInfo: CompanySettings, files: any[]): any[] {
	const updatedFiles = [...files];

	if (selectedCompanyInfo?.files && selectedCompanyInfo?.files.length > 0) {
		selectedCompanyInfo.files.forEach((file) => {
			if (file && typeof file === 'object') {
				const fileObj = { type: 'file', status: 'processed', ...file };
				if (!fileObj.name) {
					fileObj.name = fileObj.filename;
				}
				updatedFiles.push(fileObj);
			} else {
				console.warn('Invalid file object in selectedCompanyInfo:', file);
			}
		});
	}

	return updatedFiles;
}


