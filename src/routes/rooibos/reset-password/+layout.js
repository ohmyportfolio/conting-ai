export const ssr = false;
export const csr = true;

// 이 라우트는 인증이 필요 없음
export const load = async () => {
  return {
    isPublic: true,
  };
}; 