# 코드하이츠 · Code Heights

Claude Code · Codex · Gemini CLI에서 쓴 AI 토큰을 세어 세계·나라별 순위로 보는 재미용 사이트예요.
참가한 사람마다 총 토큰만큼 높은 건물이, 본인이 고른 나라 구역에 하나씩 서요.
서버가 없어요. 각자 자기 GitHub 공개 gist에 올리고, 사이트가 그걸 직접 모아 봐요.

**사이트**: https://min-heee.github.io/codeheights/ (예전 순위판: https://min-heee.github.io/codeheights/board.html)

## 참가하기

설치 없이 터미널 한 줄이에요. 사이트의 **내 토큰 세어 보기**에서 복사해도 같은 줄이에요.

```bash
curl -fsSL https://raw.githubusercontent.com/Min-heee/codeheights/v1.0.0/bin/city_join.py | python3 -I -
```

1. 로그인 없이 이 컴퓨터의 로그를 세어 내 총 토큰을 먼저 보여 줘요.
2. 나라를 한 번 물어요(`KR`처럼 적거나, 엔터면 안 골라요). 처음부터 정하려면 끝에 `--country KR`을 붙여요.
3. 올라갈 내용을 보여 주고 `올릴까요? [y/N]`을 물어요. 엔터만 누르면 아무것도 안 올라가요. `y`를 치면 GitHub에 로그인해 내 공개 gist에 올리고, 참가 신청 화면과 내 도시 주소를 열어 줘요.
4. 신청 화면에서 **Submit new issue**를 누르면 봇이 확인하고 몇 분 안에 명단에 넣어요.

- 준비물은 맥이나 리눅스 터미널(윈도는 WSL), python3, GitHub 계정이에요. node·gh는 없어도 돼요.
- 숫자를 새로 올리려면 같은 줄을 다시 실행해요. 저절로 올라가지는 않아요.
- 붙여 넣기 전에 [스크립트](https://github.com/Min-heee/codeheights/blob/v1.0.0/bin/city_join.py)를 읽어 볼 수 있어요.
- [에이전시티](https://github.com/Min-heee/agencity) 앱을 쓰면 **설정 → 도시**에서 참가해요. 자동으로 올리기도 거기서 켜요.

### 다른 길: 수집기 직접 돌리기

Node 20 이상과 GitHub CLI(`brew install gh` → `gh auth login`)가 있으면 수집기로도 올릴 수 있어요.

```bash
curl -fsSL https://raw.githubusercontent.com/Min-heee/codeheights/main/collect.mjs -o collect.mjs && node collect.mjs --publish
```

내 계정에 공개 gist(`token-meter.json`) 하나가 생겨요. 다시 돌리면 같은 gist를 고쳐요. 마지막에 나오는 **참가 링크**를 열어 이슈를 제출해요.
올리기 전에 무엇이 나가는지 보고 싶으면 `node collect.mjs`만 돌려요(아무것도 올리지 않아요).

## 무엇이 올라가나

숫자(토큰·횟수·환산액), 날짜별 합계, 모델 이름, 시간대, 그리고 고른 나라예요. 에이전시티 앱으로 사무실을 공개하면, 공개하기로 고른 사무실 요약(소개, 동네, 공개한 층의 이름과 책상 등)도 같은 gist에 올라가요. 대화·경로·프로젝트 이름은 올라가지 않아요.
**gist는 지난 수정 기록까지 공개로 남아요.** 자세한 항목은 [개인정보 안내](https://min-heee.github.io/codeheights/privacy.html)에 있어요.

## 맥 메뉴바 앱

내 사용량, 순위, 지금 돌고 있는 Claude Code 워크플로의 **늦어도 몇 시**를 메뉴바에서 봐요.
고른 간격(10분~6시간)마다, 숫자가 바뀌었을 때만 gist에 올려요. 지금은 소스에서 빌드해요: `macapp/build.sh`

## 그만두기

1. 에이전시티 앱의 자동으로 올리기나 맥 메뉴바 앱의 올리기를 켰다면 먼저 꺼요.
2. 참가한 계정으로 [탈퇴 이슈](https://github.com/Min-heee/codeheights/issues/new?template=leave.yml&title=leave)를 열어 제출해요.
3. 내 gist를 지워요(`gh gist delete <id>`, 또는 gist 페이지의 Delete).

## 어떻게 돌아가나

- 각자의 gist → 저장소의 `docs/members.json`(아이디 + gist id) → 사이트(도시·예전 순위판)와 앱이 **직접** 모아서 계산해요.
- 사이트는 GitHub Pages(main 브랜치의 `docs/`)예요. 첫 화면 `docs/index.html`이 도시이고, `docs/board.html`이 예전 순위판이에요.
- GitHub Actions는 참가·탈퇴 이슈 처리에만 써요. 예약 실행은 쓰지 않아요(공개 저장소에서는 몇 시간씩 밀려요).

## 알아 둘 것

- 숫자는 각자 올린 것이라 확인할 길이 없어요. 재미로 보는 순위예요.
- 같은 계정으로 컴퓨터 두 대에서 올리면 마지막에 올린 쪽 숫자만 남아요.
- gist 원본은 GitHub가 5분쯤 캐시해서, 올린 뒤 사이트에 보이기까지 몇 분 걸릴 수 있어요.

## 개발

시험은 두 가지를 같이 돌려요. 기여·문의는 이슈로 해요.

- `npm test` (Node 20+): 수집기, 예전 순위판, 참가 봇, 맥 메뉴바 앱(맥 + swiftc가 있을 때만)
- `python3 -m unittest discover -s tests` (python 3.9+): 도시 페이지, 참가 명령, 사이트 글, 두 수집기(collect.mjs와 `bin/token_meter.py`)가 같은 값을 내는지.
  도시 화면 시험은 헤드리스 셸(Playwright의 chrome-headless-shell)이 있을 때만 돌아요. 다른 곳에 있으면 `CHROME_HEADLESS_SHELL=<경로>`로 알려 줘요.

코드는 AI 코딩 도구(Claude Code)가 썼고, 무엇을 만들지 정하고 써 보며 고친 것은 제 몫입니다.

MIT License
