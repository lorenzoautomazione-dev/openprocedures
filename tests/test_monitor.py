from datetime import date

from openprocedures.monitor import Unreachable, check, markdown_report, read_all, text_lines

URL = "https://example.org/a"
ENTRIES = [{"id": "xx-a", "sources": [{"url": URL}, {"url": "https://example.org/off", "monitor": False}]}]
DAY = date(2027, 1, 1)


def run(state, lines=None, digest=None):
    page = {"lines": lines} if lines else {"digest": digest}
    return check(ENTRIES, state, DAY, lambda url: page)


def test_text_lines_ignore_scripts_and_menus():
    html = "<nav>Menu</nav><script>var x=1</script><main><p>Fee:  <b>10 EUR</b></p><p>Within 30 days</p></main>"
    assert text_lines(html) == ["Fee: 10 EUR", "Within 30 days"]


def test_new_then_unchanged_then_changed():
    results, state = run({}, ["Fee: 10 EUR", "Same"])
    assert [r.status for r in results] == ["new"]
    results, same = run(state, ["Same", "Fee: 10 EUR"])
    assert results[0].status == "unchanged" and same == state
    results, _ = run(state, ["Fee: 12 EUR", "Same"])
    assert (results[0].status, results[0].added, results[0].removed) == ("changed", ["Fee: 12 EUR"], 1)


def test_state_never_stores_page_text():
    _, state = run({}, ["Fee: 10 EUR"])
    assert "Fee" not in str(state)


def test_changed_file():
    _, state = run({}, digest="aaa")
    results, _ = run(state, digest="bbb")
    assert results[0].status == "changed"
    assert "the file is different" in markdown_report(results)


def test_unreachable_keeps_the_old_state():
    _, state = run({}, ["Fee: 10 EUR"])

    def fail(url):
        raise Unreachable("HTTP 503")

    results, after = check(ENTRIES, state, DAY, fail)
    assert results[0].status == "unreachable" and after == state
    assert "HTTP 503" in markdown_report(results)


def test_page_text_cannot_leave_the_code_block():
    _, state = run({}, ["Old"])
    results, _ = run(state, ["``` @someone [link](https://evil.example)"])
    assert markdown_report(results).count("```") == 2


def test_timeout_skips_the_rest_of_that_host_only():
    calls = []

    def fetcher(url):
        calls.append(url)
        if "slow" in url:
            raise Unreachable("timed out")
        return {"digest": "x"}

    slow, fast = ["https://slow.example/1", "https://slow.example/2"], "https://fast.example/1"
    pages = read_all([*slow, fast], fetcher)
    assert all(isinstance(pages[url], Unreachable) for url in slow)
    assert pages[fast] == {"digest": "x"}
    assert sorted(calls) == [fast, slow[0]]


def test_session_tokens_are_ignored():
    html = "<p>tGzg7Xm939laDdBh13IwS71</p><p>Formulario 036</p><p>Umsatzsteuervoranmeldung</p>"
    assert text_lines(html) == ["Formulario 036", "Umsatzsteuervoranmeldung"]
