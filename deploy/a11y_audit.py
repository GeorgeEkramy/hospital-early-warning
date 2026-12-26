"""Audit every page in a real browser: axe rules for WCAG 2.2 A, AA and AAA, plus what axe cannot see
(reflow at 320px, 44px targets, focus that is visible and not covered). English in both themes, then Arabic,
which reads right to left.

usage: WARDWATCH_ADMIN_PASSWORD=... python deploy/a11y_audit.py BASE_URL path/to/axe.min.js [--channel msedge]

An automated audit cannot prove conformance. It does not replace testing with a screen reader by a person.
"""

import argparse
import json
import os
import secrets
import sys
from collections.abc import Callable
from pathlib import Path

from playwright.sync_api import sync_playwright

TAGS = ["wcag2a", "wcag2aa", "wcag2aaa", "wcag21a", "wcag21aa", "wcag22aa"]
SIZES = {"desktop": (1280, 900), "phone": (320, 640)}
LOCALES = Path(__file__).parents[1] / "frontend/src/i18n/locales"

AXE = """async (tags) => {
  const rules = { "color-contrast-enhanced": { enabled: true }, "target-size": { enabled: true } };
  const found = await axe.run(document, { runOnly: { type: "tag", values: tags }, rules });
  return found.violations.map((v) => {
    const where = v.nodes.slice(0, 3).map((n) => n.target.join(" ")).join(" | ");
    return `${v.id}: ${where}\n      ${(v.nodes[0].any[0]?.message ?? v.help).slice(0, 160)}`;
  });
}"""

# WCAG 2.5.5: 44 by 44 CSS pixels, except links inside a sentence.
SMALL_TARGETS = """() => [
    ...document.querySelectorAll("a[href], button, input, select, textarea, summary, [tabindex='0']"),
  ].filter((el) => {
    const box = (el.closest("label") ?? el).getBoundingClientRect();
    const hidden = !el.checkVisibility() || box.width <= 1;
    const inline = el.tagName === "A" && getComputedStyle(el).display === "inline";
    return !hidden && !inline && (box.width < 43.5 || box.height < 43.5);
  })
  .map((el) => {
    const box = el.getBoundingClientRect();
    const name = (el.getAttribute("aria-label") || el.textContent || el.getAttribute("type") || "").trim();
    const size = `${Math.round(box.width)}x${Math.round(box.height)}`;
    return `${el.tagName.toLowerCase()} "${name.slice(0, 30)}" ${size}`;
  })"""

# WCAG 2.4.7 and 2.4.12: the focused element shows an outline and nothing covers it.
FOCUS = """() => {
  const el = document.activeElement;
  if (!el || el === document.body) return null;
  const target = el.closest("label") ?? el;
  const style = getComputedStyle(target);
  const text = (el.getAttribute("aria-label") || el.textContent || "").trim().slice(0, 30);
  const name = `${el.tagName.toLowerCase()} "${text}"`;
  const problems = [];
  const outlines = [style.outlineStyle, getComputedStyle(el).outlineStyle];
  if (outlines.every((outline) => outline === "none")) problems.push("no visible focus");
  const box = target.getBoundingClientRect();
  const centre = [box.left + box.width / 2, box.top + box.height / 2];
  const points = [[box.left + 3, box.top + 3], [box.right - 3, box.bottom - 3], centre];
  const covered = points.some(([x, y]) => {
    const top = document.elementFromPoint(x, y);
    return top && !target.contains(top) && !top.contains(target);
  });
  if (covered) problems.push("focus is covered");
  return problems.length ? `${name}: ${problems.join(", ")}` : null;
}"""


class Audit:
    def __init__(self, axe: str):
        self.axe = axe
        self.problems: dict[str, list[str]] = {}  # problem -> where it was seen
        self.states = 0

    def add(self, problem: str, where: str) -> None:
        self.problems.setdefault(problem, []).append(where)

    def check(self, page, where: str) -> None:
        self.states += 1
        page.get_by_role("heading").first.wait_for()
        page.wait_for_timeout(800)
        page.wait_for_function("!document.querySelector('svg.animate-spin')")
        if not page.evaluate("typeof window.axe === 'object'"):
            page.add_script_tag(path=self.axe)
        for violation in page.evaluate(AXE, TAGS):
            self.add(violation, where)
        wide = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
        if wide > 0:
            self.add(f"reflow: the page scrolls sideways by {wide}px", where)
        for target in page.evaluate(SMALL_TARGETS):
            self.add(f"target under 44px: {target}", where)
        if not page.title().strip():
            self.add("page has no title", where)

    def walk_focus(self, page, where: str, steps: int = 40) -> None:
        for _ in range(steps):
            page.keyboard.press("Tab")
            if problem := page.evaluate(FOCUS):
                self.add(problem, where)


Say = Callable[[str], str]  # the English text of a control, to what the page shows


def open_page(audit: Audit, page, say: Say, name: str, label: str) -> None:
    menu = page.get_by_role("button", name=say("Menu"), exact=True)  # small screens fold it away
    if menu.is_visible():
        menu.click()
        audit.check(page, f"{label} menu")
    links = page.get_by_role("navigation", name=say("Main"))
    links.get_by_role("link", name=say(name), exact=True).click()
    page.get_by_role("heading", level=1, name=say(name)).wait_for()
    audit.check(page, f"{label} {name.lower()}")


def watch_example(audit: Audit, page, label: str, say: Say) -> None:
    """The front page with a made-up patient, so that the whole answer is audited."""
    page.get_by_role("button", name=say("Made-up patient {number}").replace("{number}", "1")).click()
    page.get_by_role("button", name=say("Estimate the risk")).click()
    page.get_by_role("heading", name=say("What moved the latest estimate")).wait_for()
    audit.check(page, f"{label} result")


def discharge(audit: Audit, page, base: str, label: str, say: Say) -> None:
    page.goto(f"{base}/discharge")
    # enough earlier admissions to be offered the follow-up plan as well
    for field, value in (("Hospital stays in the last year", "3"), ("Days in hospital", "8")):
        page.get_by_label(say(field), exact=True).fill(value)
    page.get_by_role("button", name=say("Estimate the chance")).click()
    page.get_by_role("heading", name=say("Follow-up to arrange")).wait_for()
    page.get_by_role("heading", name=say("What moved the estimate")).wait_for()
    audit.check(page, f"{label} discharge result")
    audit.walk_focus(page, f"{label} discharge focus", steps=25)


def console(audit: Audit, page, base: str, label: str, say: Say, password: str) -> None:
    page.goto(f"{base}/")
    page.get_by_role("heading", level=1, name=say("Watch a patient")).wait_for()
    page.get_by_label(say("Age"), exact=True).wait_for()
    audit.check(page, f"{label} front page")
    audit.walk_focus(page, f"{label} front page focus")
    page.get_by_role("button", name=say("Add laboratory results")).click()
    audit.check(page, f"{label} every row")
    watch_example(audit, page, label, say)
    page.locator("summary").last.click()
    audit.check(page, f"{label} hours as a table")
    audit.walk_focus(page, f"{label} result focus", steps=25)
    discharge(audit, page, base, label, say)

    for path, heading in (("alarms", "How often may it ring?"), ("about", "How good is it")):
        page.goto(f"{base}/{path}")
        page.get_by_role("heading", level=1, name=say(heading)).wait_for()
        page.get_by_role("table").first.wait_for()
        audit.check(page, f"{label} {path}")
        audit.walk_focus(page, f"{label} {path} focus", steps=20)

    page.goto(f"{base}/ward")
    page.get_by_text(say("This page needs an account.")).wait_for()
    audit.check(page, f"{label} needs an account")
    page.goto(f"{base}/login")
    page.get_by_label(say("Username"), exact=True).wait_for()
    audit.check(page, f"{label} sign in")
    audit.walk_focus(page, f"{label} sign in focus")
    page.get_by_role("button", name=say("Forgot your password?")).click()
    audit.check(page, f"{label} reset password")
    page.get_by_role("button", name=say("Sign in instead")).click()
    create = page.get_by_role("button", name=say("Create an account"), exact=True)
    if create.count():  # only where sign-up is open
        create.click()
        page.get_by_label(say("Username"), exact=True).fill(f"audit-{secrets.token_hex(4)}")
        secret = secrets.token_urlsafe(18)
        page.get_by_label(say("Password"), exact=True).fill(secret)
        audit.check(page, f"{label} create account")
        page.get_by_role("button", name=say("Create account"), exact=True).click()
        page.get_by_text(say("Your recovery code")).wait_for()
        audit.check(page, f"{label} recovery code")
        page.get_by_role("button", name=say("I saved it, continue")).click()
        page.goto(f"{base}/ward")  # the session comes back from its cookie
        page.get_by_text(say("No patients yet")).wait_for()
        audit.check(page, f"{label} empty ward")
        page.goto(f"{base}/account")
        page.get_by_role("heading", name=say("My account")).wait_for()
        audit.check(page, f"{label} account")
        audit.walk_focus(page, f"{label} account focus")
        page.get_by_label(say("Current password"), exact=True).last.fill(secret)
        page.get_by_label(say("I understand this cannot be undone"), exact=True).check()
        page.get_by_role("button", name=say("Delete my account")).click()
        page.get_by_text(say("Your account was deleted.")).wait_for()
        page.goto(f"{base}/login")
    page.get_by_label(say("Username"), exact=True).fill("admin")
    page.get_by_label(say("Password"), exact=True).fill(password)
    page.get_by_role("button", name=say("Sign in"), exact=True).click()
    page.get_by_role("heading", level=1, name=say("Watch a patient")).wait_for()

    # A followed patient, so that the ward and the patient page have something on them.
    watch_example(audit, page, label, say)
    page.get_by_label(say("Bed or nickname"), exact=True).fill(f"Audit {secrets.token_hex(2)}")
    page.get_by_role("button", name=say("Save to my ward")).click()
    page.get_by_role("link", name=say("Saved. Open this patient")).wait_for()
    audit.check(page, f"{label} saved")
    open_page(audit, page, say, "My ward", label)
    audit.walk_focus(page, f"{label} ward focus", steps=25)
    page.locator("main a[href^='/ward/']").first.click()
    page.get_by_role("heading", name=say("Add the next observations")).wait_for()
    audit.check(page, f"{label} one patient")
    page.get_by_role("button", name=say("Treating as sepsis")).click()
    page.get_by_role("checkbox").first.click()
    page.locator("input[type=checkbox]:checked").first.wait_for()
    page.get_by_role("button", name=say("Write the note")).click()
    page.get_by_role("heading", name=say("Recommendation")).wait_for()
    audit.check(page, f"{label} answered alarm and handover")
    page.get_by_role("button", name=say("Remove"), exact=True).click()
    audit.check(page, f"{label} confirm removal")
    page.get_by_role("button", name=say("Press again to remove for good")).click()
    page.get_by_role("heading", level=1, name=say("My ward")).wait_for()
    open_page(audit, page, say, "Admin", label)
    audit.walk_focus(page, f"{label} admin focus")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("base")
    parser.add_argument("axe")
    parser.add_argument("--channel", help="use an installed browser, for example msedge")
    args = parser.parse_args()
    base = args.base.rstrip("/")
    audit = Audit(args.axe)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel=args.channel)
        runs = [(scheme, size, "en") for scheme in ("light", "dark") for size in SIZES]
        runs += [("light", "desktop", "ar"), ("dark", "phone", "ar")]
        for scheme, size, language in runs:
            width, height = SIZES[size]
            # The site's policy blocks injected scripts, so it is bypassed to load the audit tool.
            context = browser.new_context(
                viewport={"width": width, "height": height},
                color_scheme=scheme,
                reduced_motion="reduce",
                bypass_csp=True,
            )
            context.add_init_script(f"localStorage.setItem('language', '{language}')")
            words = (
                {}
                if language == "en"
                else json.loads((LOCALES / f"{language}.json").read_text(encoding="utf-8"))
            )
            say = lambda text, words=words: words.get(text, text)  # noqa: E731
            label = f"{language}/{scheme}/{size}"
            page = context.new_page()
            console(audit, page, base, label, say, os.environ["WARDWATCH_ADMIN_PASSWORD"])
            context.close()
        browser.close()

    for problem, seen in sorted(audit.problems.items()):
        print(f"- {problem}\n      seen in {len(seen)} state(s), e.g. {', '.join(seen[:3])}")
    print(f"{audit.states} page states audited, {len(audit.problems)} distinct problem(s)")
    return 1 if audit.problems else 0


if __name__ == "__main__":
    sys.exit(main())
