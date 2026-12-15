# 백엔드 엔지니어링 가이드

이 프로젝트는 에이전트 중심 코딩 패턴에 맞춰 최적화되어 있으며, 사람과 에이전트 모두 일관되고 높은 품질의 결과를 유지하기 위해 동일한 규칙을 따라야 합니다.

## 0) 범위와 우선순위

- 범위: `src/backend` 하위 전체
- 백엔드 작업 전 읽기 순서:

1. 루트 `AGENTS.md`
2. 이 문서 (`src/backend/BACKEND.md`)
3. 테스트 추가/변경 시 테스트 가이드 (`src/backend/TEST.md`)

- 충돌 시 우선순위:

1. 루트 `AGENTS.md`
2. 이 문서
3. 로컬 파일 주석 및 기존 코드 스타일

## 0.1) 백엔드 프로젝트 구조

```text
src/backend/
  alembic/
    env.py
    versions/
      0001_*.py
      0002_*.py
      ...
  app/
    injection.py
    cli/
      export_openapi.py
      manage_notifications.py
      manage_user_role.py
    config/
      application.py
      runtime.py
      base_path.py
    common/
      domain/
        email.py
      exceptions.py
      transaction.py
      usecase.py
      events.py
      logging.py
      observability.py
    modules/
      <domain>/
        __init__.py
        exceptions.py
        interface.py
        module.py
        repository.py
        domain/
        infrastructure/
          schema.py
          repository.py
    usecases/
      admin/
      inbox/
      inquiry/
      billing_webhook/
      billing_invoices/
      billing_portal/
      billing_subscription/
      billing_account/
      billing_catalog/
      notifications/
      events/
        stream_events.py
      registration/
      sign_in/
      oauth/
      session/
      account_recovery/
      my_account/
      user_directory/
      developer_access/
      request_access/
        principal.py
      startup/
      health/
        get_readiness.py
        check_billing_connection.py
    infrastructure/
      application/
        interface.py
        provider.py
      object_storage/
        provider.py
      observability/
        provider.py
        logging.py
        health.py
        tracing.py
      realtime/
        provider.py
        publisher.py
        stream.py
      database/
        provider.py
        base.py
        config.py
        session.py
        migrations.py
      redis/
        provider.py
        config.py
        client.py
        interface.py
        hash_writer.py
      mail/
        provider.py
        config.py
        interface.py
        smtp.py
      celery/
        provider.py
        context.py
        config.py
        interface.py
        client.py
      transaction.py
    workers/
      app.py
      tasks.py
      mail.py
      notifications.py
      billing.py
    http/
      dependencies/
        authentication.py
        cache.py
        client.py
        cookies.py
        forms.py
        language.py
        query.py
      responses/
        cookies.py
        sse.py
      middleware.py
      frontend.py
      exception_handlers.py
      openapi.py
      observation.py
    routers/
      common/
        requests.py
        responses.py
        types.py
      v1/
        registration.py
        sign_in.py
        oauth.py
        session.py
        account_recovery.py
        my_account.py
        user_directory.py
        developer_access.py
        events.py
    main.py
  alembic.ini
  pyproject.toml
```

## 0.1.1) 디렉터리 책임

- `app/common/`은 공통 계약을 담당한다. 공용 자원은 각 구현체 옆의 `app/infrastructure/<resource>/provider.py`에서 공급한다.
  `app/infrastructure/`와 모듈별 `infrastructure/`가 외부 라이브러리를 호출한다.
- 모듈의 `__init__.py`는 비워 둔다. `module.py` 생성자에는 필요한 인터페이스만 선언한다.
  예를 들어 인증정보 모듈은 `CredentialRepository`, `PasswordHasher`를 선언한다.
  구현 클래스는 해당 `Protocol`을 직접 상속한다. 별도의 등록 코드가 필요 없다.
- `app/injection.py`는 첫 실행 시 각 모듈의 `module.py`, `infrastructure/`와 `app/infrastructure/*/provider.py`에서
  구현 클래스를 찾는다. 설정 스냅샷과 공용 자원은 인자가 없는 `provide_*` 함수의 반환 타입으로 식별한다.
  `@inject`는 공개 함수의 키워드 전용 인터페이스와 유즈케이스를 자동으로 연결한다.
  중복, 누락, 순환 의존성은 오류다. 모듈과 유즈케이스는 컨테이너를 호출하거나 구현체를 조립하지 않는다.
- `app/config/application.py`는 실행 모드와 공개 경로 등 앱 설정을 관리한다.
  `runtime.py`에서 프로세스별로 .env를 읽고 설정 객체를 조립한다. DB, Redis, 메일,
  Celery, 스토리지, 관측 도구, 실시간 연결 설정은 각 `app/infrastructure/<기능>/config.py`에 둔다.
  세션, 로그인 시도, OAuth, 인증 코드, 결제 설정은 각 모듈의 `infrastructure/config.py`에 둔다.
- 공통 공급자는 구현체에 필요한 설정만 전달하고 도메인 정책과 엔티티에 필요한 값을 주입한다.
  서비스, 라우터, 모델, 유즈케이스, 도메인은 환경 변수와 설정 객체에 직접 접근하지 않는다.
  앱과 워커의 시작 코드에서 필요한 설정을 연결한다. 관리 명령의 EMAIL과 ROLE은 CLI 입력이다.
  `app/main.py`에서 `app/http/middleware.py`의 경로 접두사 미들웨어와 `app/http/frontend.py`의 정적 파일 응답을 등록한다.
  라우터에서 `app/http/dependencies/`의 `CurrentUser`, `SessionUser`, `CurrentClient` 등을 매개변수 타입으로 선언한다. 인증은 Principal을 반환하고 FastAPI가 응답 모델을 적용한다. 쿠키 설정과 삭제는 `app/http/responses/`의 함수를 직접 호출한다.
  인증은 `app/http/dependencies/authentication.py`가 담당한다. HTTP 코드는 라우터, 모듈, 인프라를 직접 참조하지 않는다. SSE 스키마는 main에서 OpenAPI 등록 시 전달한다.

- 공통 인프라 및 진입점
1. `app/main.py`에서 앱 생명주기를 관리한다.
2. `usecases/health/get_readiness.py`와 관리자 상태 조회는 `DependencyProbe` 인터페이스로 DB와 Redis를 확인한다.
3. `app/infrastructure/observability/`에서 로깅, 메트릭, 추적과 연결 검사를 구현한다.
4. `app/infrastructure/mail/provider.py`와 `app/infrastructure/celery/provider.py`가 인프라 설정으로 공용 전송 객체를 구성한다.
   알림 어댑터는 `MailTransport`와 `TaskPublisher` 인터페이스를 선언한다.
   모듈은 활성화 여부, 기본 URL, 브랜드명과 만료 시간만 받으며 SMTP나 브로커 설정을 읽지 않는다.
5. `app/http/openapi.py`에서 HTTP 오류 응답과 OpenAPI 모델을 정의한다.
6. 구독과 발행은 `app/infrastructure/realtime/`에서 처리하고 `app/http/responses/sse.py`에서 SSE 응답을 만든다.
7. `app/workers/`는 워커 실행을, `app/modules/notification/infrastructure/`는 작업 구성과 메일 렌더링을 담당한다.
8. router/usecase/module 전역에 `os.getenv(...)` 직접 사용 분산 금지

- 공통 자원과 초기화
1. `app/infrastructure/database/`는 ORM 기반 클래스, 엔진, 세션 팩토리와 마이그레이션 실행을 담당한다.
2. `app/infrastructure/redis/`는 첫 요청에 연결을 검증하고 클라이언트 하나를 공유하며 실패한 연결을 닫는다.
3. `app/infrastructure/database/provider.py`와 `app/infrastructure/redis/provider.py`에서 공통 자원을 연결한다. 어댑터, 워커, 명령은 공통 공급자를
   재사용하고 세션은 작업별로 분리한다. 공통 인프라는 모듈, 서비스, 모델, app.main을 참조하지 않는다.
4. `app/main.py`는 앱 시작과 종료를 담당한다. DB 종료가 실패해도 Redis를 닫는다.
   개발용 초기 계정은 각 FastAPI 앱의 상태로 관리한다.

- `app/modules/<domain>/infrastructure/schema.py`
1. SQLAlchemy 테이블과 쿼리는 모듈 인프라에 두고 Alembic에서 각 스키마를 명시적으로 등록한다. User는 사용자와 역할 변경 이력, Identity·Credential·API Key는 각자 로그인 수단·비밀번호·API 키 테이블을 담당한다. 사용자 삭제 시 외래 키 규칙으로 연관 데이터를 삭제한다.
2. 프로필 사진 저장소는 사용자 테이블에서 필요한 컬럼만 직접 매핑한다. 사진 버전 비교와 커밋 여부가 불분명한 경우의 복구 절차를 유지한다. 다른 모듈의 리포지토리를 참조하지 않는다.
3. 유즈케이스가 프로필과 비밀번호 유무, 로그인 수단을 조합한다. 개발용 초기 계정과 로그인 정보, 환영 알림은 같은 트랜잭션에 저장한다. 운영자 권한 변경 시 마지막 관리자 보호와 감사 기록을 유지한다.
4. Pydantic 모델은 해당 라우터의 엔드포인트 위에 선언한다. 공용 HTTP 모델은 `app/routers/common/`에서 요청, 응답(`PageResponse` 포함), 공용 필드 타입으로 나눈다. 사용자 도메인에서 프로필 위치 코드 목록과 라이선스, 검증 정책을 관리한다. 아키텍처 검사는 삭제된 서비스와 모델 패키지 참조를 차단한다.

단일 모듈에서만 사용하는 값 객체는 해당 모듈의 도메인에 둔다. Password는 `credential/domain/password.py`, Nickname은 `user/domain/nickname.py`에서 관리한다. 여러 모듈이 같은 규칙을 공유하는 값 객체만 `common/domain`에 둔다. User, Identity, Billing은 `common/domain`의 `Email` 값 객체를 공유한다. 결제 프로필 이메일은 결제사 호출 전에 검증한다. Credential은 가입, 로그인, 변경, 재설정 시 같은 `Password` 정책을 적용한다. 로그인 입력이 정책을 위반하면 해시 대조 전에 422를 반환한다. User는 가입과 프로필 수정 시 자체 Nickname 값 객체를 적용하고 프로필 지역을 검증한다. Pydantic은 유즈케이스 호출 전에 길이, 배열 크기, 인증 코드 형식을 검사한다. EmailInput에서 생성한 Email을 계정·결제 유즈케이스와 모듈에 전달하고 이메일 저장소에서 SQL 문자열로 변환한다. 결제 이메일만 앞뒤 공백을 제거한다. HTTP 핸들러는 422 오류에 유형, 위치와 메시지만 담고 입력값과 예외 문맥은 제외한다.

HTTP 요청과 모듈 직접 호출에 같은 규칙을 적용한다. User는 RegionCode와 KeyboardShortcuts로 지역 코드와 플랫폼별 단축키 충돌을 검사한다. VerificationCode는 앞자리 0을 유지하며 ASCII 숫자 6개만 허용한다. InquirySubject와 InquiryBody는 앞뒤 공백 제거 후 길이를 검사한다. Billing은 결제사 연결 전에 Address를 검증한다. HTTP 모델은 요청 구조를 검사하고 OpenAPI에 제약을 표시한다.

- `app/routers/`
1. HTTP 전송 계층만 담당 (요청 파싱, 응답 매핑, status/response 선언)
2. 공개 유즈케이스 호출 및 도메인 예외를 전역 앱 핸들러로 전파
3. 도메인 비즈니스 오케스트레이션 로직 포함 금지

- `app/usecases/` 및 `app/modules/`
1. 유즈케이스 생성자에 모듈 인터페이스를 선언한다. 각 모듈은 정책을 검증하고 자기 도메인의 리포지토리와 어댑터를 사용한다.
2. 관리자 라우터는 상태 조회와 두 데모 조회를 담당한다. 관리자 모듈에는 상태 점검, 데모 캐시, 가명 생성 인터페이스를 주입한다. 상태 점검은 요청별 스토리지와 공통 점검 기능을 사용한다.
3. User와 Identity가 한 트랜잭션에서 각각 필요한 열만 조회한다. 데모 정책은 캐시 저장 전에 식별자를 가명으로 바꾸고 날짜를 UTC 일 단위로 줄이며 연결 주소를 제거한다. 검색은 가명에만 적용한다.
4. 동시 요청은 프로세스별 30초 캐시를 공유한다. 조회 전후에 데모 활성 여부를 확인하고 앱 시작과 종료 시 캐시를 비운다.

- `app/http/responses/cookies.py`에서 갱신 쿠키 이름, 설정과 삭제를 담당한다. 조회용 `dependencies/cookies.py`는 이름 계산 함수 `refresh_cookie_names`만 가져온다.
- `app/cli/`에 역할 관리, 알림 복구, OpenAPI 내보내기 명령을 둔다.

- `app/usecases/startup/` 및 `app/usecases/health/check_billing_connection.py`
1. 서버 시작 시 마이그레이션 전에 결제 설정과 읽기 권한, 등록된 포털과 가격을 검증한다. 결제사 어댑터가 비활성 모드 처리, 연결 정리, 민감한 정보를 제외한 오류 안내를 맡는다.
2. 관리자 상태 조회는 결제 카탈로그 설정과 캐시된 연결 점검 결과를 사용한다. 시작 검증과 상태 점검 모두 Checkout 세션을 최대 한 건 읽는다. 상태 점검에서는 포털과 가격을 조회하지 않는다.

- `app/usecases/billing_webhook/`
1. 결제 모듈이 본문을 256 KiB로 제한하고 서명과 운영 모드를 검증한 뒤 고객의 사용자 ID를 조회한다. 사용자 모듈에서 활성 계정이 확인된 경우에만 구독을 갱신한다.
2. 이메일이 꺼져 있어도 구독을 동기화한다. 결제사가 확인한 변경만 알림함과 이메일 발송함에 기록한다. 재시도 때 같은 키를 쓰고 새 알림만 실시간으로 발행한다.

- `app/usecases/billing_invoices/`와 `app/usecases/billing_portal/`
1. Billing 모듈은 청구서 목록의 커서와 각 항목, 상세 조회 결과의 고객 ID와 운영 모드를 확인한다. 연결된 고객이 없으면 빈 목록을 반환한다.
2. 서버 시작과 세션 생성 시 같은 포털 설정 검증을 사용한다. 고객 ID, 복귀 URL과 재시도 키는 서버가 결정한다. 구독 변경과 취소는 구독 유즈케이스에서 처리한다.

- `app/usecases/billing_subscription/`와 `app/modules/billing/`
1. 구독 라우터는 현재 요금제 조회, 결제 시작, 결제 상태 조회, 요금제 변경을 각각 유즈케이스에 위임한다. 결제 재시도 시 고객과 운영 모드별로 DB에 저장한 예약을 재사용한다.
2. 저장된 구독 상태가 없으면 고객 행을 잠근 뒤 다시 확인한다. 웹훅과 정기 동기화 작업은 결제 모듈의 `sync_subscription`을 호출해 같은 잠금 안에서 결제사의 최신 상태를 반영한다.
3. 구독 엔티티는 요청 버전과 변경 시점을 검증한다. 변경 충돌 시 잠금을 해제한 뒤 상태를 다시 조회한다. 동기화가 실패하면 기존 상태를 유지한다.
4. Celery는 `reconcile_subscriptions` 유즈케이스를 호출한다. 결제 모듈이 대상 선정과 고객별 실패 처리를 맡고, 결제 리포지토리가 현재 운영 모드의 고객만 조회한다.

- `app/usecases/billing_account/`와 `app/modules/billing/`
1. 결제 수단 등록 세션, 카드 등록, 결제 수단 관리, 고객 정보 조회·수정을 여덟 개 유즈케이스로 처리한다. 인증된 사용자로 고객을 식별한다. 모듈은 소유권, 운영 모드, 등록 완료 여부와 삭제 시 구독의 기본 결제 수단을 확인한다.
2. SQL 어댑터는 외부 호출 전에 재시도 키를 커밋하고 고객 ID를 최초 한 번만 연결한다. 변경 작업은 구독 관리와 같은 고객 행을 잠근다. 결제 테이블 두 개의 매핑은 모듈 인프라에 둔다.

- `app/usecases/billing_catalog/`와 `app/modules/billing/`
1. 결제 설정과 요금제 조회 라우터는 공개 유즈케이스를 호출한다. 두 API 모두 인증이 필요하고 캐시를 금지한다. 결제가 비활성화되었거나 설정이 유효하지 않으면 결제 세션을 열지 않고 빈 요금제 목록을 반환한다.
2. Billing 모듈은 통화, 운영 모드, 정기 결제 조건을 검증한다. 서버 시작, 결제, 요금제 변경에도 같은 가격 정책을 적용한다.
3. `PaymentProvider`를 주입하고 `PaymentSession`의 연산을 사용한다. Billing 인프라만 Stripe SDK를 가져오고 클라이언트 종료와 SDK 예외 변환을 담당한다.

- `app/usecases/inquiry/`와 `app/modules/inquiry/`
1. User 모듈은 요청자 정보를 일괄 조회하고 활성 관리자 ID를 제공한다. Inquiry 모듈은 문의 접근 범위, 중복 요청, 답변 제한과 알림 수신 대상을 결정한다.
2. 문의 변경과 알림함 기록은 한 트랜잭션에서 저장하고 커밋 후에만 실시간 이벤트를 발행한다.

- `app/usecases/inbox/`와 `app/modules/inbox/`
1. 알림함 라우터는 요청과 응답 타입을 직접 선언하고 공개 유즈케이스를 호출한다.
2. `infrastructure/schema.py`는 기존 테이블을 매핑한다. 저장소는 소유자별로 삭제되지 않은 알림만 조회·변경하며 삭제 시 중복 방지 키를 보존한다.
3. 가입과 문의는 기존 트랜잭션에 알림을 기록한다. 결제 웹훅은 중복을 확인해 저장하고 커밋된 새 알림만 실시간으로 알린다. 읽음과 삭제도 커밋 후에 발행한다.

- `app/infrastructure/realtime/`
1. SSE 전달을 위한 실시간 전송 프리미티브
2. 시스템 이벤트 스키마(`connected`, `ping`) + 브로커 fan-out(`publisher.py`) + 스트림 heartbeat 루프(`stream.py`) 구성
3. 각 모듈의 `domain/events.py`에서 이벤트 이름을 정의한다.
4. 이벤트 라우터는 인증된 계정 ID를 `usecases/events/stream_events.py`에 전달한다. 발행과 SSE 구독은 `infrastructure/realtime/provider.py`에서 공급하는 `EventBus`를 사용한다.

- `app/http/dependencies/authentication.py`
1. auth/session/API-key 컨텍스트 해석용 DI 진입점
2. 라우터에 request-scope 의존 객체 제공
3. 의존성 wiring에 집중하고 피처 비즈니스 워크플로 임베딩 방지
4. RBAC 가드(예: admin 전용 의존성)를 중앙화하여 라우터 중복 역할 체크 방지

- `app/static/`
1. 모놀리식 배포 모드에서 프론트 정적 아티팩트 위치
2. `app/main.py`에서 `app/static/dist`를 마운트하여 SPA 자산 직접 제공 가능
3. 비 API HTML 요청은 SPA fallback으로 `index.html` 라우팅 가능

## 0.2) DB 애플리케이션 구조 (Alembic 포함)

- 런타임 애플리케이션 경로:

1. `app/infrastructure/database/session.py`에서 DB 엔진/세션 팩토리 초기화
2. `app/modules/<domain>/infrastructure/schema.py`에서 SQLAlchemy 모델/스키마 메타데이터 정의
3. 모듈은 자체 리포지토리 인터페이스로 저장소에 접근한다.

- 마이그레이션/버저닝 경로:

1. `alembic/env.py`에서 메타데이터 및 마이그레이션 컨텍스트 로드
2. `alembic/versions/*.py`에 버전 마이그레이션 스크립트 저장
3. `alembic.ini`에서 Alembic 런타임 동작 설정

- 역할 분리:

1. Alembic: 스키마 이력 및 통제된 마이그레이션 워크플로
2. 앱 런타임 DB 계층: 요청 시점 읽기/쓰기 연산

```mermaid
flowchart TD
    A[Module schema] --> B[Alembic Revision alembic/versions/*.py]
    B --> C[Alembic Upgrade]
    C --> D[Database Schema]
    E[App Runtime app/infrastructure/database/session.py] --> D
    F[Modules] --> G[Repositories]
    G --> E
```

## 0.2.1) 모놀리식 정적 서빙 구조

- 이 프로젝트는 백엔드와 빌드된 프론트엔드를 함께 제공하는 모놀리식 서빙 모드를 지원합니다.
- 정적 아티팩트 기대 경로:
1. `src/backend/app/static/dist/`
- 모놀리식 모드 런타임 동작:
1. 백엔드는 `app/static/dist`를 static root로 마운트
2. 자산 파일은 마운트된 디렉터리에서 직접 제공
3. SPA 라우트(HTML accept 헤더를 가진 비 API 경로)는 `index.html` fallback 반환 가능
- 운영 참고:
1. `app/static/dist`에 프론트 빌드 결과가 없으면 static 마운트/fallback을 건너뜀

### 계정 요청 경계

`routers/v1/<작업>.py`는 `usecases/<작업>`의 공개 함수에 검증한 필드 값을 전달합니다. 가입, 비밀번호 로그인, OAuth, 세션 관리, 계정 복구, 내 계정, 사용자 조회, API 키 관리가
각 경계입니다. 유즈케이스의 `__init__.py`는 비워 둡니다. `from app.usecases.sign_in.login import login`처럼 기능 파일에서 공개 함수를 직접 가져옵니다. 입력 생성과 실행은 기능별 파일에서 담당합니다. 실행 시 타입 선언에 따라 모듈을 자동으로 연결합니다. 세션 모듈이
세션 ID를 발급하며 갱신 정보 중 하나라도 쿠키를 사용하면 CSRF 검증을 요구합니다.
인증 가드는 `request_access`, 개발 계정 초기화는 `startup`을 사용합니다.
이 경계에서는 아래 기존 서비스 규칙 대신 유즈케이스가 흐름을 조율합니다.
저장소, 서비스, 모듈, 앱 상태와 ORM을 라우터가 직접 참조하지 않습니다.
FastAPI가 라우터의 `response_model`에 선언된 공개 필드만 응답에 포함합니다. 유즈케이스는 라우터와 Pydantic을 참조하지 않습니다.
`responses=error_responses(action)`으로 오류를 선언합니다. 토큰과 API 키를 모두 허용하면 `auth="user"`, 토큰만 허용하면 `auth="session"`을 사용합니다. Swagger는
`/docs/openapi.json`에서 상태별 예시를 보여 주고 생성용 `/openapi.json` 계약은 유지합니다.

## 0.3) 요청 처리 흐름

```mermaid
flowchart LR
    R[Router] --> U[Use case] --> M[Module]
    M --> P[Repository] --> D[(DB)]
    M --> A[Adapter] --> X[Provider]
```

## 관계형 저장소 책임 경계 (필수)

- 유즈케이스/모듈/라우터/인증 의존성은 DB 세션을 획득하거나 전달받아 관계형 CRUD·트랜잭션 메서드
  (`add`, `get`, `execute`, `scalar`, `scalars`, `delete`, `flush`, `refresh`,
  `commit`, `rollback`, `begin`)를 실행하면 안 됩니다. 이를 위한 세션 팩토리,
  SQL/쿼리 빌더, SQLAlchemy 예외, DB 드라이버의 유즈케이스 및 모듈 로직 내 import도 금지합니다.
  별칭이나 헬퍼를 통한 우회도 같은 규칙을 적용합니다.
- SQL 조건·조인·정렬·페이징·잠금·ORM 저장 속성 대입은 모듈 인프라의
  리포지토리가 담당합니다. 모듈은 업무 입력을 전달하고 결과를 사용하며,
  쿼리를 모듈 내부 메서드로 옮기는 것은 책임 분리가 아닙니다.
- 트랜잭션은 리포지토리가 소유합니다. 일관성에 필요한 리포지토리 잠금 컨텍스트가
  외부 연동 호출을 감쌀 수 있지만 DB 세션을 노출하면 안 됩니다. 스냅샷 저장도
  리포지토리가 담당하며 원자적 삭제/outbox·CAS·커밋 결과 불명확 시 보상을 유지합니다.
- DB 오류는 기존 도메인 코드와 원인 체인을 보존해 변환합니다. 서비스가 보상을
  결정해야 하면 DB 구현과 무관한 리포지토리 오류를 사용합니다. 커밋 실패가
  롤백 완료를 뜻하지는 않습니다.
- 유즈케이스는 흐름을 조율하고 모듈에서 업무 정책을 검증합니다. 리포지토리는 트랜잭션 불변조건,
  소유권 조건, 원자적 다중 테이블 작업을 처리할 수 있지만 서비스를 호출하거나
  메일·실시간 이벤트·외부 연동을 실행하면 안 됩니다.
- Redis는 이 관계형 경계에서 제외합니다. 인프라 헬스 프로브는 infrastructure/observability에 두며
  관리자용 엔진 메타데이터 확인은 관계형 CRUD에 해당하지 않습니다.
- 구현 전과 완료 시 수동으로 이 경계를 리뷰합니다. 기존
  `backend-architecture-check`는 문서화된 import 경계만 검사하므로 통과가 이 규칙을
  보장하지 않습니다. 이번 변경에서는 새 자동 검사·테스트를 추가하지 않습니다.

### 모듈로 전환한 인증 흐름

API 키, OAuth 로그인, 이메일 회원가입, 인증·재발송, 비밀번호 로그인(두 요청 형식), 비밀번호 변경·재설정, 인증 코드 발급·검증, 회원 탈퇴, 세션 갱신, 로그아웃, 계정 토큰 정리에 아래 저장소 경계를
적용한다. 그 외 기능은 기존 규칙을 따른다.

- 모듈 공개 계약에는 표준 라이브러리만 사용한다. User는 UserInfo를 반환한다.
  Credential은 기존 해시를 모듈 내부에 보관하고 어댑터에서 해싱과 검증을 스레드로 넘긴다.
  인증 코드 소비와 세션 갱신 권한 폐기 후 같은 트랜잭션에서만 준비된 조건부 변경을 호출한다.
- Credential의 StoredPasswordHasher는 Argon2 해시를 생성하고 기존 Argon2와 bcrypt 해시를
  검증한다. 해시 라이브러리는 어댑터에서만 사용하며 작업은 이벤트 루프 밖에서 실행한다.
- Verification은 비밀번호 변경·회원 탈퇴 인증 코드를 관리한다. EmailCodePolicy에서 만료 시간,
  재발송 간격과 요청·실패 한도를 정한다. Redis 어댑터는 주입된 비밀키로 용도·사용자·난수·코드를
  묶은 HMAC을 저장한다. 사전 확인 시 만료 시간을 유지하고 최종 사용 시 원자적으로 소비한다.
- 비밀번호 변경 코드 발급에는 기존 비밀번호가 필요하다. 두 인증 코드 모두 수신자 조회
  트랜잭션 완료 후 발급·발송한다. 사전 검증은 SQL 트랜잭션 없이 Verification에서 처리한다.
- DeleteAccount는 이메일 확인 후 코드를 소비한다. User는 역할 변경과 같은 잠금을 획득해
  이메일을 다시 확인하고 마지막 활성 관리자를 보호한다. Billing은 자체 결제 이력을 조회한다.
  Notification은 계정 삭제와 같은 트랜잭션에 암호화된 알림을 저장한다. 커밋 후 my_account 유즈케이스가
  ProfilePhotoModule을 통해 최종 사진을 정리하고 토큰을 폐기한 뒤 알림 발송을 요청한다.
  DB 롤백으로 이미 사용한 인증 코드를 복원할 수 없다.
- StartOAuthLogin은 DB 세션 없이 공통 Redis를 사용한다. CompleteOAuthLogin은 외부 요청 전에
  GETDEL로 state를 한 번만 소비하고 공급자가 일치하는지 확인한다. HTTP 어댑터가 코드를
  교환하고 프로필을 조회한다. OAuth는 검증된 이메일만 허용하며 GitHub의 검증된 기본 주소를
  우선한다. Identity에서 공급자 식별자를 먼저 찾고, 연결이 없으면 User에서 이메일로 활성
  계정을 찾거나 인증된 계정을 만든다. 소셜 계정 연결, 로그인 기록, 신규 가입자의 환영 알림은
  함께 커밋한다. 이후 신규 가입자에게만 환영 메일을 요청하고 갱신 세션을 저장한다.
  콜백 실패 시 기존 리다이렉트를 유지하며 다시 로그인하려면 새 state가 필요하다.
- Bearer 토큰이 있으면 get_current_token_user가 request_access를 통해 AuthenticateUser를 실행한다.
  Session은 첫 SQL 조회 전에 JWT를 검증한다. User가 활성 계정을 조회하고 Credential은
  해시를 불러오지 않고 비밀번호 등록 여부를 확인한다. Identity는 연결된 공급자 목록을 반환한다.
  세 모듈은 같은 트랜잭션에서 조회한다. 유효하지 않은 토큰은 401, 없거나 비활성화된 계정은
  404를 반환한다. 토큰이 없는 요청은 의존성에서 처리한다.
- request_access는 Authorization 모듈에 실행 환경별 Bootstrap 검사 여부를 묻는다.
  개발 환경에서는 추가 트랜잭션을 열지 않는다. 운영 환경에서는 AuthorizeAccount가
  Identity 모듈을 통해 Bootstrap 계정 여부를 조회하고 Authorization 모듈이 해당 계정을
  403 INSUFFICIENT_ROLE로 차단한다. Bearer 토큰은 인증 직후에, API 키는 복수 인증
  수단의 소유자 일치 검사 후에 접근 권한을 확인한다.
- Bearer 토큰과 API 키가 모두 인증되면 VerifyCredentialOwners가 두 사용자 ID를
  Authorization 모듈에 전달한다. 역할 검사 전에 추가 조회 없이 ID를 비교하고
  소유자가 다르면 403 API_KEY_USER_MISMATCH를 반환한다.
- API 키 발급, 목록 조회, 상태 변경, 삭제, 인증은 각각 별도 유즈케이스에서 처리한다.
  NewAPIKey.issue는 키 생성 전에 APIKeyName으로 이름을 검증한다.
  앞뒤 공백을 제거한 뒤 1~100자로 제한하고 대소문자, 기호, 내부 공백은 유지한다.
  NewAPIKey.issue는 키 접두사와 공개 길이도 적용한다. APIKeyGenerator 구현체인
  SecureAPIKeyGenerator가 난수를 생성한다. 발급과 인증에는 APIKeyHasher 구현체인
  HMACAPIKeyHasher를 주입해 기존 비밀키로 HMAC-SHA256을 계산한다. 원문은 발급 응답에만 담는다.
- AuthenticateAPIKey는 만료·비활성화 여부를 확인하면서 사용 횟수를 원자적으로 갱신한다.
  같은 트랜잭션에서 소유자의 활성 상태, 비밀번호 등록 여부와 연결된 공급자를 조회한다.
  활성 소유자가 없으면 사용 기록도 롤백한다. 이후 기존 복수 인증 수단 검사와 역할 검사를
  수행한다. 상태 변경과 삭제는 키 ID와 소유자 ID를 함께 확인한다. 모듈에서 유즈케이스로
  전달하는 사용자와 키 정보는 공개 계약인 UserInfo와 APIKeyInfo로 제한한다.
- Session 토큰 제공자가 액세스 토큰 발급·검증과 세션 ID 생성을 담당한다.
  JWT 라이브러리는 Session 인프라에서만 사용한다.
- RefreshToken은 세션 인증과 활성 사용자 조회 후 기존 토큰과 로그인 유지 설정을 보존하며
  만료 시간을 갱신한다. Session은 쿠키 CSRF와 소유자를 검증한다. Redis는 갱신 직전에
  저장된 세션을 다시 비교해 로그아웃한 세션이 복구되지 않도록 한다.
  Logout은 사용자의 모든 세션을 해제한다. Redis만 사용하는 작업은 DB 세션을 열지 않는다.
- Verification은 이메일 인증과 비밀번호 재설정 링크의 키·유효기간을 각각 관리한다.
  최신 링크만 한 번 사용할 수 있도록 원자적으로 처리한다. 계정 삭제 후에는
  ClearAccountTokens가 두 모듈을 호출해 토큰을 정리한다.
- ResendVerificationEmail과 RequestPasswordReset은 Identity에서 이메일 로그인 수단을 조회한다.
  User는 활성 계정만 선택하고 인증 메일 재발송 시 이미 인증된 계정을 제외한다.
  두 요청 모두 발송 대상 여부를 응답에 노출하지 않는다. 커밋 후 발송 대상에 한해
  Verification이 링크용 토큰을 발급하고 Notification이 메일을 요청한다.
- VerifyEmail은 링크를 소비하고 조건부로 인증 상태를 변경한다. 커밋 후 환영 메일을
  요청하며 발송 실패가 인증 결과에 영향을 주지 않는다. ResetPassword는 링크를 소비하고
  활성 계정을 확인해 기존 비밀번호를 갱신한 다음 커밋 후 세션 갱신 권한을 폐기한다.
  DB 롤백으로 링크를 복구할 수 없고 커밋 후 Redis 오류로 비밀번호 변경을 되돌릴 수 없다.
  메일 큐 호출과 링크 구성은 Notification 어댑터에서 담당한다.
- login_attempt는 계정·세션과 별개로 IP별 비밀번호 로그인 실패를 제한한다.
  Redis는 첫 실패부터의 유효 시간과 횟수를 저장하고 도메인 정책은 남은 시도 횟수를 계산한다.
  로그인에 성공하면 카운터를 초기화한다.
- 실행 시 모듈 인터페이스와 어댑터 구현체를 자동으로 연결한다.
  트랜잭션 실행기는 유즈케이스와 입력값을 받아 실행한다. SQL 리포지토리는 주입된 current_session을
  호출해 같은 작업의 세션을 공유한다. 실행기는 after_commit 전에 세션 연결을 해제한다.
  Bootstrap은 앱 시작과 종료만 담당한다.
  모듈 간 동작은 유즈케이스가 조율한다. 다른 모듈 참조와 업무 코드의 구현체 참조를 금지한다.
- 모듈은 자체 계약과 구현체를 소유한다. SQL 어댑터는 기존 매핑 중 자기 도메인의 행만 사용한다.
  Redis 어댑터는 필요할 때 공용 클라이언트를 얻고, 메일 어댑터는 기존 큐를 사용한다. 모듈에서 풀을 새로 등록하지 않는다.
- 인프라의 트랜잭션 실행기가 시작, 롤백, 커밋을 관리한다. 가입 시 사용자, 비밀번호, 인증 수단,
  환영 알림을 함께 저장한다. 인증 메일 요청과 로그인 세션 저장은 커밋 성공 후 실행한다.
  이 외부 작업의 실패로 DB가 롤백되지는 않는다.
- 유즈케이스는 공개 동작을 조합한다. UserModule.get_by_id는 사용자의 존재 여부를 확인하고
  엔티티의 활성 상태 검증을 거쳐 UserInfo를 반환한다. 로그인은 비밀번호 확인 후 이메일 인증 상태를
  판단하며 미등록·비활성 계정도 실패 횟수에 포함한다. 가입 정보와 비밀번호는 HTTP 경로 밖에서도
  도메인 정책으로 검증한다.
- 비밀번호 변경과 재설정에 잠금이 적용되는 조회 구현을 주입한다. 변경 시 같은 트랜잭션에서 기존 해시를 기준으로
  변경을 준비하고 인증 코드를 소비한 뒤 세션 갱신을 차단하고 변경을 실행한다.
  Redis 장애 시 변경을 중단한다. 이후 DB 저장이 실패해도 코드 소비와 세션 무효화는 되돌리지 않는다.
- 라우터의 예외 핸들러가 모듈 예외를 기존 인증 오류로 변환한다. 구조 검사는 import 경계와 유즈케이스 예외 처리
  금지를 확인한다. 실제 SQL과 외부 작업 순서는 수동 검토한다.

## Router/Service 인터페이스 리뷰 (필수)

책임 경계 위반과 일관성 관례를 구분합니다. 유틸 호출이나 프레임워크 타입 사용만으로
새 서비스가 필요하다고 판단하지 않습니다.

### 필수 책임 경계

- `app/main.py`를 포함한 모든 요청 진입점을 확인합니다. 사용자 조회·인증/세션 발급·
  외부 연동 판단을 조합하는 업무 흐름은 유즈케이스 또는 기존 서비스가, HTTP 파싱과 응답 구성은 핸들러가 담당합니다.
- 라우터는 난수 세션 ID 생성, 쿠키, 언어/헤더 파싱, URL 구성, 로깅, 에러 응답 빌더처럼
  순수 기술/전송 유틸을 직접 사용할 수 있습니다. 이를 감싸기 위한 전달 서비스는 만들지
  않습니다. 공통 코드 참조 여부는 디렉터리 이름이 아니라 수행하는 책임으로 판단합니다.
- `app/http/dependencies/authentication.py`의 가드는 인증된 사용자의 역할과 필요한 권한을 request_access를 통해
  `AuthorizeUser`에 전달합니다. Authorization 모듈은 관리자에게 `admin_access`를,
  관리자와 매니저에게 `directory_read`를 허용합니다. 저장소 조회 없이 판정하며
  등록되지 않은 권한은 거부합니다.
- 관리자가 타인의 문의를 조회/답변할 수
  있는지 같은 기능별 접근 판단은 기능 모듈 또는 공통 권한 의존성이 담당합니다.
  라우터에서 특권 접근 여부를 결정하지 말고 인증된 사용자를 전달합니다. 본인/관리자
  목록처럼 서로 다른 라우트의 고정 조회 범위는 명시적인 유즈케이스 입력으로 유지할 수 있습니다.
- 다른 서비스의 기능은 공개 유스케이스 메서드 또는 공통 기술 유틸/어댑터로 재사용합니다.
  다른 서비스의 private 메서드/provider client를 직접 호출하지 않습니다. provider의
  timeout·오류 변환·현재 상태/소유권 확인을 해당 연산에 유지하며 SDK client 노출로 대신하지 않습니다.
- 계정과 API 키 라우터는 같은 이름의 유즈케이스 패키지와 공개 데이터 계약만 사용합니다.
  요청에서 쿠키와 헤더를 읽고 유즈케이스 입력으로 전달합니다. 모듈에서 예외를 발생시키고
  공통 핸들러에서 HTTP 오류와 OAuth 실패 리다이렉트를 처리합니다.
  시작/worker
  인프라 실패를 무조건 HTTP 도메인 실패로 바꾸지 않습니다. 관계형 저장은 위의 별도 필수
  리포지토리 경계를 따르며 Redis는 해당 경계에서 제외합니다.

### 일관성 관례

- 모듈은 안정적인 오류 코드를 가진 `DomainError`를 사용한다. 외부 공급자의 상태 및 이벤트 문자열과 구분한다.
- 라우트 응답 선언과 HTTP 응답에는 FastAPI status 상수를 사용합니다.
- 코드 발급과 응답 메타데이터가 같은 정책을 표현하면 만료/재요청 시간에 이름 있는
  공유 상수를 사용합니다. 리터럴 중복을 없애기 위해 새 서비스/결과 DTO를 만들거나
  의미가 다른 정책값을 하나로 합치지 않습니다.
- 리뷰와 worklog는 확인된 책임 위반·일관성 정리·허용된 기존 설계를 구분합니다.
  구조 변경에는 구체적인 이유를 기록하며 선호만으로 결함이라 판단하지 않습니다.
  수동 하네스 규칙이며 이 정책을 위한 새 자동 검사나 테스트 요구는 추가하지 않습니다.

## 0.4) 실시간 이벤트 프로젝트 패턴

- 규칙:
1. 구독과 발행은 `app/infrastructure/realtime/`에서 처리하고 `app/http/responses/sse.py`에서 SSE 응답을 만든다.
2. 도메인 소유 실시간 이벤트 타입은 `app/modules/<domain>/domain/events.py`에 배치
3. 유즈케이스는 이벤트 발행 인터페이스를 사용한다.
4. 라우터에서 실시간 이벤트 enum을 직접 정의/소유하지 않음

```mermaid
flowchart LR
    A[Events router] --> B[Events use case] --> C[Stream]
    C --> D[EventBus]
    E[API key / Inbox] --> F[Publisher] --> D
    D --> G[Redis]
```

## 0.5) 백엔드 런타임 루프

백엔드 동작을 추가하거나 변경할 때 다음 루프를 기본 확인 항목으로 사용합니다. 해당하지 않는 루프는 “해당 없음”으로 볼 수 있지만, 커밋 전에 이유가 명확해야 합니다.

### 0.5.1) Request Lifecycle 루프

새 API 동작은 다음 경로를 따라야 합니다.

1. 요청은 `app/routers/v1/*`로 진입
2. auth/session/request context는 `app/http/dependencies/authentication.py`를 통해 해석
3. 라우터는 해당 공개 유즈케이스를 호출
4. 모듈은 관계형 읽기/쓰기를 리포지토리에 요청하고 DB 세션과 트랜잭션은 리포지토리가 소유
5. 모듈은 도메인 결과를 반환하거나 도메인 예외를 발생
6. 라우터/전역 핸들러는 결과 또는 에러를 HTTP 응답으로 매핑

라우터가 서비스 오케스트레이션, 직접 DB 정책, 임의 에러 응답 생성을 포함해 이 루프를 우회하면 안 됩니다.

### 0.5.2) Domain Event 루프

백엔드 변경이 즉시 HTTP 응답 밖에서도 반영되어야 한다면 domain event 루프를 사용합니다.

1. 서비스가 상태를 변경하는 도메인 액션 완료
2. 서비스가 realtime broker 경로를 통해 타입이 있는 도메인 이벤트 발행
3. realtime transport가 이벤트를 직렬화하고 스트리밍
4. 프론트엔드 realtime hook이 이벤트를 소비하고 영향을 받는 상태를 refresh 또는 update

라우터에서 transport-specific 이벤트를 직접 발행하지 않습니다. 이벤트 이름과 payload는 `app/modules/<domain>/domain/events.py` 아래에서 도메인 단위와 타입을 유지합니다.

### 0.5.3) Background Task 루프

느리거나, 재시도 가능하거나, HTTP 응답 전에 완료될 필요가 없는 작업은 background task 루프를 사용합니다.

1. 요청 처리 또는 도메인 서비스가 필요한 최소 payload로 task enqueue
2. worker 소유 서비스가 side effect 실행
3. 실패는 worker/service 경계에서 logging 및 정규화
4. 호출자가 후속 상태를 알아야 하면 완료/실패를 status update, domain event, observable log로 노출

queued task가 retry와 실패 동작을 더 명확하게 만들 수 있다면 장시간 외부 호출을 request handler 안에 숨기지 않습니다.

## 1) 포맷팅 및 린팅 (Ruff 우선)

- `src/backend/pyproject.toml`은 백엔드 툴링/의존성 설정의 단일 기준입니다.
- 기본 백엔드 패키지/런타임 워크플로는 `uv`를 사용합니다.
- `pyproject.toml`과 lockfile 변경은 같은 변경셋에서 동기화되어야 합니다.
- 파이썬 스타일의 단일 기준은 Ruff입니다.
- 자동 수정·포맷팅이 필요하면 `make backend-format`을 사용하고 diff를 확인해 무관한
  변경을 보존합니다. 이미 통과하는 코드에 수정 명령을 반드시 실행할 필요는 없습니다.
- 커밋 전 루트 `make verify-plan` / `make verify`가 필요한 린트·포맷 검사·아키텍처·
  테스트·계약을 선택합니다. `notes/verification.md`를 따르며 개별 명령으로 계획을 축소하지 않습니다.

- 라인 길이 및 포맷팅 동작은 `src/backend/pyproject.toml`의 Ruff 설정을 따릅니다.
- `black`/`isort` 섹션이 있더라도 Ruff 명령을 기본 워크플로로 사용합니다.

## 2) 타입 애노테이션 규칙

- 내장 파이썬 타입 문법을 우선 사용합니다.

1. `list[str]`, `dict[str, int]`, `set[str]`, `tuple[int, str]`
2. Optional은 `X | None`
3. Union은 `A | B`

- `typing.List`, `typing.Dict`, `typing.Optional`, `typing.Union` 사용 금지
- `Any`, `Literal`, `Annotated`, `TypeAlias`는 꼭 필요한 경우에만 사용
- 공개 함수(router 핸들러, 공개 service 메서드, 공개 util 함수)는 반환 타입 선언 필수
- private service 메서드도 가능하면 타입 선언 권장

## 3) 필수 레이어링 패턴 (Router -> Service -> Repository -> DB)

- 비즈니스 요청 흐름은 다음 순서를 따릅니다. 순수 기술/전송 엔드포인트와 허용된
  어댑터는 위 라우터/서비스 경계 규칙을 따르며 전달만 하는 서비스를 추가하지 않습니다.

1. Router: HTTP 전송 계층만
2. Service: 비즈니스 로직과 오케스트레이션
3. Repository: 관계형 쿼리·수정·트랜잭션·DB 오류 변환
4. 유틸/Redis/외부 API: 서비스가 조합하는 별도 실행 의존성

- Router 규칙:

1. 요청/응답 스키마 매핑, 쿠키/헤더, 응답 선언만 처리
2. 비즈니스 로직, 복잡한 도메인 분기, DB 직접 접근 금지
3. 서비스 메서드 호출 후 도메인 예외는 등록된 예외 핸들러로 전파

- Service 규칙:

1. 도메인 비즈니스 규칙의 단일 소유자
2. 리포지토리/Redis/외부 API 연산을 최종 비즈니스 결과로 조합
3. 복잡도는 private 메서드(`_...`)로 분해

- Util 규칙:

1. 여러 서비스에서 쓰는 재사용 헬퍼 배치
2. 비밀번호 해싱, 인증 코드 해시, 토큰 처리는 각각 담당 모듈에서 관리
3. 서비스별 도메인 정책 결정은 util이 아닌 service private 메서드에 유지

## 4) 예외 모델링 규칙 (필수)

- 각 모듈의 `exceptions.py`에서 `app/common/exceptions.py`의 `DomainError`를 상속한다.
- `http/exception_handlers.py`의 `HTTP_ERRORS`에서 각 코드의 HTTP 상태, 기본 메시지와 OpenAPI 그룹을 정의한다.
- 유즈케이스는 `@errors`로 공개 오류를 선언한다. Swagger는 이 선언과 인증 의존성의 오류를 함께 표시한다.
- 전역 핸들러는 오류 코드로 응답을 직접 생성한다. 같은 코드로 메시지가 다른 경우에만 모듈에서 안전한 `public_message`를 지정한다. 미등록 코드는 내부 정보를 숨긴 500 응답으로 처리한다.

- Router 전파 규칙:

1. 라우트 데코레이터 `responses=`에는 해당 핸들러에서 전파 가능한 도메인 에러를 모두 포함
2. 라우트 데코레이터에 `400/401/500` 같은 raw status 하드코딩 금지
3. 일반 서비스 호출을 도메인 예외 변환만을 위해 `try/except`로 감싸지 않음
4. 리다이렉트 기반 엔드포인트(예: OAuth callback)는 실패 경로가 리다이렉트라면 `responses=`에 JSON 도메인 에러 모델 문서화 금지
5. OpenAPI 생성 전에 라우트 데코레이터 응답 계약(JSON vs redirect)을 실제 전송 동작과 일치시킬 것
6. 라우터는 redirect 실패 계약이나 쿠키 정리 후 재-raise 같은 전송 계층 특수 부수효과가 있을 때만 도메인 예외를 catch 할 수 있음

- Service raise 규칙:

1. 리포지토리가 SQLAlchemy/드라이버 오류를 잡아 기존 도메인 예외 또는 명시적인 리포지토리 오류 계약으로 변환
2. 서비스는 업무 흐름·보상 처리를 위해 리포지토리 오류를 처리하고 다른 외부 연동 실패를 도메인 예외로 변환할 수 있지만 SQLAlchemy 예외나 제약조건 이름/error.orig는 해석 금지
3. `app/http/exception_handlers.py`의 전역 예외 핸들러가 `DomainError`을 HTTP JSON 응답으로 변환

## 5) 예외 처리 및 로깅 패턴

- 책임 분리:

1. 리포지토리는 DB 실패 원인을 정규화하고 서비스는 업무 복구와 다른 외부 연동 실패 변환을 담당
2. `app/http/exception_handlers.py`가 공통 도메인 예외의 HTTP 변환 및 에러 로깅 수행
3. 라우터는 엔드포인트별 전송 계층 동작만 처리

- 현재 프로젝트 로깅 동작:

1. 전역 `DomainError` 핸들러가 `exception_log_level`로 레벨을 결정하고 `logger.log(... code=...)`로 로깅
2. 예기치 않은 에러는 `logger.exception(...)`으로 스택트레이스 유지
3. 이메일 등 민감 데이터는 마스킹 헬퍼 사용 필수
4. HTTP 요청 상관관계는 `X-Request-ID`와 `X-Trace-ID`를 사용하며, 로그는 request context logging을 통해 두 값을 포함
5. 런타임 로그 포맷은 key-value prefix(`level`, `logger`, `request_id`, `trace_id`) 뒤에 `message`를 붙이는 형식 사용

- 권장 운영 규칙:

1. 실패 로그에 에러 코드를 항상 포함
2. 동일 실패 경로에서 중복 에러 로그 방지
3. 재-raise 시 원인 보존 (`raise ... from error`)
4. 인바운드 `X-Request-ID`가 있으면 보존하고, 활성 OpenTelemetry trace ID를 우선 사용하고 활성 span이 없으면 기존 헤더 대체 순서를 사용
5. 애플리케이션 로그 메시지는 기존 event style인 `Event description (key=%s, other_key=%s).` 형태 유지

## 6) 커밋 전 필수 체크

범위별 Make 검증과 커밋 규칙은 루트 AGENTS.md와 `notes/verification.md`를 따릅니다.
수동으로 고른 최소 테스트로 계획을 대체하지 않습니다. 계약 변경 시 OpenAPI 호환성을,
의존성 변경 시 pyproject.toml/uv.lock 동기화를 확인합니다. 테스트 구조와 새 도메인
온보딩은 `src/backend/TEST.md`를 따르며 선택 검사와 생략 이유를 기록합니다.

## 7) DB 마이그레이션 규칙 (Alembic)

- Alembic은 DB 스키마/마이그레이션 관리에만 사용합니다.
- Alembic 규칙은 Router -> Service -> Repository -> DB 레이어링 패턴을 변경하거나 제약하지 않습니다.
- 현재 런타임 부트스트랩 패턴(`create_all`)은 필요 시 로컬/개발 초기화 용도로 유지할 수 있습니다.
- 스키마 이력/버전 마이그레이션 관리가 필요할 때는 Alembic revision을 DB 변경 로그의 기준으로 사용합니다.
- SQLAlchemy 모델/스키마 추가/변경/삭제 시 Alembic 마이그레이션 업데이트는 필수입니다.
- 표준 워크플로:

1. 모델 업데이트
2. Alembic revision 생성
3. 마이그레이션 스크립트 검토 및 조정
4. `upgrade` 적용
5. `downgrade` 경로 검증

- 기본 명령 예시 (`src/backend`에서 실행):
1. `alembic revision --autogenerate -m "describe-schema-change"`
2. `alembic upgrade head`
3. `alembic downgrade -1`

- 주요 위치:

1. Config: `src/backend/alembic.ini`
2. Env 스크립트: `src/backend/alembic/env.py`
3. Revision 파일: `src/backend/alembic/versions/*.py`

- 규칙:

1. Revision 메시지/파일은 의도를 명확히 설명
2. 데이터 마이그레이션 로직은 가능하면 idempotent 하게 구현
3. FK/index/unique 변경의 downgrade 가능성 검증
4. Revision id는 `NNNN_snake_case` 형식
5. Revision id 길이는 32자 이하
6. 공유/운영 환경에서는 마이그레이션 실패 시 rollforward-first 원칙 적용 (기본: no downgrade)
7. 마이그레이션 사고 대응은 `src/backend/MIGRATION_ROLLFORWARD.md`를 따름
8. 백업/복구 작업은 `src/backend/DB_BACKUP_RESTORE.md`를 따름

## 8) 완료 체크리스트

1. 라우터에 비즈니스 로직이 없다
2. 서비스가 도메인 예외를 일관되게 raise 한다
3. `responses=` 선언이 실제 전파 에러와 일치한다
4. 타입 힌트가 내장 문법 규칙을 따른다
5. Ruff 체크/포맷팅이 통과한다
6. DB 변경이 있었다면 Alembic revision 및 upgrade 검증이 완료되었다

## API 계약 기준 관리

- 라우터·모델 변경 시 루트 `make contract-export`로 제공자 기준 파일을 갱신합니다. 프론트가 새 API를 도입할 때 자식 PR에서 자체 기준 파일·출처·타입을 갱신하며, 사용하지 않는 추가 API 때문에 자식을 강제로 다시 생성하지 않습니다.
- `make contract-check`는 내보내기 최신 여부와 고정 소비자 계약의 엄격한 추가 호환성을 검사합니다. 동작 계약은 `contracts/README.md`, 한국어는 `notes/ko/contracts/README.md`를 따릅니다.
- `get_current_user` 사용 라우터는 `error_responses(..., auth="user")`로 인증·API Key 오류와 도메인 오류를 병합합니다. 동일 상태 코드의 응답 모델을 덮어쓰지 않습니다.
- `app/http/openapi.py`는 SSE 데이터 스키마와 기존 INTERNAL_ERROR 응답을 문서화합니다. SSE 본문은 문자열 스트림이며 JSON data 모델은 `x-sse-event-schema`로 연결합니다.
- 오류 형식·쿠키·refresh 동작을 바꾸려면 문서 변경과 별도의 동작 호환성 검토가 필요합니다.

## 서비스 관측 데코레이터

`app.http.observation`의 `@observe_service("api_key.create")`를
비동기 서비스 메서드에 적용합니다. API Key 생성·조회·삭제·상태 변경에 적용되어 있습니다.
고정 작업명, 결과(`success`, `error`, `cancelled`, `aborted`), 소요 시간(ms),
도메인 에러 코드 또는 `INTERNAL_ERROR`를 완료 시 DEBUG 로그 한 건으로 기록합니다.
기존 요청 컨텍스트 로깅을 사용하며 상세 오류 로그는 전역 핸들러가 담당합니다.

`TRACING_ENABLED=true`이면 활성 컨텍스트 아래에 서비스 span을 생성합니다.
기존 SQL·Redis 계측이 켜져 있으면 서비스 span 아래에 연결됩니다. 시작 시 기존
tracing provider/exporter 설정이 필요합니다. 완료 로그는 DEBUG 수준에서 출력합니다.
작업명과 소요 시간은 span 이름과 기본 타임스탬프를 사용하며 사용자 정의 속성은 결과와 에러 코드만 기록합니다.
성공 span은 기본 UNSET 상태를 유지합니다.
새 Prometheus 메트릭은 추가하지 않습니다.

작업명에 요청 데이터를 넣지 않습니다. 데코레이터는 인자·반환값·예외 메시지·스택을
기록하지 않습니다. 이 제한은 해당 데코레이터에 적용되며 다른 계측의 수집 정책은 별개입니다.
반환값·예외·취소·함수 메타데이터를 보존합니다. span 생명주기는 `start_as_current_span`이 관리하며,
데코레이터에서 관측 처리 오류를 조용히 무시하지 않습니다.
동기 함수와 async generator는 지원하지 않습니다. 라우터·SSE iterator 대신 서비스 경계에 적용합니다.
성공은 이벤트 발행을 포함한 메서드 전체의 정상 반환을 뜻하며 트랜잭션·전달 보장을 추가하지 않습니다.

## Trace ID 연결

로그와 `X-Trace-ID`는 유효한 활성 OpenTelemetry span의 trace ID를 우선 사용합니다.
FastAPI 계측이 사용자 미들웨어 바깥을 감싸므로 요청 컨텍스트 미들웨어에서 서버 span을 읽습니다.
인바운드 `traceparent`는 OTel propagator가 처리하며, 다른 `X-Trace-ID`가 활성 span을 덮어쓰지 않습니다.
샘플링되지 않은 span도 유효한 ID를 사용하지만 Tempo에 저장되지 않을 수 있습니다.
활성 span이 없으면(트레이싱 비활성화·제외 경로 등) 기존 순서인 traceparent의 ID,
X-Trace-ID, 새로 생성한 ID를 사용합니다. 이 대체 ID는 Tempo에 trace가 존재한다는 보장이 아닙니다.
`X-Request-ID` 동작은 유지합니다. 로그 생성 시에도 활성 span을 먼저 조회하고 없으면
요청 ContextVar를 사용합니다. 큐 로그 연결은 아래 규칙을 따르며 OTel span 전파는 별도 작업입니다.

## Worker 로그 연결

Celery ContextTask는 task_log_context로 task ID와 trace ID를 설정하고 작업 종료 시
복원합니다. 이전 작업의 컨텍스트나 HTTP request ID를 가져오지 않습니다.
메일 재시도에도 동일한 Celery ID와 전달된 trace header가 유지됩니다. 이는 로그
상관관계이며 OTel span 전파는 아닙니다. 자세한 실행·실패 정책은 [Celery](CELERY.md)를
따릅니다. 기존 RedisTaskQueueWorker는 제거했습니다.

## 전역 예외 로그 레벨

`app/http/exception_handlers.py`에서 전역 핸들러의 레벨을 결정합니다.

- 도메인 HTTP 5xx: 에러 코드와 관계없이 ERROR.
- INVALID_CREDENTIALS, INVALID_TOKEN, ACCOUNT_LOCKED, INSUFFICIENT_ROLE,
  OAUTH_IDENTITY_CONFLICT, API_KEY_INVALID, API_KEY_USER_MISMATCH: WARNING.
- HTTP 429: WARNING.
- 그 외 도메인 4xx: INFO. 이름·이메일 중복, 리소스 없음,
  LOGIN_DISABLED, EMAIL_DISABLED, EMAIL_NOT_VERIFIED 등을 포함합니다.
- FastAPI가 HTTP 예외와 요청 검증 오류를 처리한다.
- 예상하지 못한 일반 예외는 스택을 포함한 ERROR를 유지합니다.

응답 상태·본문·에러 코드는 유지합니다.
프레임워크의 검증·HTTP 핸들러와 OAuth 리다이렉트 로그는 기존 동작을 유지합니다.
메일·Worker 재시도 로그는 이번 정책 범위에 포함하지 않습니다.
HTTP INFO·WARNING의 컨텍스트 표시는 기존 formatter 정책을 따릅니다.

## 메일·Worker 로그 책임

MailService는 마스킹된 수신자로 발송 시도 DEBUG와 SMTP 완료 INFO를 기록합니다.
raise_on_failure=True이면 worker가 실패 처리를 담당합니다. Celery 메일 task는
재시도를 WARNING, 실패 보관을 ERROR로 기록하며 예외 원문·payload를 출력하지
않습니다. task/trace ID를 유지하고 task 완료와 SMTP 성공은 구분합니다.

## 인증 이메일 표시

인증·비밀번호 재설정 이메일은 프론트엔드 라이트 색상과 시스템 글꼴을 사용하는
480px 공용 인라인 테이블 레이아웃입니다. 컴팩트한 제목·둥근 CTA·중립 안내 박스를
사용하며 두 언어 모두 일반 텍스트 본문과 대체 링크를 유지합니다. 동적 텍스트와
URL은 HTML에서 이스케이프하고 일반 텍스트 URL은 원문을 유지합니다. HTML 언어는
로케일을 따릅니다. 웹 폰트·스크립트·원격 이미지가 필요하지 않으며 SMTP·큐 전달과
토큰 의미는 변경하지 않습니다. 이메일 클라이언트는 색상·모서리를 다르게 표시할 수
있으나 링크 기능은 유지됩니다.

## 운영자 역할 관리

역할 설정 UI 없이 기존 활성 계정의 권한을 변경합니다.

```sh
make user-role EMAIL=person@example.com ROLE=admin
make user-role EMAIL=person@example.com ROLE=user
```

위 명령은 `src/backend/.env`와 프로세스 환경변수를 사용하며 `docker/.env`를
사용하지 않습니다. 배포 환경에서는 이 명령이 포함된 이미지의 앱 컨테이너에서 실행하세요.

```sh
cd docker
docker compose exec app .venv/bin/python -m app.cli.manage_user_role --email person@example.com --role admin
```

마이그레이션이 적용된 대상 DB를 확인한 뒤 실행합니다. 계정이나 테이블을 생성하지
않으며 `user`/`manager`/`admin`만 허용합니다. 사용자 ID와 변경 전후 역할을 출력합니다.
없는 계정·비활성 계정과 마지막 활성 관리자의 강등을 거부하고 SQLite/PostgreSQL
트랜잭션으로 동시 변경을 직렬화합니다. 실제 역할 변경은 `role_change_audit`에 같은 트랜잭션으로 기록합니다.
다음 요청부터 서버 권한 검사에 반영되고 배지는 사용자 정보 재조회 시 갱신됩니다.
`LOGIN_ENABLED=false`는 시작 시 bootstrap 관리자를 구성하므로 명령 실행을 거부합니다.
로그인 비활성화 또는 설정 미확인 시 프로필의 계정 전환·추가 메뉴는 숨깁니다.
같은 이메일의 Google/GitHub/이메일 최근 계정은 마지막 로그인 방식 하나로 표시하며, 기존 로컬 중복 기록도 조회 시 정리합니다.

## 관리자 사용자 목록

`GET /api/v1/auth/admin/users`는 DB 역할이 `admin` 또는 `manager`인 사용자만 접근합니다.
개발용 bootstrap 관리자도 같은 역할 검사를 적용하며 운영 모드에서는 인증을 차단합니다. `page`(1 이상), `page_size`(1~100,
기본 20), `search`(이름/이메일의 문자 그대로 검색, 최대 200자), `role`, `is_active`
필터를 지원합니다. 사용자 ID 내림차순 목록, 필터 결과 수와 전체 계정 통계를 반환합니다.
사용자 정보·역할·계정 활성/이메일 인증 여부·가입일·로그인 방식과 연결된 인증 수단 중
가장 최근 성공 로그인 시각을 제공합니다. 기록이 없으면 null입니다.
활성은 계정 사용 가능 상태이며 현재 접속 여부가 아닙니다. IP, 사용자 에이전트,
비밀번호, 토큰, 제공자 식별자는 제외합니다. 전체 로그인 이력이나 실시간 접속 추적이
아닌 조회용 스냅샷이며 역할 변경 API는 추가하지 않습니다.

## 공용 목록 규칙

새 offset 목록 API는 공용 쿼리 타입과 `PageResponse`를 사용합니다. 검증·문자 검색·정렬·건수·프론트엔드 연결은 [검색과 페이지네이션](../collections.md)을 따릅니다. 기존 API 키 전체 목록은 별도 계약 전환 전까지 명시적인 호환성 예외입니다.

## 별도 프로세스 Celery

[Celery 구성과 메일 큐 전환](CELERY.md)을 따릅니다. 메일 worker는 API 밖에서
실행하며 메일 사용 배포에 필수입니다. 생명주기 메일 복구에는 Beat가 필요하며 migration 0011로 암호화 outbox를 추가합니다.

## 계정 활성화 및 삭제

이메일 인증 완료와 OAuth 최초 계정 생성 후 기존 Celery 메일 작업으로 환영 메일을
발행합니다(유효기간 24시간). 반복 로그인·OAuth 연결·인증 토큰 재사용은 환영 메일을
추가 발송하지 않습니다. 메일 비활성화 시 발송하지 않습니다. 큐 발행 실패는 계정
활성화를 되돌리지 않고 로그에 남깁니다. 트랜잭셔널 아웃박스나 발행 자동 복구는
없으며 SMTP 재시도와 불확실한 전송의 중복 가능성은 CELERY.md 규칙을 따릅니다.

`DELETE /auth/me`는 Bearer 세션과 현재 이메일 확인을 요구합니다. 사용자·비밀번호·
OAuth 연결·API 키를 단일 DB 트랜잭션으로 삭제하고 마지막 활성 관리자 삭제를
차단합니다. 운영자 역할 변경과 잠금 규칙을 공유합니다. Refresh 및 일회성 토큰
인덱스와 쿠키를 제거하며, Redis 정리 실패 시에도 DB 사용자가 없어 인증은 거부됩니다.
SQLite의 삭제된 JWT 주체 ID 재사용 방지를 위해 마이그레이션 0007에서 AUTOINCREMENT를
적용합니다. PostgreSQL은 기존 시퀀스를 유지합니다. 기능 제공 전에 마이그레이션을
적용해야 하며 일반적인 앱 롤백에는 스키마 다운그레이드가 필요하지 않습니다.

삭제 인증: `POST /auth/me/deletion-code`는 현재 계정의 등록 이메일로만 기존 Celery를
통해 6자리 코드를 보냅니다. `DELETE /auth/me`는 `{email, code}`를 요구합니다.
코드는 사용자별 HMAC으로 보관하고 10분 유효·일회용으로 Redis WATCH/MULTI에서
원자적으로 소모합니다. 재발송은 이전 코드를 교체하며 분당 1회·시간당 5회로
제한합니다. 5회 오입력하면 10분 시도 창의 남은 시간 동안 인증·발급을 차단하고
재발송으로 횟수를 초기화하지 않습니다. Redis/메일 장애 시 삭제를 허용하지 않으며
EMAIL_ENABLED=false인 경우에도 우회하지 않습니다. 가입·비밀번호 재설정과 별개의
삭제 전용 인증으로, 이메일을 받거나 열기만 해서는 계정이 삭제되지 않습니다.

삭제 인증 코드 메일은 기존 브랜드 HTML 템플릿과 안내 패널을 재사용합니다. CTA 대신 코드를 표시하며 실행 링크나 대체 링크를 포함하지 않습니다. 일반 텍스트 본문도 유지합니다.

기본 이메일 서비스명은 B4A이며 EMAIL_BRAND_NAME으로 변경할 수 있습니다. 메일 브랜드나 템플릿 변경 후 워커를 재생성해야 반영됩니다.

가입 인증 토큰 확인과 삭제는 Redis WATCH/MULTI로 원자적으로 수행해 동시 요청 중 하나만 계정 인증으로 진행합니다. 재발송은 이전 토큰을 무효화하며 Celery는 메일만 전달하고 토큰을 검증하지 않습니다.

## 결제 기반

Bearer 세션 또는 앱 API 키 인증을 사용하는 Stripe·Link 등록은 라우터에서 유즈케이스를 거쳐 결제 모듈에 위임합니다.
구독 상태의 원본은 Stripe이며 서명된 웹훅과 Beat 정기 작업이 저장된 상태를 갱신합니다.
[설정·소유권·재시도·제한](../billing.md)을 확인하세요.

Stripe 활성화 시 lifespan은 마이그레이션과 요청 수신 전에 `startup.initialize_billing()` 호출을
완료해야 합니다. 잘못된 설정이나 제한 시간 내 Checkout 읽기 검증 실패는 시작을
중단합니다. 비활성 시 외부 호출은 없습니다. 권한 검증 범위와 오류 처리의 상세 내용은
결제 설정 안내를 참고하세요.

구독 Checkout은 설정된 정기 Price ID와 고객별 영속 예약(0009)을 사용합니다. 구독 조회는 DB에 저장된 상태를 사용하고 변경 시 Stripe의 최신 상태를 확인합니다. 요청 소유권·중복 방지·제한된 재시도·계정 삭제 정리는 결제 가이드를 따릅니다.

실행 모드와 매니저 조회 권한은 [실행 모드와 역할](../runtime-modes-rbac.md)을 따릅니다. 기존 2개 역할/부트스트랩 승격 설명보다 이 정책이 우선합니다. 전용 부트스트랩만 허용하며 일반 계정 자동 승격 금지, 운영 인증 필수, CLI 변경 시 트랜잭션 감사 기록을 적용합니다.


구독 시작·플랜 변경·계정 삭제 완료 메일은 migration 0011의 암호화 outbox를 사용합니다. 삭제 완료 메일은 사용자 삭제와 같은 트랜잭션에 기록하며 단일 Celery Beat가 1분마다 복구 작업을 발행합니다. 기존 인증·환영 메일의 큐 정책은 그대로 유지합니다. 운영 설정·보존 기간·중복 전달 한계는 [결제 문서](../billing.md)를 참조하세요.

Uvicorn 액세스 로그는 `/metrics` 경로(쿼리 문자열 포함)를 제외합니다. 메트릭 수집과 애플리케이션·오류 진단 로그는 유지합니다.

개발 모드에서 로그인을 끈 경우 `/config`는 만료 시간이 갱신된 부트스트랩 토큰을 발급하고 `Cache-Control: no-store`를 사용합니다. 서버 시작 때 생성한 토큰을 만료 후 재사용하지 않습니다.

구독 상태 저장과 웹훅·Beat 정합성 복구는 결제 가이드 및 0012–0013 마이그레이션을 참고합니다.

저장소 루트에서 `make db-current`로 현재 DB 버전을 확인하고 `make db-migrate`로 최신 마이그레이션을 적용합니다. 두 명령은 src/backend의 현재 환경 설정을 사용하며 API나 외부 연동 초기화를 실행하지 않습니다.

## 계정별 키보드 단축키

기존 인증 프로필 API `GET /api/v1/auth/me`와 `PATCH /api/v1/auth/me`에서
`keyboard_shortcuts`를 조회·저장합니다. B4React의 키보드 설정 화면은
`useKeyboardShortcuts → AuthProvider.updateProfile → useAuthApi → authApi.updateMe`
경로로 호출하며, 서버 저장에 성공한 응답을 전체 앱의 단축키와 표시 값에 반영합니다.

마이그레이션 `0014_keyboard_shortcuts`는 `users.keyboard_shortcuts` JSON 컬럼을
추가합니다. 배포 전에 `make db-migrate`를 실행합니다. 기존 사용자의 값은 null이며
기본 단축키를 사용합니다. 수정 요청에서 필드를 생략하면 기존 값이 유지되고,
null을 보내면 두 기능 모두 기본값으로 복원됩니다. 사용자 식별은 기존 인증에서
가져오므로 다른 사용자의 설정을 지정해 수정할 수 없습니다.

키 조합은 `toggleSidebar`, `openSettings` 두 기능만 허용합니다. 서버에서 키 개수와
길이, 중복 조합키 및 macOS·Windows 양쪽에서 충돌하는 조합을 검증합니다.
저장 실패 시 프론트는 기존 값을 유지하고 오류를 표시합니다. 로그인 전에는 기본값을
사용하고 편집을 비활성화합니다. 공유 브라우저의 설정을 잘못된 계정에 옮기지 않도록
기존 localStorage 값은 자동으로 가져오지 않습니다.

로그인·새로고침·데스크톱 인증 복구 시 DB 값을 다시 읽습니다. 로그인 없는 개발 모드의
`/config` 역시 시작 시점의 사용자 스냅샷 대신 현재 DB 프로필을 읽습니다.
기존 요청 → 서비스 → 저장소 경로를 사용하며, 별도 백그라운드 작업이나 실시간 이벤트는
추가하지 않습니다. 이미 열린 다른 탭에는 변경을 즉시 전송하지 않습니다.

## 오브젝트 스토리지

모듈 인프라는 요청별 `request_storage`로 공통 `ObjectStorage` 인터페이스를 사용합니다. `OBJECT_STORAGE_PROVIDER=local|s3|r2|supabase`로 선택하며 클라이언트는
앱 lifespan에서 생성/종료합니다. [설정·저장·접근 정책](../object-storage.md)을 따릅니다.
프로필 사진 API/저장 방식은 아직 변경하지 않습니다. 이미지 정책과 DB/정리 처리는
도메인 서비스에 두고 제공자에 결합하지 않습니다.

프로필 사진은 migration 0015와 인증된 PUT/GET/DELETE /auth/me/photo를 사용합니다.
도메인에서 이미지 검증·변환, 고유 키 저장, DB 버전 비교, 보상 삭제를 처리합니다.
기존 PATCH 사진 쓰기는 거부하며 기존 저장 사진의 표시는 유지합니다.
로컬 자동 fallback은 없으며 [수명주기·실패 정책](../object-storage.md)을 따릅니다.

생명주기 메일은 기존 `NotificationQueue`와 암호화 outbox를 사용합니다. [발송·운영 복구](../lifecycle-mail.md)를 참고하세요. 앱 역할에 타인 메일 HTTP 접근을 부여하지 않습니다. Stripe가 원본이며 구독 조회는 서명 웹훅·Beat로 갱신한 DB 상태를 사용합니다. [93번 점검](../billing-audit-93.md)에 검증 근거를 기록했습니다.

쿠키 기반 refresh의 세션 연계 CSRF 검증은 [CSRF 보호](../csrf.md)를 참고하세요.
