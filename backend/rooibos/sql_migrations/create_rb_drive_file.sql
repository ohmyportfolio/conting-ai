-- rb_drive_file 테이블 생성
CREATE TABLE rb_drive_file (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    size BIGINT,
    content_type VARCHAR(255),
    path TEXT NOT NULL,
    hash VARCHAR(64),
    status VARCHAR(20) DEFAULT 'active',
    is_deleted BOOLEAN DEFAULT FALSE,
    
    -- 폴더 및 사용자 관계
    drive_folder_id UUID,
    user_id UUID NOT NULL,
    
    -- 시간 정보
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    deleted_at TIMESTAMP WITH TIME ZONE
);

-- 인덱스 생성
CREATE INDEX idx_rb_drive_file_user_id ON rb_drive_file(user_id);
CREATE INDEX idx_rb_drive_file_folder_id ON rb_drive_file(drive_folder_id);
CREATE INDEX idx_rb_drive_file_status ON rb_drive_file(status) WHERE status != 'deleted';
CREATE INDEX idx_rb_drive_file_content_type ON rb_drive_file(content_type);
CREATE INDEX idx_rb_drive_file_created_at ON rb_drive_file(created_at);
CREATE INDEX idx_rb_drive_file_name_pattern ON rb_drive_file(name text_pattern_ops);

-- 자동으로 updated_at 업데이트하는 트리거
CREATE OR REPLACE FUNCTION update_rb_drive_file_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trigger_rb_drive_file_updated_at
    BEFORE UPDATE ON rb_drive_file
    FOR EACH ROW
    EXECUTE FUNCTION update_rb_drive_file_updated_at();

-- 외래 키 제약 조건 (필요한 경우 추가)
-- ALTER TABLE rb_drive_file ADD CONSTRAINT fk_rb_drive_file_user
--     FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE;
-- ALTER TABLE rb_drive_file ADD CONSTRAINT fk_rb_drive_file_folder
--     FOREIGN KEY (drive_folder_id) REFERENCES rb_drive_folder(id) ON DELETE SET NULL;

-- 코멘트 추가
COMMENT ON TABLE rb_drive_file IS '드라이브 파일 관리 테이블';
COMMENT ON COLUMN rb_drive_file.id IS '파일 고유 ID';
COMMENT ON COLUMN rb_drive_file.name IS '파일 이름';
COMMENT ON COLUMN rb_drive_file.size IS '파일 크기 (바이트)';
COMMENT ON COLUMN rb_drive_file.content_type IS '파일 MIME 타입';
COMMENT ON COLUMN rb_drive_file.path IS '실제 저장 경로';
COMMENT ON COLUMN rb_drive_file.hash IS '파일 해시값';
COMMENT ON COLUMN rb_drive_file.status IS '파일 상태 (active, deleted 등)';
COMMENT ON COLUMN rb_drive_file.is_deleted IS '삭제 여부';
COMMENT ON COLUMN rb_drive_file.drive_folder_id IS '상위 폴더 ID';
COMMENT ON COLUMN rb_drive_file.user_id IS '소유자 ID';
COMMENT ON COLUMN rb_drive_file.created_at IS '생성일시';
COMMENT ON COLUMN rb_drive_file.updated_at IS '수정일시';
COMMENT ON COLUMN rb_drive_file.deleted_at IS '삭제일시'; 