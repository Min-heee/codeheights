"""파이썬 시험 여러 파일이 같이 쓰는 도우미(시험 묶음은 없어요. unittest discover는 test*.py만 모아서 이 파일은 돌리지 않아요).

- ROOT(저장소 맨 위), LOCAL(프록시를 거치지 않는 여는 도구), ME(가짜 GitHub 아이디), PAGE_URL(공개 사이트 주소)
- CITY(도시 페이지 docs/index.html의 글)와 city_js(그 안의 함수·const를 이름으로 꺼내기), run_node(node로 돌려 마지막 줄의 JSON 받기)
- FakeGitHub: gist API 일부, 기기 로그인, 도시 명단(/tm/members.json), 설치 없이 받는 파일(/raw/…)을 127.0.0.1에 띄워요
- fake_logs(가짜 Claude Code 기록), run_tty(가짜 터미널에서 참가 명령 돌리기), CHROME(헤드리스 셸. 앱 Chrome은 CHROME_HEADLESS_SHELL로 줄 때만)

예전에는 에이전시티 저장소의 tests/test_city.py 하나에 있었어요. 도시 페이지와 참가 명령을 코드하이츠로 옮기면서 같이 옮겼어요.
포트는 127.0.0.1의 9760~9769번만 써요(에이전시티 시험은 9400번대라 같이 돌려도 겹치지 않아요).
임시 폴더는 TMPDIR(없으면 시스템 기본) 아래에 만들고 시험이 끝나면 지워요. 파이썬 표준 라이브러리만 써요.
"""
import glob
import json
import os
import pty
import re
import select
import shutil
import signal
import subprocess
import sys
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
LOCAL = urllib.request.build_opener(urllib.request.ProxyHandler({}))
ME = "tester"
PORTS = range(9760, 9770)
PAGE_URL = "https://min-heee.github.io/codeheights/"   # docs/index.html의 PUBLIC_URL, bin/city_join.py의 CITY_URL


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


CITY = read("docs", "index.html")


def city_js(*names):
    """도시 페이지(docs/index.html)의 맨 위 함수(function·async function)와 const·let을 이름으로 꺼내요(여러 줄 const는 괄호가 닫히는 ;까지)."""
    out = []
    for name in names:
        m = re.search(r"\n((?:async )?function " + re.escape(name) + r"\()", CITY)
        if m:
            i = CITY.index("{", CITY.index(")", m.end()))
            depth, j = 0, i
            while True:
                depth += {"{": 1, "}": -1}.get(CITY[j], 0)
                if depth == 0:
                    break
                j += 1
            out.append(CITY[m.start(1):j + 1])
            continue
        m = re.search(r"\n((?:const|let) " + re.escape(name) + r" = )", CITY)
        if not m:
            raise AssertionError(f"docs/index.html에 {name}이 없어요")
        lines, depth = [], 0
        for line in CITY[m.start(1):].split("\n"):
            lines.append(line)
            depth += sum(line.count(c) for c in "([{") - sum(line.count(c) for c in ")]}")
            if depth <= 0 and re.search(r";\s*(//.*)?$", line):
                break
        out.append("\n".join(lines))
    return "\n".join(out)


def run_node(code):
    r = subprocess.run([shutil.which("node"), "-e", code], capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise AssertionError(r.stderr[-3000:])
    return json.loads(r.stdout.strip().splitlines()[-1])


class _OneServer(ThreadingHTTPServer):
    allow_reuse_address = False   # 다른 시험 실행이 이미 쓰는 포트에는 붙지 않아요


def serve(handler):
    """9760~9769번 중 빈 포트에 바로 열어요(확인하고 놓지 않아서 동시에 도는 다른 시험과 겨루지 않아요). 못 열면 None."""
    for port in PORTS:
        try:
            srv = _OneServer(("127.0.0.1", port), handler)
        except OSError:
            continue
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        return srv
    return None


class FakeGitHub:
    """gist API 일부(user, gists 목록·하나·만들기·고치기), 기기 로그인, 도시 명단(/tm/members.json),
    설치 없이 돌릴 때 받는 파일(/raw/<저장소 안 경로>, raw에 없으면 404).
    calls에는 다른 시험 실행이 잘못 보낸 요청이 섞일 수 있어서, 엄격히 볼 때는 ours()(이 가짜가 아는 경로만)를 봐요.
    시험 묶음 하나가 한 번 띄우고, 시험마다 reset()으로 비워요(포트를 하나만 써요)."""

    PATHS = ("/login/", "/user", "/gists", "/tm/", "/raw/")

    def __init__(self):
        self.reset()
        fake = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def reply(self, code, obj):
                data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def body(self):
                n = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(n).decode("utf-8") if n else ""
                if self.headers.get("Content-Type", "").startswith("application/x-www-form-urlencoded"):
                    return {k: v[0] for k, v in parse_qs(raw).items()}
                return json.loads(raw or "{}")

            def authed(self):
                return self.headers.get("Authorization", "").startswith("Bearer ")

            def do_GET(self):
                u = urlsplit(self.path)
                fake.calls.append(("GET", u.path, None))
                if u.path.startswith("/raw/"):
                    txt = fake.raw.get(u.path[len("/raw/"):])
                    if txt is None:
                        return self.reply(404, {"message": "Not Found"})
                    data = txt.encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "text/plain; charset=utf-8")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    return self.wfile.write(data)
                if u.path == "/tm/members.json":
                    return self.reply(200, {"members": fake.members})
                if not self.authed():
                    return self.reply(401, {"message": "Bad credentials"})
                if u.path == "/user":
                    return self.reply(200, {"login": ME})
                if u.path == "/gists":
                    return self.reply(200, [fake.view(g, False) for g in fake.gists.values()])
                m = re.match(r"^/gists/([0-9a-f]+)$", u.path)
                if m and m.group(1) in fake.gists:
                    return self.reply(200, fake.view(fake.gists[m.group(1)], True))
                return self.reply(404, {"message": "Not Found"})

            def do_POST(self):
                u, b = urlsplit(self.path), self.body()
                fake.calls.append(("POST", u.path, b))
                if u.path == "/login/device/code":
                    return self.reply(200, {"device_code": "devicecode123456", "user_code": "ABCD-1234", "verification_uri": f"{fake.url}/login/device",
                                            "interval": 1, "expires_in": 120})
                if u.path == "/login/oauth/access_token":
                    return self.reply(200, {"access_token": "faketoken_1234567890", "token_type": "bearer", "scope": "gist"})
                if u.path == "/gists" and self.authed():
                    fake.seq += 1
                    gid = f"{fake.seq:04d}abcdef0123456789"
                    fake.gists[gid] = {"id": gid, "public": b.get("public") is True, "description": b.get("description"),
                                       "files": {k: v["content"] for k, v in b["files"].items() if v}, "updated_at": f"2026-10-24T00:00:{fake.seq:02d}Z"}
                    return self.reply(201, fake.view(fake.gists[gid], True))
                return self.reply(404, {"message": "Not Found"})

            def do_PATCH(self):
                u, b = urlsplit(self.path), self.body()
                fake.calls.append(("PATCH", u.path, b))
                m = re.match(r"^/gists/([0-9a-f]+)$", u.path)
                if not (m and m.group(1) in fake.gists and self.authed()):
                    return self.reply(404, {"message": "Not Found"})
                g = fake.gists[m.group(1)]
                if "description" in b:
                    g["description"] = b["description"]
                for k, v in b.get("files", {}).items():
                    if v is None:
                        g["files"].pop(k, None)
                    else:
                        g["files"][k] = v["content"]
                return self.reply(200, fake.view(g, True))

        self.srv = serve(H)
        if self.srv is None:
            raise RuntimeError(f"{PORTS[0]}~{PORTS[-1]}번에 빈 포트가 없어요")
        self.port = self.srv.server_address[1]
        self.url = f"http://127.0.0.1:{self.port}"

    def reset(self):
        self.gists, self.calls, self.members, self.seq, self.raw = {}, [], [], 0, {}

    def view(self, g, content):
        files = {k: dict({"filename": k, "truncated": False}, **({"content": v} if content else {})) for k, v in g["files"].items()}
        return {"id": g["id"], "public": g["public"], "owner": {"login": ME}, "description": g.get("description"), "files": files,
                "updated_at": g["updated_at"], "html_url": f"https://gist.github.com/{ME}/{g['id']}"}

    def add(self, files):
        self.seq += 1
        gid = f"{self.seq:04d}fedcba9876543210"
        self.gists[gid] = {"id": gid, "public": True, "description": "x", "files": dict(files), "updated_at": f"2026-10-23T00:00:{self.seq:02d}Z"}
        return gid

    def doc(self, gid, name):
        t = self.gists[gid]["files"].get(name)
        return None if t is None else json.loads(t)

    def ours(self):
        """이 가짜가 아는 경로로 온 요청만(다른 시험 실행이 잘못 보낸 GET / 같은 건 빼요)."""
        return [c for c in self.calls if c[1] == "/user" or c[1].startswith(self.PATHS)]

    def writes(self):
        return [c for c in self.calls if c[0] in ("PATCH",) or (c[0] == "POST" and c[1] == "/gists")]

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


def fake_logs(home, days=(("2026-10-23T03:00:00.000Z", 1200, 340), ("2026-10-24T05:10:00.000Z", 5000, 900))):
    d = os.path.join(home, ".claude", "projects", "p1")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "s.jsonl"), "w", encoding="utf-8") as f:
        for i, (ts, inp, out) in enumerate(days):
            f.write(json.dumps({"type": "assistant", "timestamp": ts, "sessionId": "s1", "requestId": f"r{i}",
                                "message": {"id": f"m{i}", "model": "claude-opus-5-5", "usage": {"input_tokens": inp, "output_tokens": out,
                                                                                               "cache_creation_input_tokens": 100, "cache_read_input_tokens": 2000}}}) + "\n")


COUNTRY_ASK = ("= 빼기): ".encode("utf-8"), b"= remove): ")   # city_join.py의 나라 물음 끝(한국어·English)


def run_tty(args, env, answer=None, timeout=90, country=""):
    """가짜 터미널에서 돌려요(명령이 /dev/tty로 나라와 [y/N]을 묻는 걸 시험). (종료 코드, 화면 글)
    answer: '[y/N]'에 한 번 칠 답. country: 나라 물음에 칠 답(목록이면 물을 때마다 차례로, 모자라면 엔터). None이면 답하지 않아요.
    시간이 다 되면 명령을 끝내요(물음에 답하지 않아 멈춰 있어도 시험이 끝나요)."""
    replies = [] if country is None else list(country) if isinstance(country, (list, tuple)) else [country]
    pid, fd = pty.fork()
    if pid == 0:
        try:
            os.execve(sys.executable, [sys.executable, "-I"] + args, env)
        finally:
            os._exit(127)
    out, asked, n_c, end = b"", False, 0, time.time() + timeout
    while time.time() < end:
        r, _, _ = select.select([fd], [], [], 1)
        if not r:
            try:
                done, status = os.waitpid(pid, os.WNOHANG)
            except ChildProcessError:
                break
            if done:
                return os.waitstatus_to_exitcode(status), out.decode("utf-8", "replace")
            continue
        try:
            chunk = os.read(fd, 4096)
        except OSError:
            break
        if not chunk:
            break
        out += chunk
        if country is not None:
            while n_c < sum(out.count(m) for m in COUNTRY_ASK):
                os.write(fd, ((replies[n_c] if n_c < len(replies) else "") + "\n").encode())
                n_c += 1
        if answer is not None and not asked and b"[y/N]" in out:
            os.write(fd, (answer + "\n").encode())
            asked = True
    if time.time() >= end:
        try:
            os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    _, status = os.waitpid(pid, 0)
    os.close(fd)
    return os.waitstatus_to_exitcode(status), out.decode("utf-8", "replace")


# 헤드리스 셸(Playwright·Puppeteer가 받아둬요)만 저절로 찾아요. 앱 Chrome은 켤 때마다 Dock에 빈 아이콘이 잠깐 떠서 저절로 고르지 않아요.
# - CHROME_HEADLESS_SHELL=<실행 파일 경로>를 주면 그것만 써요. 앱 Chrome을 쓰고 싶은 사람도 이 변수로 따로 켜요.
# - 시험을 HOME을 임시 폴더로 바꿔 돌려도 찾게, ~ 말고 계정의 진짜 홈 폴더에 받아 둔 셸도 봐요.
# - 못 찾으면 CHROME은 None이고 화면 시험(CityScreen)만 건너뛰어요.
def _homes():
    out = [os.path.expanduser("~")]
    try:
        import pwd
        out.append(pwd.getpwuid(os.getuid()).pw_dir)
    except (ImportError, KeyError):
        pass
    return list(dict.fromkeys(h for h in out if h and h != "~"))


SHELL_GLOBS = ("Library/Caches/ms-playwright/chromium_headless_shell-*/chrome-headless-shell-*/chrome-headless-shell",
               ".cache/ms-playwright/chromium_headless_shell-*/chrome-*/headless_shell",
               ".cache/puppeteer/chrome-headless-shell/*/chrome-headless-shell-*/chrome-headless-shell")
SHELLS = sorted({p for h in _homes() for g in SHELL_GLOBS for p in glob.glob(os.path.join(h, g))}, reverse=True)
CHROME_WANTED = os.environ.get("CHROME_HEADLESS_SHELL", "")
CHROME = next((os.path.realpath(c) for c in ((CHROME_WANTED,) if CHROME_WANTED else (shutil.which("chrome-headless-shell"), *SHELLS))
               if c and os.path.exists(c)), None)
# realpath: 링크로 걸어 둔 셸은 옆 자원 파일을 못 찾아 바로 꺼져요(운전기가 아무것도 적지 못해요)
