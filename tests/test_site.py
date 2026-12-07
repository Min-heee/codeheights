"""코드하이츠 사이트 글과 판 번호 시험: 나라 목록, 참가 명령의 태그(package.json version과 같게), README의 참가 줄이 사이트와 같은지,
화면 글에 옛 이름(token-meter)·옛 주소가 없는지, 공개되는 것을 좁게 말하지 않는지, 꼭 있어야 하는 공개 문장, gist 설명 글.

python3 -m unittest discover -s tests      (저장소 맨 위에서)

파일만 읽어요(README의 참가 줄 비교만 node로 페이지의 함수를 돌려요. node가 없으면 그 시험만 건너뛰어요). 포트를 열지 않아요.
에이전시티 저장소의 tests/test_city.py에 있던 시험을 옮겨 와서 코드하이츠 파일(docs/*.html, README, 이슈 양식, 봇 댓글)까지 보게 넓혔어요.
참가 명령의 화면 글(bin/city_join.py의 MSG), 수집기의 터미널 글(collect.mjs의 STRINGS), 맥 메뉴바 앱 화면 글(main.swift)도 봐요.
"""
import glob
import json
import os
import re
import shutil
import unittest

from helpers import CITY, ROOT, city_js, read, run_node

# 화면 글에서 찾는 옛 이름. 값으로 남는 것만 예외예요(바꾸면 깨져요. 코드하이츠 옮기기 계획 5-D).
OLD_NAME = re.compile(r"token[-_ ]?meter", re.I)
VALUES = (
    "token-meter.json",          # gist 파일 이름(gist는 이 이름으로 찾아요)
    "(1, token-meter)",          # privacy.html: 숫자 파일의 schema·app 값 표시
    "app !== 'token-meter'",     # 페이지 코드가 보는 app 값
    "~/.token-meter/",           # 수집기가 gist id를 기억하는 로컬 폴더
    "dev.tokenmeter.mac",        # 맥 메뉴바 앱 번들 id
    "bin/token_meter.py",        # 파일 이름(옛 태그의 참가 명령도 이 경로를 받아요)
)
# 옛 주소: 어디에도(주석 포함) 남으면 안 돼요. 저장소·Pages가 codeheights로 옮겼어요.
OLD_ADDRESSES = ("min-heee/token-meter", "github.io/token-meter", "min-heee.github.io/agencity")


def screen_files():
    """사람이 읽는 파일: 사이트 페이지 전부, README, 이슈 양식, 봇 댓글(scripts/join-core.mjs)."""
    names = sorted(os.path.relpath(p, ROOT) for p in glob.glob(os.path.join(ROOT, "docs", "*.html")))
    names += ["README.md"] + sorted(os.path.relpath(p, ROOT) for p in glob.glob(os.path.join(ROOT, ".github", "ISSUE_TEMPLATE", "*")))
    return names + [os.path.join("scripts", "join-core.mjs")]


def strip_js_comments(code):
    code = re.sub(r"/\*.*?\*/", "", code, flags=re.S)
    return re.sub(r"(^|[\s;{}(),])//.*$", r"\1", code, flags=re.M)


def shown(name, text):
    """화면에 보일 수 있는 글: HTML은 주석·<style>을 빼고 <script> 안은 JS 주석만 빼요(화면 글 묶음 T와 그리는 코드의 글이 거기 있어요).
    봇 댓글은 댓글 글 묶음(WHY·TEXT·RETRY_FOOTER)만이에요. 맨 끝의 숨은 표시(HTML 주석)는 화면에 안 보여요. README·이슈 양식은 전부예요.
    참가 명령은 화면 글 묶음 MSG, 수집기는 터미널 글 묶음 STRINGS만이에요. 맥 메뉴바 앱은 주석을 뺀 소스 전부예요(화면 글이 코드 사이에 있어요)."""
    if name.endswith(".html"):
        text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
        text = re.sub(r"<style\b[^>]*>.*?</style>", "", text, flags=re.S | re.I)
        return re.sub(r"(<script\b[^>]*>)(.*?)(</script>)", lambda m: m.group(1) + strip_js_comments(m.group(2)) + m.group(3), text, flags=re.S | re.I)
    if name.endswith("join-core.mjs"):
        i, j = text.index("const WHY = {"), text.index("export function commentFor")
        part = text[i:j]
        assert "const TEXT = {" in part and "RETRY_FOOTER" in part, "봇 댓글 글 묶음을 찾지 못했어요"
        return strip_js_comments(part)
    if name == "collect.mjs":
        i, j = text.index("const STRINGS = {"), text.index("const L = (k")
        return strip_js_comments(text[i:j])
    if name.endswith("city_join.py"):
        i, j = text.index("MSG = {"), text.index('\nL = MSG["ko"]')
        return text[i:j]
    if name.endswith(".swift"):
        return strip_js_comments(text)   # Swift 주석도 // · /* */ 꼴이에요
    return text


CITY_JOIN = os.path.join("bin", "city_join.py")
MAC_APP = os.path.join("macapp", "TokenMeter", "main.swift")


class CountryList(unittest.TestCase):
    def test_countries_file(self):
        """나라 목록은 도시 페이지와 참가 명령이 같이 읽는 한 파일이에요(docs/city/countries.json)."""
        c = json.loads(read("docs", "city", "countries.json"))
        self.assertEqual(len(c), 249)
        self.assertEqual(c, sorted(set(c)))
        self.assertTrue(all(re.match(r"^[A-Z]{2}$", x) for x in c))
        for x in ("KR", "JP", "US", "DE", "GB", "TW", "PS", "XK" if "XK" in c else "KR"):
            self.assertIn(x, c)
        self.assertNotIn("XX", c)
        self.assertIn("getCapped('city/countries.json'", CITY)                       # 페이지는 docs/ 안의 상대 경로로 읽어요
        self.assertIn('COUNTRIES_PATH = "docs/city/countries.json"', read("bin", "city_join.py"))


class JoinVersion(unittest.TestCase):
    """참가 명령은 태그에 고정해요. 태그는 package.json version과 같아요(v + version). 페이지·명령·README가 같은 태그를 말해요."""

    def test_join_ref_is_version(self):
        ref = re.search(r"const JOIN_REF = '([^']+)'", CITY).group(1)
        ref_cmd = re.search(r'^REF = "([^"]+)"', read("bin", "city_join.py"), re.M).group(1)
        ver = json.loads(read("package.json"))["version"]
        self.assertEqual(ref, "v" + ver)
        self.assertEqual(ref_cmd, ref)
        readme = read("README.md")
        self.assertEqual(set(re.findall(r"/Min-heee/codeheights/(?:blob/)?([^/\s]+)/bin/city_join\.py", readme)), {ref})
        self.assertIn("const JOIN_SCRIPT = `https://raw.githubusercontent.com/Min-heee/codeheights/${JOIN_REF}/bin/city_join.py`;", CITY)
        self.assertIn("const JOIN_SOURCE = `https://github.com/Min-heee/codeheights/blob/${JOIN_REF}/bin/city_join.py`;", CITY)
        self.assertIn('REPO = "Min-heee/codeheights"', read("bin", "city_join.py"))

    @unittest.skipUnless(shutil.which("node"), "node가 없어요(페이지의 명령 만들기를 node로 돌려요)")
    def test_readme_join_line_matches_page(self):
        """README의 참가 줄은 사이트의 '내 토큰 세어 보기'가 보여 주는 명령(나라를 안 골랐을 때)과 글자까지 같아요. 스크립트 읽어 보기 링크도 같아요."""
        code = city_js("JOIN_REF", "JOIN_SCRIPT", "JOIN_SOURCE") + "\nlet joinCountry = '';\n" + city_js("joinCmd") + \
            "\nconsole.log(JSON.stringify([joinCmd(), JOIN_SOURCE]));"
        cmd, source = run_node(code)
        readme = read("README.md")
        block = re.search(r"## 참가하기\n.*?```bash\n(.*?)\n```", readme, re.S).group(1)
        self.assertEqual(block, cmd)
        self.assertIn(f"]({source})", readme)


class ScreenWords(unittest.TestCase):
    def test_no_old_name_on_screen(self):
        """대표 결정(2026-10-23)과 코드하이츠 옮기기: 화면 글에는 token-meter 이름을 쓰지 않아요. 값으로 남는 것(VALUES)만 예외예요."""
        names = screen_files() + [CITY_JOIN, "collect.mjs"]
        self.assertIn(os.path.join("docs", "index.html"), names)
        self.assertIn(os.path.join("docs", "board.html"), names)
        self.assertIn(os.path.join("docs", "privacy.html"), names)
        for name in names:
            text = shown(name, read(name))
            for v in VALUES:
                text = text.replace(v, "")
            hits = [line.strip()[:120] for line in text.splitlines() if OLD_NAME.search(line)]
            self.assertEqual(hits, [], name)

    def test_no_old_address(self):
        """옛 명단 저장소·옛 순위판·옛 공개 도시 주소가 남지 않아요(주석 포함)."""
        for name in screen_files() + [os.path.join("bin", "city_join.py"), "collect.mjs", os.path.join("docs", "board.mjs")]:
            low = read(name).lower()
            for old in OLD_ADDRESSES:
                self.assertNotIn(old, low, name)

    def test_values_still_there(self):
        """예외로 둔 값은 정말 그 자리에 있어요(목록이 낡으면 예외가 다른 글을 덮어요)."""
        privacy = read("docs", "privacy.html")
        for v in ("token-meter.json", "(1, token-meter)", "~/.token-meter/"):
            self.assertIn(v, privacy)
        self.assertIn("meterFile: 'token-meter.json'", CITY)
        self.assertIn("app !== 'token-meter'", CITY)


class PublicCopy(unittest.TestCase):
    # 공개되는 것을 실제보다 좁게 말하는 글. 올라가는 것: 숫자(토큰·횟수·환산액), 모델 이름, 날짜, 시간대, 고른 나라(+ 앱의 공개 요약)
    NARROW = ("토큰 수만", "토큰 숫자만 ", "토큰 수·모델 이름·시각만", "나가는 것: 토큰 수", "토큰 숫자와 고른 나라만", "토큰 숫자(와 고른 나라)만", "숫자(와 고른 나라)만",
              "토큰 수, 날짜별", "대화 글은 읽지 않아요", "세션 정보는 올리지", "Only token counts", "token numbers only", "Token numbers", "token count",
              "chat text is not read", "session details", "**숫자만**", "(숫자만)", "숫자만 올려", "숫자만 올라", "숫자만 공개", "numbers only", "Numbers only",
              "Only numbers go up", "only numbers go up")

    def test_public_copy_says_all_that_goes_up(self):
        """토큰 수만 올라가는 것처럼 좁게 쓰지 않아요. 횟수와 환산액도 올라가요. 로그는 읽으니 '읽지 않아요'라고 하지 않아요."""
        names = [n for n in screen_files() if not n.endswith(".mjs")] + [CITY_JOIN]
        for name in names:
            text = read(name)
            self.assertEqual([x for x in self.NARROW if x in text], [], name)
        # 코드 파일은 화면 글만 봐요: 봇 댓글, 수집기가 처음 올릴 때 터미널에 내는 글(README의 둘째 참가 길), 맥 메뉴바 앱
        for name in (os.path.join("scripts", "join-core.mjs"), "collect.mjs", MAC_APP):
            text = shown(name, read(name))
            self.assertEqual([x for x in self.NARROW if x in text], [], name)
        strings = shown("collect.mjs", read("collect.mjs"))
        self.assertIn("숫자(토큰·횟수·환산액)·모델 이름·날짜·시간대", strings)
        self.assertIn("Numbers (tokens, counts, cost estimate), model names, dates and your time zone", strings)
        self.assertEqual(shown(MAC_APP, read(MAC_APP)).count("숫자(토큰·횟수·환산액)·모델 이름·날짜·시간대"), 2)
        self.assertIn("숫자(토큰·횟수·환산액)", CITY)
        self.assertIn("numbers (tokens, counts, cost estimate)", CITY)
        for name in ("README.md", os.path.join("docs", "privacy.html"), os.path.join(".github", "ISSUE_TEMPLATE", "join.yml")):
            self.assertRegex(read(name), r"숫자(</b>)?\(토큰·횟수·환산액\)", name)

    def test_required_public_sentences(self):
        """앱을 깔지 않는 사람이 보는 꼭 있어야 하는 공개 문장(공개 문구 점검의 '파일|문장' 목록에서 도시 페이지·참가 명령 줄).
        시간대는 나라와 따로 공개되고, 나라는 시간대로 짐작하지 않고, gist 수정 기록은 공개로 남아요. 주석 줄에만 있으면 안 돼요."""
        need = (("docs/index.html", "시간대는 나라와 따로"),
                ("docs/index.html", "시간대로 짐작하지 않아요"),
                ("docs/index.html", "never guess it from your time zone"),
                ("bin/city_join.py", "나라와 따로, 늘 공개돼요"),
                ("bin/city_join.py", "지난 수정 기록까지 공개로 남아요"),
                ("bin/city_join.py", "revision history stays public"))
        for name, s in need:
            lines = [x for x in read(*name.split("/")).splitlines() if s in x and not re.match(r"\s*(//|#|/\*)", x)]
            self.assertTrue(lines, f"{name}: {s}")


class GistDescription(unittest.TestCase):
    WANT = "Code Heights \u2014 AI coding agent token usage"   # 결재 정5. U+2014(—)까지 같아야 해요

    def test_description_words_everywhere(self):
        """참가자마다 공개 gist 페이지에 보이는 설명 글은 정5 글과 글자까지 같아요: 수집기 두 벌(collect.mjs, bin/token_meter.py)과
        참가 명령의 기본값. 가져온 상수끼리 견주면 늘 통과해서, 글을 여기에 바로 적어 견줘요."""
        self.assertIn(f"export const GIST_DESCRIPTION = '{self.WANT}';", read("collect.mjs"))
        self.assertIn(f'\nGIST_DESCRIPTION = "{self.WANT}"', read("bin", "token_meter.py"))
        self.assertIn(f'getattr(tm, "GIST_DESCRIPTION", "{self.WANT}")', read(CITY_JOIN))
        for name in ("collect.mjs", os.path.join("bin", "token_meter.py"), CITY_JOIN):
            self.assertEqual(len(re.findall(r"AI coding agent token usage", read(name))), 1, name)


if __name__ == "__main__":
    unittest.main()
