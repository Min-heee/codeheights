"""코드하이츠 참가 명령(bin/city_join.py) 시험: 세기(로그인 없이) → 내 총 토큰 → 나라 한 번 묻기 → [y/N] → 기기 로그인 → gist 올리기
→ 참가 안내와 내 도시 주소. 설치 없이 돌릴 때 받는 도움 파일 셋과, 저장소 안에서 돌 때 읽는 옆 파일도 봐요.

python3 -m unittest discover -s tests      (저장소 맨 위에서)

진짜 GitHub·gist·도시 명단·브라우저는 쓰지 않아요. 127.0.0.1의 빈 포트(9760~9769)에 가짜 GitHub(gist API·기기 로그인·명단·raw)을 띄워요.
HOME·TMPDIR은 시험마다 만드는 임시 폴더라 이 컴퓨터의 Claude 기록·설정은 읽지 않아요. 브라우저는 연 주소를 파일에 적기만 하는 가짜예요.
에이전시티 저장소의 tests/test_city.py에서 옮겨 왔어요. 시험용 주소 이름(AGENCITY_TOKEN_METER_BASE 등)은 그대로예요. 파이썬 표준 라이브러리만 써요.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import urllib.error

from helpers import CITY, LOCAL, ME, PAGE_URL, ROOT, FakeGitHub, fake_logs, read, run_tty

LEAVE = "https://github.com/Min-heee/codeheights/issues/new?template=leave.yml&title=leave"   # bin/token_meter.py의 LEAVE_URL
GIST_DESCRIPTION = "Code Heights — AI coding agent token usage"


class CityJoin(unittest.TestCase):
    """bin/city_join.py(U-40 순서): 세기(로그인 없이) → 내 총 토큰 → (--country가 없으면) 나라 한 번 묻기 → [y/N] → 기기 로그인
    → gist 만들기·고치기 → 참가 안내와 내 도시 주소(?who=<아이디>#me) 열기(가짜 GitHub·명단·브라우저)."""

    @classmethod
    def setUpClass(cls):
        cls.gh = FakeGitHub()   # 묶음 하나에 한 번 띄우고 시험마다 비워요(포트를 하나만 써요)

    @classmethod
    def tearDownClass(cls):
        cls.gh.close()

    def setUp(self):
        self.gh.reset()
        self.tmp = tempfile.mkdtemp(prefix="codeheights-join-")
        self.home = os.path.join(self.tmp, "home")
        fake_logs(self.home)
        # 가짜 브라우저: webbrowser는 BROWSER를 먼저 써요. 연 주소를 파일에 적기만 해요(진짜 브라우저는 열지 않아요)
        self.opened = os.path.join(self.tmp, "opened.txt")
        browser = os.path.join(self.tmp, "browser.sh")
        with open(browser, "w", encoding="utf-8") as f:
            f.write(f"#!/bin/sh\nprintf '%s\\n' \"$1\" >> '{self.opened}'\nexit 0\n")
        os.chmod(browser, 0o755)
        self.env = {"HOME": self.home, "PATH": "/usr/bin:/bin", "LANG": "ko_KR.UTF-8", "TZ": "Asia/Seoul", "BROWSER": browser, "TMPDIR": self.tmp,
                    "AGENCITY_GITHUB_API": self.gh.url, "AGENCITY_GITHUB_BASE": self.gh.url, "AGENCITY_TOKEN_METER_BASE": self.gh.url + "/tm",
                    "AGENCITY_GITHUB_CLIENT_ID": "testclientid"}
        self.cmd = [os.path.join(ROOT, "bin", "city_join.py"), "--no-open"]

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def only_gist(self):
        self.assertEqual(len(self.gh.gists), 1)
        return next(iter(self.gh.gists))

    def opened_urls(self):
        try:
            with open(self.opened, encoding="utf-8") as f:
                return f.read().split()
        except FileNotFoundError:
            return []

    def test_new_gist_with_country_then_nothing(self):
        code, out = run_tty(self.cmd + ["--country", "kr"], self.env, "y")
        self.assertEqual(code, 0, out)
        gid = self.only_gist()
        self.assertTrue(self.gh.gists[gid]["public"])
        self.assertEqual(self.gh.gists[gid]["description"], GIST_DESCRIPTION)   # 공개 gist 페이지에 보이는 설명(결재 정5)
        meter = self.gh.doc(gid, "token-meter.json")
        self.assertEqual(meter["login"], ME)
        self.assertEqual(meter["app"], "token-meter")
        self.assertEqual(list(meter)[:5], ["schema", "app", "login", "updatedAt", "entries"])   # 로그인한 뒤 넣은 아이디도 제자리예요
        office = self.gh.doc(gid, "agencity.json")
        self.assertEqual(office["profile"], {"country": "KR"})
        self.assertEqual(office["floors"], [])
        self.assertIn("도시 참가 신청", out)
        self.assertIn("issues/new", out)
        self.assertNotIn("나라를 고를까요", out)   # --country가 있으면 묻지 않아요
        self.assertNotIn("faketoken", out)   # 토큰은 화면에 내지 않아요
        self.assertFalse([n for n in os.listdir(self.home) if n not in (".claude",)])   # 토큰·설정 파일을 남기지 않아요
        # 숫자도 나라도 그대로면 아무것도 올리지 않아요(명단에도 있어요)
        self.gh.members = [{"login": ME, "gist": gid}]
        n = len(self.gh.writes())
        code, out = run_tty(self.cmd + ["--country", "KR"], self.env, "y")
        self.assertEqual(code, 0, out)
        self.assertIn("아무것도 올리지 않았어요", out)
        self.assertIn("도시 명단에 있어요", out)
        self.assertIn(f"내 도시 주소: {PAGE_URL}?who={ME}#me", out)
        self.assertEqual(len(self.gh.writes()), n)

    def test_order_count_then_ask_then_login(self):
        """로그인 전에 세어서 내 총 토큰을 보여 주고, [y/N]에 y를 받은 뒤에야 로그인해요."""
        code, out = run_tty(self.cmd + ["--country", "KR"], self.env, "y")
        self.assertEqual(code, 0, out)
        total = out.index("내 총 토큰: ")
        self.assertRegex(out[total:], r"^내 총 토큰: [\d,]+\r?\n")
        self.assertLess(total, out.index("[y/N]"))
        self.assertLess(out.index("[y/N]"), out.index("ABCD-1234"))   # 기기 코드는 y 다음
        self.assertLess(out.index("ABCD-1234"), out.index("올렸어요"))
        self.assertEqual(self.gh.ours()[0][:2], ("POST", "/login/device/code"))   # 묻기 전에는 GitHub·명단에 닿지 않아요
        # 동의 전 글: 시간대는 '올리면' 공개, 로그인 권한은 gh 계정이 아닐 때(기기 코드)만 gist 하나라고 말해요
        self.assertIn("시간대: Asia/Seoul (올리면 나라와 따로, 늘 공개돼요)", out)
        self.assertIn("gh에 로그인돼 있으면 그 계정, 아니면 기기 코드로 gist 권한 하나만 받아요", out)
        self.assertNotIn("(권한은 gist 하나). 엔터만", out)

    def test_enter_uploads_nothing(self):
        """[y/N]에 엔터면 아무것도 안 올리고 로그인도 안 해요. 그래도 내 총 토큰은 보여요(나라도 물었어요)."""
        code, out = run_tty(self.cmd, self.env, "")
        self.assertEqual(code, 0, out)
        self.assertIn("내 총 토큰: ", out)
        self.assertIn("나라를 고를까요?", out)
        self.assertIn("올리지 않았어요", out)
        self.assertNotIn("ABCD-1234", out)
        self.assertEqual(self.gh.ours(), [])   # 기기 로그인·아이디·gist·명단 어디에도 닿지 않았어요
        self.assertEqual(self.opened_urls(), [])

    def test_no_tty_uploads_nothing(self):
        r = subprocess.run([sys.executable, "-I"] + self.cmd, env=self.env, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                           timeout=90, start_new_session=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("내 총 토큰: ", r.stdout)   # 세기는 터미널 없이도 돼요
        self.assertIn("터미널", r.stderr)
        self.assertEqual(self.gh.ours(), [])

    def test_stray_requests_ignored(self):
        """같은 포트를 잠깐 쓴 다른 시험 실행이 보낸 요청(GET / 같은)은 ours()에 들어가지 않아요(엄격한 시험이 흔들리지 않게)."""
        try:
            LOCAL.open(self.gh.url + "/", timeout=10).close()
        except urllib.error.HTTPError as e:   # 가짜 GitHub은 로그인 없는 요청에 401이에요
            e.close()
        self.assertEqual(self.gh.calls[-1][:2], ("GET", "/"))
        self.assertEqual(self.gh.ours(), [])

    def test_country_asked_once(self):
        """--country가 없으면 한 번 물어요: 목록에 없는 값이면 다시 묻고(짐작하지 않아요), 소문자도 받아요. none이면 빼요."""
        code, out = run_tty(self.cmd, self.env, "y", country=["XX", "jp"])
        self.assertEqual(code, 0, out)
        self.assertEqual(out.count("나라를 고를까요?"), 2)
        self.assertIn("목록에 없는 나라 코드예요(XX)", out)
        self.assertIn("나라: JP(으)로 올려요", out)
        self.assertLess(out.index("내 총 토큰: "), out.index("나라를 고를까요?"))
        self.assertLess(out.index("나라를 고를까요?"), out.index("[y/N]"))
        gid = self.only_gist()
        self.assertEqual(self.gh.doc(gid, "agencity.json")["profile"], {"country": "JP"})
        code, out = run_tty(self.cmd, self.env, "y", country="none")
        self.assertEqual(code, 0, out)
        self.assertIn("나라: 빼요", out)
        self.assertEqual(self.gh.doc(gid, "agencity.json")["profile"], {})
        env = dict(self.env, LANG="en_US.UTF-8")   # 영어도 같은 물음이에요. 엔터면 고르지 않아요(나라는 그대로)
        code, out = run_tty(self.cmd, env, "n", country="")
        self.assertEqual(code, 0, out)
        self.assertIn("Pick your country for country ranks (public)? Type a code like KR (Enter = skip, keeps any country you picked before"
                      " · none = remove): ", out)
        self.assertIn("Country: not picked (keeps any you picked before)", out)
        self.assertNotIn("Country: unchanged (now: none)", out)   # gist에도 나라가 없으면 '그대로(지금: 없음)'를 또 쓰지 않아요

    def test_opens_me_url(self):
        """명단에 없으면 참가 신청 화면을 열고, 그 직후 내 도시 주소(?who=<아이디>#me)도 열어요(정해진 순서).
        공유 주소는 명단에 들어오기 전에는 보여 주지 않고, 끝 줄은 남은 일(Submit new issue) 하나예요.
        명단에 있으면 내 도시 주소만 열고 공유 주소(#me 없음)를 보여 줘요."""
        cmd = [x for x in self.cmd if x != "--no-open"]
        code, out = run_tty(cmd + ["--country", "KR"], self.env, "y")
        self.assertEqual(code, 0, out)
        gid = self.only_gist()
        urls = self.opened_urls()
        mine = f"{PAGE_URL}?who={ME}#me"
        self.assertEqual(len(urls), 3, urls)
        self.assertTrue(urls[0].startswith(self.gh.url + "/login/device"), urls)   # 기기 로그인 화면
        self.assertIn("/issues/new?", urls[1])                                     # 신청 화면을 먼저
        self.assertTrue(urls[1].endswith("gist=" + gid), urls)
        self.assertEqual(urls[2], mine)                                            # 그 직후 내 도시 주소
        self.assertLess(out.index("도시 참가 신청 화면을 브라우저로 열었어요"), out.index("내 도시 주소를 브라우저로 열었어요"))
        self.assertIn("참가 처리 중", out)
        self.assertNotIn("공유 주소: ", out)                                       # 명단에 들어오기 전에는 공유 주소가 없어요
        self.assertEqual(out.strip().splitlines()[-1].strip(), "남은 일 하나: 열린 GitHub 신청 화면에서 Submit new issue를 눌러요. 몇 분 뒤 내 도시 주소에 내 카드가 열려요.")
        self.assertNotIn("도시에서 나가려면", out)                                # 신청이 남았으면 나가기 줄은 빼요(신청 주소와 헷갈리지 않게)
        self.assertNotIn(LEAVE, urls)                                            # 탈퇴 신청 화면은 열지 않아요
        # 명단에 들어온 뒤: 내 도시 주소만 열어요(신청 화면은 열지 않아요). 공유 주소에는 #me가 없어요.
        self.gh.members = [{"login": ME, "gist": gid}]
        code, out = run_tty(cmd + ["--country", "KR"], self.env, "y")
        self.assertEqual(code, 0, out)
        urls = self.opened_urls()[3:]
        self.assertEqual(len(urls), 2, urls)
        self.assertEqual(urls[1], mine)
        self.assertNotIn("참가 처리 중", out)
        self.assertNotIn("도시 참가 신청", out)
        self.assertNotIn("남은 일 하나", out)
        tail = [x.strip() for x in out.strip().splitlines()[-3:]]                   # 명단에 있으면 끝이 나가는 방법(주소는 줄 끝에)
        self.assertEqual(tail, ["나중에 도시에서 나가려면 참가한 GitHub 계정으로 두 가지를 해요.",
                                f"1) 탈퇴 신청을 열어 확인 칸에 체크하고 Submit new issue를 눌러요: {LEAVE}",
                                f"2) 그다음 내 gist를 열어 Delete를 눌러요: https://gist.github.com/{ME}/{gid}"])
        self.assertNotIn(LEAVE, self.opened_urls())
        share = re.search(r"공유 주소: (\S+)", out).group(1)
        self.assertEqual(share, f"{PAGE_URL}?who={ME}")
        self.assertNotIn("#", share)
        self.assertNotEqual(share, mine)

    def test_no_open_prints_addresses(self):
        """--no-open이면 아무것도 열지 않고 신청 주소·내 도시 주소(#me)를 보여 주고, 끝 줄은 남은 일 하나(위 주소에서 Submit)예요.
        명단에 들어온 뒤에는 공유 주소(#me 없음)도 보여 줘요."""
        code, out = run_tty(self.cmd + ["--country", "KR"], self.env, "y")
        self.assertEqual(code, 0, out)
        gid = self.only_gist()
        self.assertEqual(self.opened_urls(), [])
        self.assertNotIn("브라우저로 열었어요", out)
        self.assertRegex(out, r"도시 참가 신청: https://github\.com/\S+/issues/new\?\S*gist=" + gid)
        self.assertIn(f"내 도시 주소: {PAGE_URL}?who={ME}#me", out)
        self.assertNotIn("공유 주소: ", out)
        self.assertLess(out.index("도시 참가 신청: "), out.index("내 도시 주소: "))
        self.assertLess(out.index("숫자를 새로 올리려면"), out.index("남은 일 하나"))
        self.assertEqual(out.strip().splitlines()[-1].strip(), "남은 일 하나: 위의 ‘도시 참가 신청’ 주소를 열어 Submit new issue를 눌러요. 몇 분 뒤 내 도시 주소에 내 카드가 열려요.")
        self.gh.members = [{"login": ME, "gist": gid}]
        code, out = run_tty(self.cmd + ["--country", "KR"], self.env, "y")
        self.assertEqual(code, 0, out)
        self.assertRegex(out, "공유 주소: " + re.escape(f"{PAGE_URL}?who={ME}") + r"\r?\n")
        self.assertIn(f"Submit new issue를 눌러요: {LEAVE}", out)                      # --no-open이어도 나가는 방법은 글로 보여요

    def test_members_unknown_hides_share(self):
        """명단을 못 읽으면(들어왔는지 몰라요) 신청 주소와 내 도시 주소만 보여 주고 공유 주소는 보여 주지 않아요."""
        env = dict(self.env, AGENCITY_TOKEN_METER_BASE=self.gh.url + "/nope")   # 가짜 명단 자리가 404예요
        code, out = run_tty(self.cmd + ["--country", "KR"], env, "y")
        self.assertEqual(code, 0, out)
        self.assertIn("도시 명단을 확인하지 못했어요", out)
        self.assertIn(f"내 도시 주소: {PAGE_URL}?who={ME}#me", out)
        self.assertNotIn("공유 주소: ", out)
        self.assertNotIn("도시에서 나가려면", out)                                  # 들어왔는지 모르면 나가는 방법도 빼요(신청 주소와 헷갈리지 않게)
        self.assertIn(("GET", "/nope/members.json", None), self.gh.calls)

    def test_page_and_command_agree(self):
        """명령이 여는 주소와 도시 페이지가 같은 꼴이에요: 같은 사이트 주소, #me는 명령이 여는 주소에만, 공유 주소는 ?who=만."""
        self.assertIn(f"const PUBLIC_URL = '{PAGE_URL}';", CITY)
        with open(os.path.join(ROOT, "bin", "city_join.py"), encoding="utf-8") as f:
            src = f.read()
        self.assertIn(f'CITY_URL = "{PAGE_URL}"', src)
        # 봇 댓글·수집기·README도 같은 사이트 주소를 말해요
        self.assertIn(f"export const SITE_URL = '{PAGE_URL}';", read("scripts", "join-core.mjs"))
        self.assertIn(f"export const DEFAULT_SITE = '{PAGE_URL}';", read("collect.mjs"))
        self.assertIn(f"**사이트**: {PAGE_URL} ", read("README.md"))
        self.assertIn("location.hash === '#me'", CITY)
        self.assertIn("const shareURL = login => `${PUBLIC_URL}?who=${encodeURIComponent(login)}", CITY)
        self.assertNotIn("#me", re.search(r"const shareURL = [^\n]+", CITY).group(0))

    def test_country_none_keeps_app_summary(self):
        """앱으로 올린 요약(소개·층)이 있으면 나라만 빼고 나머지는 그대로예요. 숫자가 같으면 숫자 파일은 보내지 않아요."""
        code, out = run_tty(self.cmd, self.env, "y")   # 먼저 숫자만 올려요(나라 물음에 엔터: 나라는 건드리지 않아요)
        self.assertEqual(code, 0, out)
        self.assertIn("나라를 고를까요? 나라 순위에 쓰이고 공개돼요. KR처럼 두 글자로 적어요(엔터 = 안 고름, 전에 고른 나라는 그대로 · none = 빼기): ", out)
        self.assertIn("나라: 안 고름(전에 고른 나라가 있으면 그대로)", out)
        self.assertNotIn("그대로 둬요(지금: 고르지 않음)", out)   # gist에 나라가 없으면 '그대로(지금: 없음)'을 또 쓰지 않아요
        gid = self.only_gist()
        self.assertIsNone(self.gh.doc(gid, "agencity.json"))
        app_doc = {"schema": 1, "app": "agencity", "login": ME, "updatedAt": "2026-10-20T00:00:00Z",
                   "profile": {"intro": "앱 세 개", "district": "app", "country": "JP"}, "floors": [{"floor": 1, "name": "가계부", "public": "name", "summary": ""}]}
        self.gh.gists[gid]["files"]["agencity.json"] = json.dumps(app_doc, ensure_ascii=False)
        code, out = run_tty(self.cmd + ["--country", "none"], self.env, "y")
        self.assertEqual(code, 0, out)
        last = self.gh.writes()[-1]
        self.assertEqual(last[0], "PATCH")
        self.assertEqual(set(last[2]["files"]), {"agencity.json"})
        doc = self.gh.doc(gid, "agencity.json")
        self.assertEqual(doc["profile"], {"intro": "앱 세 개", "district": "app"})
        self.assertEqual(doc["floors"], app_doc["floors"])
        self.assertEqual(doc["updatedAt"], app_doc["updatedAt"])

    def test_bad_country(self):
        for v in ("XX", "KOR", "1"):
            code, out = run_tty(self.cmd + ["--country", v], self.env)
            self.assertNotEqual(code, 0)
            self.assertIn("두 글자", out)
        self.assertEqual(self.gh.ours(), [])

    def test_english(self):
        env = dict(self.env, LANG="en_US.UTF-8")
        code, out = run_tty(self.cmd + ["--country", "JP"], env, "n")
        self.assertEqual(code, 0, out)
        self.assertLess(out.index("Your total tokens: "), out.index("Upload? [y/N]"))
        self.assertNotIn("Pick your country?", out)
        self.assertIn("Country: JP", out)
        self.assertIn("Type y to sign in to GitHub and post (your gh login if you have one, otherwise a device code with gist permission only)", out)
        self.assertIn("Press Enter to stop here: nothing is posted and you won't sign in.", out)
        self.assertIn("(published when you post, even without a country)", out)
        self.assertIn("Nothing was posted", out)
        self.assertNotIn("token-meter", out.replace("token-meter.json", ""))
        self.assertEqual(self.gh.ours(), [])

    def meter_and_office(self, profile):
        return self.gh.add({"token-meter.json": json.dumps({"schema": 1, "app": "token-meter", "login": ME, "entries": []}),
                            "agencity.json": json.dumps({"schema": 1, "app": "agencity", "login": ME, "profile": profile, "floors": []})})

    def test_country_none_removes_unlisted_value(self):
        """gist의 나라가 목록에 없는 값(kr)이어도 로그인한 뒤 지금 값을 그대로 보여 주고(나라 물음에 엔터면 그대로), --country none이면 빼요."""
        gid = self.meter_and_office({"intro": "x", "country": "kr"})
        code, out = run_tty(self.cmd, self.env, "y")
        self.assertEqual(code, 0, out)
        self.assertIn("나라: 그대로 둬요(지금: kr)", out)
        self.assertEqual(self.gh.doc(gid, "agencity.json")["profile"], {"intro": "x", "country": "kr"})
        code, out = run_tty(self.cmd + ["--country", "none"], self.env, "y")
        self.assertEqual(code, 0, out)
        self.assertIn("나라: 빼요", out)
        self.assertEqual(self.gh.doc(gid, "agencity.json")["profile"], {"intro": "x"})

    def test_no_install_removes_country_without_list(self):
        """스크립트만 받아 돌릴 때(설치 없이) 나라 목록을 못 받았어도 --country none이면 gist의 나라를 빼요."""
        solo = os.path.join(self.tmp, "solo")
        os.makedirs(solo)
        shutil.copy(os.path.join(ROOT, "bin", "city_join.py"), solo)
        with open(os.path.join(ROOT, "bin", "token_meter.py"), encoding="utf-8") as f:
            self.gh.raw = {"bin/token_meter.py": f.read()}   # docs/city/countries.json·github_client_id는 404
        gid = self.meter_and_office({"country": "KR"})
        env = dict(self.env, AGENCITY_CITY_RAW=self.gh.url + "/raw")
        code, out = run_tty([os.path.join(solo, "city_join.py"), "--no-open", "--country", "none"], env, "y")
        self.assertEqual(code, 0, out)
        self.assertIn(("GET", "/raw/docs/city/countries.json", None), self.gh.calls)
        self.assertIn("나라: 빼요", out)
        self.assertEqual(self.gh.doc(gid, "agencity.json")["profile"], {})
        self.assertEqual(os.listdir(solo), ["city_join.py"])   # 받은 도움 파일은 임시 폴더에만 있었어요
        # 나라 목록이 없으면 나라를 묻지 않아요(그대로 둬요)
        code, out = run_tty([os.path.join(solo, "city_join.py"), "--no-open"], env, "n")
        self.assertEqual(code, 0, out)
        self.assertIn("나라 목록을 받지 못해서 나라는 묻지 않았어요", out)
        self.assertNotIn("나라를 고를까요?", out)

    def test_no_install_fetches_same_tag_files(self):
        """설치 없이(스크립트만 받아) 돌리면 같은 판의 도움 파일 셋만 받아요: bin/token_meter.py, docs/city/countries.json, github_client_id.
        받은 나라 목록으로 나라를 묻고(목록에 없는 값은 다시 물어요), 받은 client id로 기기 로그인을 해요."""
        solo = os.path.join(self.tmp, "solo")
        os.makedirs(solo)
        shutil.copy(os.path.join(ROOT, "bin", "city_join.py"), solo)
        self.gh.raw = {"bin/token_meter.py": read("bin", "token_meter.py"), "docs/city/countries.json": read("docs", "city", "countries.json"),
                       "github_client_id": "Iv1.rawclientid42\n"}
        env = {k: v for k, v in self.env.items() if k != "AGENCITY_GITHUB_CLIENT_ID"}
        env["AGENCITY_CITY_RAW"] = self.gh.url + "/raw"
        code, out = run_tty([os.path.join(solo, "city_join.py"), "--no-open"], env, "y", country=["XX", "jp"])
        self.assertEqual(code, 0, out)
        raw = [c[1] for c in self.gh.calls if c[1].startswith("/raw/")]
        self.assertEqual(raw, ["/raw/bin/token_meter.py", "/raw/docs/city/countries.json", "/raw/github_client_id"])
        self.assertIn("목록에 없는 나라 코드예요(XX)", out)                       # 받은 목록으로 걸러요
        self.assertIn("나라: JP(으)로 올려요", out)
        self.assertEqual(self.gh.doc(self.only_gist(), "agencity.json")["profile"], {"country": "JP"})
        device = [c[2] for c in self.gh.calls if c[:2] == ("POST", "/login/device/code")]
        self.assertEqual(device, [{"client_id": "Iv1.rawclientid42", "scope": "gist"}])
        self.assertEqual(os.listdir(solo), ["city_join.py"])

    def test_in_repo_reads_side_files(self):
        """저장소 안(bin/city_join.py)에서 돌리면 아무것도 받지 않고 옆 파일을 읽어요: 나라 목록은 docs/city/countries.json,
        client id는 github_client_id. 나라 목록이 채워져서 나라를 묻고, 목록에 없는 값은 다시 물어요."""
        env = {k: v for k, v in self.env.items() if k != "AGENCITY_GITHUB_CLIENT_ID"}
        env["AGENCITY_CITY_RAW"] = self.gh.url + "/raw"   # 받으려 들면 여기 요청이 남아요
        code, out = run_tty(self.cmd, env, "y", country=["XX", "de"])
        self.assertEqual(code, 0, out)
        self.assertEqual([c for c in self.gh.calls if c[1].startswith("/raw/")], [])
        self.assertNotIn("나라 목록을 받지 못해서", out)
        self.assertIn("목록에 없는 나라 코드예요(XX)", out)
        self.assertIn("나라: DE(으)로 올려요", out)
        cid = read("github_client_id").strip().splitlines()[0].strip()
        device = [c[2] for c in self.gh.calls if c[:2] == ("POST", "/login/device/code")]
        self.assertEqual(device, [{"client_id": cid, "scope": "gist"}])
        # --country도 같은 목록으로 받아요(목록에 없으면 거절)
        code, out = run_tty(self.cmd + ["--country", "ZZ"], env)
        self.assertNotEqual(code, 0)
        self.assertIn("두 글자", out)

    def test_dry_run_shows_country(self):
        """--dry-run은 로그인도 올리기도 안 하고, 준 나라를 보여 줘요. 하루면 'active day'(단수)예요."""
        home = os.path.join(self.tmp, "home1")
        fake_logs(home, days=(("2026-10-24T05:10:00.000Z", 1000, 160),))
        env = dict(self.env, HOME=home, LANG="en_US.UTF-8")
        r = subprocess.run([sys.executable, "-I"] + self.cmd + ["--dry-run", "--country", "KR"], env=env, stdin=subprocess.DEVNULL,
                           capture_output=True, text=True, timeout=90)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertRegex(r.stdout, r"Your total tokens: [\d,]+\n")
        self.assertRegex(r.stdout, r"\b1 active day(?!s)")
        self.assertIn("Country: KR", r.stdout)
        self.assertIn("--dry-run", r.stdout)
        self.assertEqual(self.gh.ours(), [])

    def test_overrides_only_local(self):
        """시험용 주소는 이 컴퓨터(127.0.0.1·localhost)의 것만 받아요. 다른 곳이면 기본값(진짜 GitHub)이에요."""
        probe = ("import importlib.util, sys\ns = importlib.util.spec_from_file_location('cj', sys.argv[1])\nm = importlib.util.module_from_spec(s)\n"
                 "s.loader.exec_module(m)\nprint(m.API, m.BASE, m.RAW, m.TM_BASE, m.REAL_GITHUB)")
        path = os.path.join(ROOT, "bin", "city_join.py")
        names = ("AGENCITY_GITHUB_API", "AGENCITY_GITHUB_BASE", "AGENCITY_CITY_RAW", "AGENCITY_TOKEN_METER_BASE")
        far = dict({k: "https://example.invalid/x" for k in names}, HOME=self.home, PATH="/usr/bin:/bin")
        r = subprocess.run([sys.executable, "-I", "-c", probe, path], env=far, capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("example.invalid", r.stdout)
        self.assertTrue(r.stdout.startswith("https://api.github.com https://github.com https://raw.githubusercontent.com/"), r.stdout)
        self.assertTrue(r.stdout.strip().endswith("True"), r.stdout)
        near = dict(far, AGENCITY_GITHUB_API="https://localhost:9/api", AGENCITY_CITY_RAW="http://127.0.0.1:9/raw")
        r = subprocess.run([sys.executable, "-I", "-c", probe, path], env=near, capture_output=True, text=True, timeout=30)
        self.assertIn("https://localhost:9/api https://github.com http://127.0.0.1:9/raw", r.stdout)
        self.assertTrue(r.stdout.strip().endswith("False"), r.stdout)


if __name__ == "__main__":
    unittest.main()
