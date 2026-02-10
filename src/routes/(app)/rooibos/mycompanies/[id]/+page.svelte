<script>
	import MyCompanyInfo from '$rooibos/components/mycompany/MyCompanyInfo.svelte';
	import { page } from '$app/stores';
  
	// URL 쿼리
	$: isPrivateCompany = $page.url.searchParams.get('type') === 'private';
	$: entityType      = $page.url.searchParams.get('entity_type') || 'company';
	// 동적 파라미터
	$: companyId       = $page.params.id;
  </script>
  
  <!-- companyId를 넘겨서 내부에서 watch할 수 있게 -->
  {#key companyId}
  <MyCompanyInfo 
	{companyId}
	{isPrivateCompany}
	{entityType} />
  {/key}
