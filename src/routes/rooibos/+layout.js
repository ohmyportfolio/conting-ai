export const ssr = false;
export const csr = true;

// 이 레이아웃은 서브라우트별 설정을 따름
export const load = async ({ data = {} }) => {
  return {
    ...data
  };
}; 