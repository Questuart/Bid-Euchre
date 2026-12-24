"""Play a full match of the browser game against a local server.

Starts the app on a free port with a throwaway database, joins with a fresh invite
code, and plays until the match ends. Exits non-zero if anything goes wrong.
See SKILL.md in this folder.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
os.chdir(REPO)
# This is a standalone tool, so make the repo's packages importable from any folder.
sys.path[:0] = [str(REPO), str(REPO / "src")]

WIN_SCORE = 52
STUCK_AFTER_SECONDS = 20
VIEWPORTS = {
    "desktop": {"width": 1280, "height": 900},
    "mobile": {"width": 375, "height": 812},
}


def start_server(db_path: Path, seed: int):
    """Run the app in a background thread. Returns (server, base_url, invite_code)."""
    import httpx
    import uvicorn

    from web.app import create_app
    from web.config import HostedPlayConfig
    from web.db import (
        InviteCode,
        generate_invite_code,
        init_engine,
        make_session_factory,
    )

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    db_url = f"sqlite:///{db_path}"
    app = create_app(
        HostedPlayConfig(
            database_url=db_url,
            app_url=url,
            olsa_artifact="web/models/training_artifact_full_ols_av.json",
            gbt_artifact="web/models/training_artifact_gbt_av.json",
            test_seed=seed,
        )
    )
    server = uvicorn.Server(
        uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    )
    threading.Thread(target=server.run, daemon=True).start()

    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        try:
            if httpx.get(f"{url}/ready", timeout=2).status_code == 200:
                break
        except httpx.TransportError:
            pass
        time.sleep(0.2)
    else:
        raise SystemExit("FAIL: the server did not start within 60 seconds")

    session = make_session_factory(init_engine(db_url))()
    code = generate_invite_code()
    session.add(InviteCode(code=code, status="active", label="verify"))
    session.commit()
    session.close()
    return server, url, code


def local_script(node_modules: Path, url: str) -> Path:
    """Map https://unpkg.com/name@version[/file] to the copy in node_modules."""
    name, _, file = url.removeprefix("https://unpkg.com/").partition("/")
    package = node_modules / name.rsplit("@", 1)[0]
    if not file:
        file = json.loads((package / "package.json").read_text())["unpkg"]
    return package / file


def launch_browser(pw):
    """Use Playwright's own Chromium, or installed Chrome if that isn't available."""
    from playwright.sync_api import Error

    try:
        return pw.chromium.launch()
    except Error as exc:
        if "Executable doesn't exist" not in str(exc):
            raise
        return pw.chromium.launch(channel="chrome")


def join(page, url: str, code: str, model: str) -> None:
    page.goto(url)
    page.fill("#invite-code-input", code)
    page.click("button:has-text('Enter Game')")
    page.wait_for_url("**/play/**")
    page.fill("#nickname-input", "Verify")
    page.click("button:has-text('Set Nickname')")
    page.wait_for_selector("#onboarding, #model-select")
    for _ in range(10):
        if page.locator("#model-select").count():
            break
        page.locator("#onboarding button").last.click()
        page.wait_for_timeout(300)
    page.check(f"input[name='model_id'][value='{model}']")
    page.click("button:has-text('Start Match')")
    page.wait_for_selector("#human-hand, #bid-panel, #trick-area")


def take_turn(page, bid: bool) -> str | None:
    """Do the next available action. Returns its name, or None if nothing is ready."""

    def ready(selector: str):
        item = page.locator(selector)
        if item.count() and item.first.is_visible() and item.first.is_enabled():
            return item.first
        return None

    if button := ready("#hand-result .btn--next-hand, #hand-result .btn--see-results"):
        button.click()
        return "next-hand"
    if page.locator(".next-controls[data-auto-advance]").count():
        return None  # an AI card is being revealed; the page moves on by itself
    if page.locator("#moon-exchange-select").count():
        cards = page.locator("#moon-exchange-select button[type=button]")
        for i in range(2):
            cards.nth(i).click()
        page.click("#exchange-submit")
        return "exchange"
    if button := ready("button.btn--next-step"):
        button.click()
        return "next"
    if bid and ready("#bid-contract"):
        # The form preselects the lowest legal level, or "0" when none is left.
        if page.locator("#bid-level").input_value() != "0":
            page.select_option("#bid-contract", "S")  # this enables Submit Bid
            page.click("#bid-submit")
            return "bid"
    if button := ready("button.pass-btn"):
        button.click()
        return "pass"
    if card := ready("#human-hand button.card--legal"):
        card.click()  # one tap plays the card
        return "card"
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("/tmp/verify"))
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--model", default="bud_bot", choices=["bud_bot", "olsa"])
    parser.add_argument("--mobile", action="store_true")
    parser.add_argument("--bid", action="store_true", help="bid the minimum, not pass")
    parser.add_argument("--max-hands", type=int, default=0, help="0 plays to the end")
    parser.add_argument("--timeout", type=int, default=900, help="seconds")
    parser.add_argument(
        "--node-modules",
        type=Path,
        help="serve the page's unpkg.com scripts from this folder instead",
    )
    args = parser.parse_args()

    try:
        from playwright.sync_api import TimeoutError as PlaywrightTimeout
        from playwright.sync_api import sync_playwright
    except ImportError:
        raise SystemExit("Playwright is not installed. See SKILL.md, step 1.") from None

    args.out.mkdir(parents=True, exist_ok=True)
    problems: list[str] = []
    counts: dict[str, int] = {}
    shots: set[str] = set()
    hands_done = 0
    result_text = ""

    with tempfile.TemporaryDirectory(prefix="verify_") as tmp, sync_playwright() as pw:
        server, url, code = start_server(Path(tmp) / "game.db", args.seed)
        browser = launch_browser(pw)
        page = browser.new_page(
            viewport=VIEWPORTS["mobile" if args.mobile else "desktop"]
        )
        page.on("pageerror", lambda e: problems.append(f"JavaScript error: {e}"))
        page.on(
            "response",
            lambda r: r.status >= 500
            and problems.append(f"HTTP {r.status} from {r.request.method} {r.url}"),
        )

        page.on(
            "requestfailed",
            lambda r: "unpkg.com" in r.url
            and problems.append(
                f"Could not load {r.url}. See --node-modules in SKILL.md."
            ),
        )
        if args.node_modules:
            page.route(
                "https://unpkg.com/**",
                lambda r: r.fulfill(
                    path=local_script(args.node_modules, r.request.url)
                ),
            )

        def shot(name: str) -> None:
            if name not in shots:
                shots.add(name)
                page.wait_for_timeout(700)  # let animations finish
                page.screenshot(path=args.out / f"{name}.png", full_page=True)

        try:
            join(page, url, code, args.model)
            deadline = time.monotonic() + args.timeout
            last_progress, last_text = time.monotonic(), ""
            while not problems:
                if page.locator("#match-result").count():
                    result_text = page.locator("#match-result").inner_text()
                    page.wait_for_timeout(500)
                    shot("match-result")
                    break
                if args.max_hands and hands_done >= args.max_hands:
                    break
                for selector, name in (
                    ("#bid-panel", "bidding"),
                    ("#human-hand button.card--legal", "card-play"),
                    ("#hand-result", "hand-result"),
                    ("#moon-exchange-select", "exchange"),
                ):
                    if page.locator(selector).count():
                        shot(name)
                try:
                    action = take_turn(page, args.bid)
                except PlaywrightTimeout:
                    action = None  # the board was replaced mid-click; look again
                if action:
                    counts[action] = counts.get(action, 0) + 1
                    hands_done += action == "next-hand"
                page.wait_for_timeout(120)

                text = page.locator("#game-board").inner_text()
                if text != last_text:
                    last_progress, last_text = time.monotonic(), text
                elif time.monotonic() - last_progress > STUCK_AFTER_SECONDS:
                    problems.append("The game stopped responding")
                if time.monotonic() > deadline:
                    problems.append(f"No result after {args.timeout} seconds")
        except Exception as exc:  # report with a screenshot rather than a bare trace
            problems.append(f"{type(exc).__name__}: {exc}")
        if problems:
            shot("failure")
        browser.close()
        server.should_exit = True
        time.sleep(0.5)

    if result_text:
        scores = [int(n) for n in re.findall(r"-?\d+", result_text)]
        if not any(abs(n) >= WIN_SCORE for n in scores):
            problems.append(f"Match ended without a side reaching {WIN_SCORE}")

    print(f"Hands completed: {hands_done}. Actions: {counts}")
    if result_text:
        print("Result: " + " | ".join(result_text.split("\n")))
    print(f"Screenshots: {args.out} ({', '.join(sorted(shots))})")
    for problem in problems:
        print(f"FAIL: {problem}")
    if not problems:
        print("PASS" if result_text else "PASS (stopped early, match not finished)")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
