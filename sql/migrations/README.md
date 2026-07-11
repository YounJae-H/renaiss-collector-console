# Migration 규칙

## 목적

운영 DB 변경 이력을 SQL 파일로 남겨서:

- 언제 무엇이 바뀌었는지 추적하고
- 배포 전에 검토할 수 있게 하고
- 문제 발생 시 복구 판단 기준을 남깁니다

## 파일명 규칙

숫자 접두사 + 짧은 설명:

- `001_baseline_schema.sql`
- `002_add_duplicate_win_blocked.sql`
- `003_add_chat_whitelist_setting.sql`

## 작성 원칙

- 운영 DB에 실제로 적용할 SQL만 넣습니다
- 한 파일에는 한 주제만 담습니다
- 가능하면 `IF NOT EXISTS` 또는 안전한 조건식을 사용합니다
- destructive change는 별도 검토 후 반영합니다

## 적용 순서

1. 운영 DB 백업
2. migration SQL 검토
3. 번호 순서대로 적용
4. 봇 재시작
5. 배포 체크리스트 실행

## 주의

- 코드만 바꾸고 migration 파일을 빼먹지 않습니다
- 운영 DB에서 수동 변경이 있었다면 같은 내용을 migration 파일로 다시 정리합니다
