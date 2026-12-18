> **4.12.17 — 한국어 게임명 표시와 치지직 게임 목록**
> 새 디자인과 로컬 검증은 [COOKIE_CREAM_REDESIGN.md](COOKIE_CREAM_REDESIGN.md)를 참고하세요.
> 앱 업데이트: 기본 3시간(최소 1시간), 카테고리 데이터: 기본 6시간(최소 1시간), 게임 감지: 기존 초 단위 주기를 유지합니다.
> 새 확장 코드(0.6.0)는 실제 manifest 버전을 전송합니다. 구형 확장도 통신을 유지하며, 버전 정보가 없으면 앱에 ‘확인할 수 없음’으로 표시합니다.

대시보드는 상태 요약 3개 → 현재 게임 → 최근 활동 순서로 정리했습니다. 기본 창은 1360×860이며 최소 1200×820까지 조절할 수 있습니다. 설정은 설명 왼쪽·토글 오른쪽 구조로 표시합니다. 공식 API는 빌드에 포함된 인증 정보로 자동 설정하며, 앱 시작 시 연결을 확인합니다.

롤과 롤체는 실행 파일로 자동 구분하며, 실행할 때마다 게임을 고르는 창은 표시하지 않습니다. `LeagueClient.exe`와 `League of Legends.exe`는 롤, 독립 클라이언트 `TFTClient-Win64-Shipping.exe`는 롤체로 감지합니다. 롤 대기실이 함께 열려 있어도 실행 중인 롤체를 우선하고, 기존에 롤 실행 파일에 연결했던 롤체 카테고리는 새 실행 파일로 이전합니다. 롤체의 시즌 부제가 붙은 카테고리도 실제 검색 결과의 이름과 ID를 검증해 사용합니다.

**Pratfall 감지 수정:** Discord 실행 파일 정보가 비어 있는 Pratfall을 확인된 `Pratfall.exe`로 감지하고 `프랫폴` 별칭으로 검색합니다. 기존 캐시와 설정은 유지합니다. 상세 근거는 [DETECTION_COMPATIBILITY.md](DETECTION_COMPATIBILITY.md)를 참고하세요.

**Steam 한국어 매칭:** Discord 게임 목록의 Steam App ID로 상점의 한국어 게임 이름을 바로 조회합니다. 이 경로에는 API 키가 필요하지 않습니다. 한국어 이름으로 치지직을 우선 검색하고 카테고리를 검증한 뒤 연결합니다. Steam ID가 없는 게임은 기존 매칭을 사용하며, 기존에 설정된 Web API 키가 있으면 이름 기반 Steam 식별도 보조적으로 사용합니다. 로그인이나 키 입력 없이 사용할 수 있습니다. 자세한 동작과 검증 범위는 [STEAM_MATCHING.md](STEAM_MATCHING.md)를 참고하세요.

## 설치와 사용

[최신 릴리스](https://github.com/chzzk-dev/CHZZK-Auto-Category/releases/latest)에서 MSI를 내려받아 설치하세요. 처음 시작하기 안내에서 채널 주소와 확장 연결을 설정한 뒤 자동 변경을 시작합니다.

Chrome 확장 소스는 `extension/`, 직접 설치 링크로 접속해서 [Chrome 확장프로그램](https://chromewebstore.google.com/detail/chzzk-%EC%9E%90%EB%8F%99-%EC%B9%B4%ED%85%8C%EA%B3%A0%EB%A6%AC-%EC%97%B0%EA%B2%B0-%EC%BB%A4%EB%84%A5%ED%84%B0/jeefpiogpjbphganmnooglppcdicinoh)을 간단하게 다운로듷하세요.

기존 EXE 설치본에서 전환할 때는 사용자 설정 삭제를 해제한 상태로 기존 앱을 제거하고 MSI를 설치하세요. MSI 업데이트는 기존 설정을 보존합니다.

## 감지한 게임의 한국어 이름과 치지직 게임 목록

게임을 실행하면 대시보드와 게임 목록에 한국어 이름을 표시합니다. 저장된 연결이나 내장 한국어 이름이 있으면 바로 사용합니다. 새 게임은 감지명이 저장된 치지직 ID 하나와 정확히 일치할 때 해당 한국어명을 먼저 표시할 수 있습니다. 이후 Steam 한국어 이름을 반영하고, 매칭이 끝나면 치지직의 한국어 게임명을 우선합니다. 한국어 이름을 확인할 수 없으면 원래 이름을 유지합니다. 표시용 이름만으로 방송 카테고리를 변경하지 않습니다.

**게임 목록 → 치지직 게임 목록**에서 게임명과 카테고리 ID를 함께 볼 수 있습니다.

- 입력하면 저장된 목록을 필터링합니다. **치지직 검색** 또는 Enter로 앱의 기존 치지직 검색을 실행합니다. 검색어를 지우면 저장된 전체 목록이 표시됩니다.
- **공개 목록 갱신**은 현재 방송 중인 카테고리를 페이지별로 가져옵니다. 공개 API에 연결하지 못하면 기존 대체 소스와 캐시를 사용합니다.
- 감지와 직접 검색에서 얻은 `GAME` 결과를 카테고리 ID별로 모읍니다. 같은 ID에는 검색 결과를 우선합니다. 목록은 검색한 게임과 공개 카탈로그를 합친 것이므로 치지직의 모든 등록 게임을 포함하지 않을 수 있습니다.
- 검색 목록은 `%LOCALAPPDATA%\ChzzkAutoCategory\game_search.json`에 최대 10,000개를 저장합니다. 공개 목록은 같은 폴더의 `chzzk_category_catalog.json`에 보관합니다. 검색 목록을 초기화하려면 앱을 종료한 뒤 `game_search.json`을 삭제하세요. 기존 게임 연결은 유지됩니다.

### 읽기 전용 로컬 API

앱의 로컬 브리지가 실행 중일 때 같은 PC에서 사용할 수 있습니다. 기본 주소는 `http://127.0.0.1:5000`이며 포트는 `bridge_port` 설정을 따릅니다. 별도 인증 없이 로컬 프로그램에서 조회할 수 있습니다. 외부 웹사이트의 요청은 차단합니다. 조회 자체는 외부 검색, 확장 연결 또는 방송 설정 변경을 시작하지 않습니다.

| GET 경로 | 응답 |
| --- | --- |
| `/api/v1/games` | 저장된 게임을 이름과 ID 순으로 정렬합니다. 각 항목에는 `categoryId`, `categoryValue`, `categoryType`이 있습니다. |
| `/api/v1/games?q=Minecraft&limit=20&offset=0` | 이름 또는 ID의 일부로 찾습니다. `q`는 최대 100자, `limit`은 1~200개(기본 50), `offset`은 0 이상(기본 0)입니다. 잘못된 목록 매개변수에는 HTTP 400을 반환합니다. |
| `/api/v1/games/running` | 마지막 감지 시점에 실행 중인 게임의 표시명 `name`, 원래 이름 `originalName`, `categoryId`, `categoryValue`, 처리 상태 `stage`를 반환합니다. 매칭 전에는 카테고리 필드가 비어 있을 수 있습니다. 저장된 연결이 표시돼도 방송 적용 여부는 `stage`로 확인하세요. |

응답은 UTF-8 JSON입니다. `total`은 페이지를 나누기 전의 검색 결과 수이며 `items`는 이번에 반환한 배열입니다. 감지된 게임이 없거나 아직 목록이 비어 있으면 `{"total":0,"items":[]}`를 반환합니다.

```powershell
$base = 'http://127.0.0.1:5000/api/v1/games'
(Invoke-RestMethod "$base/running").items
$query = [Uri]::EscapeDataString('마인크래프트')
(Invoke-RestMethod "${base}?q=$query").items
```
