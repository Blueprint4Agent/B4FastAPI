# Blueprint4FastAPI

인증, 타입 기반 API 계약, 에이전트와 개발자가 함께 사용하는 작업·검증 절차를 갖춘
FastAPI + React 블루프린트입니다. 공통 애플리케이션 구조에서 시작해 서비스의
브랜드와 도메인 로직을 추가할 수 있습니다.

[빠른 시작](#빠른-시작) · [새 프로젝트 설정](../project-setup.md) · [배포](../deploy.md) · [English](../../README.md)

![로컬 개발 모드에서 실행한 B4A 컴포넌트 라이브러리](../assets/showcase-ko.png)

*실제 로컬 개발 쇼케이스입니다. 고객 계정이나 외부 연동을 사용하지 않았습니다.*

| 포함된 기반 | 서비스별 설정 |
| --- | --- |
| FastAPI·SQLAlchemy·Alembic과 타입 기반 React API 클라이언트 | 도메인 로직과 운영 데이터베이스 설정 |
| 여러 모듈의 데이터를 결합하는 [조회 전용 계층](../architecture.md#read-only-queries) | 조회별 스키마 접근 범위 지정 및 모듈별 변경 정책 유지 |
| 계정·역할·프로필·API 키·실시간 갱신 | 이메일·OAuth·Stripe 제공자 인증정보와 설정 |
| 공통 UI·한국어/영어·테마·컴포넌트 쇼케이스 | project.json으로 브랜드 변경, 쇼케이스는 개발 전용 |
| Docker 패키징·readiness·영속 저장소·선택형 HTTPS | 도메인·시크릿·백업과 배포 환경별 검증 |
| 에이전트 가이드·로컬 훅·계약/브라우저 테스트 | GitHub 워크플로는 수동이며 로컬 검사는 서버 측 강제가 아님 |
| React 앱을 공유하는 선택형 Tauri 데스크톱 셸 | 백엔드 호스팅·서명·배포는 별도 작업 |

## 빠른 시작

Git·Make·Python 3.11 이상·uv·Node.js 24·npm을 준비하세요. 로컬 기본 환경은 SQLite와
메모리 Redis를 사용하며, Docker 배포에는 Docker/Compose가 별도로 필요합니다.

```bash
git clone --recurse-submodules https://github.com/Blueprint4Agent/B4FastAPI.git
cd B4FastAPI
```

1. 환경 파일 초기화:

```bash
make init
```

2. 백엔드 실행 (로컬 개발):

```bash
make backend-install
make backend-dev
```

3. 프론트엔드 실행 (로컬 개발):

```bash
make frontend-install
make frontend-dev
```

4. 접속:

- 백엔드 API 문서: `http://localhost:8000/docs`
- 프론트엔드 앱 (Vite): `http://localhost:5173`

변경 범위는 `make verify-plan`으로 확인하고 `make verify`로 검증합니다. 전체 명령은 `make help`에서 확인하세요.

## 개발 문서 (영문)

- [에이전트 규칙](../../AGENTS.md)
- [검증, Git 훅과 서브모듈](../development.md)
- [아키텍처와 페이지네이션](../architecture.md)
- [계정, 권한과 CSRF](../authentication.md)
- [결제와 구독](../billing.md)
- [워커, 알림과 스토리지](../infrastructure.md)
- [서버 운영과 검색 설정](../deployment.md)
- [B4React 연동](../frontend.md)
- [백엔드 명령어](../../src/backend/README.md)
- [백엔드 개발 규칙](../../src/backend/BACKEND.md)
- [백엔드 테스트](../../src/backend/TEST.md)
- [DB 복구와 마이그레이션](../../src/backend/DB_BACKUP_RESTORE.md)
- [API 계약](../contracts.md)

## 라이선스

프로젝트의 원본 코드·문서는 [MIT 라이선스](../../LICENSE)로 제공합니다.
복사본이나 상당 부분을 재배포할 때 저작권·허가 고지를 유지하세요. 제3자 의존성·데이터·
브랜드 자산은 각각의 고지를 유지합니다. [프로필 위치 데이터 고지](../../src/backend/app/modules/user/profile/domain/profile_location.LICENSE.txt)를
참고하세요. 고정된 B4React 저장소는 자체 라이선스와 자산 고지를 관리합니다.
