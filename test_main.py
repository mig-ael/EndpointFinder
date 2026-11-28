#tests for main.py, serves fixture files from a local http.server (stdlib only + requests already needed by main)
import builtins, contextlib, functools, http.server, io, os, subprocess, sys, tempfile, threading, unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE) #main.py opens keysList.txt / ignoreKeysList.txt by relative path
sys.path.insert(0, HERE)
import main


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args): #keep test output clean
        pass


def setUpModule():
    global server, base, tmp
    tmp = tempfile.TemporaryDirectory()
    handler = functools.partial(QuietHandler, directory=tmp.name)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler) #port 0 = any free port
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}"

    files = {
        "a/b/page.html": f"""<html><head>
<script src="/static/root.js"></script>
<script src='bare.js'></script>
<script src="./dot.js"></script>
<script src="../up.js"></script>
<script src="{base}/static/abs.js"></script>
<script src="/static/root.js"></script>
</head></html>""",
        "static/root.js": 'const api_key = "rootvalue";\n',
        "a/b/bare.js": 'var secret = "barevalue";\n',
        "a/b/dot.js": 'let access_token = "dotvalue";\n',
        "a/up.js": 'var password = "upvalue";\n',
        "static/abs.js": 'const bearer = "absvalue";\n',
        "clean/page.html": '<script src="clean.js"></script>',
        "clean/clean.js": "var x = 1;\nfunction add(a, b) { return a + b; }\n",
    }
    for path, text in files.items():
        full = os.path.join(tmp.name, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w") as f:
            f.write(text)


def tearDownModule():
    server.shutdown()
    server.server_close()
    tmp.cleanup()


def run(func, *args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        result = func(*args)
    return result, out.getvalue()


class TestMain(unittest.TestCase):
    def test_paths_resolved_and_deduped(self):
        urls, out = run(main.get_js, base + "/a/b/page.html")
        self.assertEqual(urls, [
            base + "/static/root.js", #root-relative
            base + "/a/b/bare.js",    #bare, single-quoted
            base + "/a/b/dot.js",     #./
            base + "/a/up.js",        #../
            base + "/static/abs.js",  #absolute
        ]) #duplicate /static/root.js only listed once
        self.assertIn(".js Files Found: 5", out)

    def test_every_script_scanned(self):
        _, out = run(lambda: main.check_js(main.get_js(base + "/a/b/page.html")))
        for value in ["rootvalue", "barevalue", "dotvalue", "upvalue", "absvalue"]:
            self.assertIn(value, out)
        self.assertNotIn("[!] Error fetching", out)
        self.assertNotIn("No matches found", out)

    def test_no_matches(self):
        _, out = run(lambda: main.check_js(main.get_js(base + "/clean/page.html")))
        self.assertIn("No matches found", out)
        _, out = run(main.foundKeys, [])
        self.assertIn("No matches found", out)

    def test_404_page(self):
        urls, out = run(main.get_js, base + "/missing.html")
        self.assertEqual(urls, [])
        self.assertIn("Failed to retrieve page 404", out)
        _, out = run(main.check_js, urls)
        self.assertIn("No matches found", out)

    def test_unreachable_host(self):
        urls, out = run(main.get_js, "http://127.0.0.1:1/") #port 1: connection refused
        self.assertEqual(urls, [])
        self.assertIn("[!] Error fetching", out)

    def test_scheme_handling(self):
        def scan(typed):
            with mock.patch.object(builtins, "input", side_effect=[typed, EOFError]), \
                 mock.patch.object(main, "check_js") as check, \
                 mock.patch.object(main, "get_js", return_value=[]) as get:
                with self.assertRaises(EOFError): #EOFError ends the endless prompt loop
                    main.main()
            return get.call_args.args[0]
        self.assertEqual(scan("http://site.com"), "http://site.com")
        self.assertEqual(scan("https://site.com"), "https://site.com")
        self.assertEqual(scan("site.com"), "https://site.com")
        self.assertEqual(scan("site.com:8080/x"), "https://site.com:8080/x")

    def test_full_flow_keeps_http(self):
        with mock.patch.object(builtins, "input", side_effect=[base + "/a/b/page.html", EOFError]):
            out = io.StringIO()
            with contextlib.redirect_stdout(out), self.assertRaises(EOFError):
                main.main()
        self.assertIn("[URL] " + base + "/static/root.js", out.getvalue())
        self.assertNotIn("https://http", out.getvalue())

    def test_import_does_not_prompt(self):
        result = subprocess.run(
            [sys.executable, "-I", "-c", "import sys; sys.path.insert(0, '.'); import main"],
            cwd=HERE, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("URL to Scan", result.stdout)


if __name__ == "__main__":
    unittest.main()
