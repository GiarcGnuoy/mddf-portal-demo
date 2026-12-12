#!/usr/bin/env python3
"""
Guard the ONE file the public demo repository publishes.

============================================================================
WHY A PUBLIC REPOSITORY NEEDS A DIFFERENT CHECK FROM THE SOURCE ONE
============================================================================

`GiarcGnuoy/mddf-portal-demo` contains a single self-contained HTML file, built
elsewhere and pasted in. CodeQL against it would scan ~950 KB of bundled React
and report on library code nobody here wrote, burying anything real.

What actually matters about that file is different, and it is the thing
Maryland policy cares about: **it is served to the public internet, and every
person in it must be synthetic.** MD-POL-205-01 requires development and test
systems to use sanitised, de-identified or synthetic data, and this prototype
is destined for MMD IT and Maryland DoIT, who will look.

So this checks the artifact rather than the code, and it checks the properties
a human reviewer cannot hold in their head while scrolling a minified bundle.

!! IT IS DELIBERATELY NOT A LINTER. !! Every rule below is a statement somebody
would otherwise have to take on trust, phrased so that failing it is
unambiguous. Run with no arguments in the repository root.

    python3 check-published.py            # checks ./index.html
    python3 check-published.py some.html
"""

import re
import sys
from pathlib import Path

failures: list[str] = []
checks = 0


def check(label: str, condition: bool, detail: str = "") -> None:
    global checks
    checks += 1
    if condition:
        print(f"  PASS  {label}")
    else:
        print(f"  FAIL  {label}" + (f"\n          {detail}" if detail else ""))
        failures.append(label)


def main() -> int:
    target = Path(sys.argv[1] if len(sys.argv) > 1 else "index.html")
    if not target.exists():
        print(f"FATAL: {target} does not exist. Nothing was checked.")
        return 1

    html = target.read_text(encoding="utf-8", errors="replace")
    print(f"\nChecking {target} ({len(html) // 1024} KB)\n")

    # ---------------------------------------------------------- synthetic data
    #
    # !! THE MOST IMPORTANT RULE IN THIS FILE. !!
    #
    # Every phone number in the seed sits in 555-0100..555-0199 — the range
    # reserved for fiction, so a number that escapes into a screenshot, a brief
    # or this published file cannot ring a real person. A phone-shaped string
    # outside it is either a real number or a fixture that will become one when
    # somebody copies its shape.
    #
    # This is a better guard than a list of names to ban, because it needs no
    # list: it does not have to know which numbers are real to know that a
    # number is not fictional.
    phones = set(re.findall(r"\(?\b\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}\b", html))
    outside = sorted(p for p in phones if "555-01" not in p)
    check(
        f"every phone number is in the reserved fictional range ({len(phones)} found)",
        not outside,
        f"outside 555-01xx: {outside[:8]}",
    )

    # Serving MDDF officers named in project correspondence. They must never
    # reach seed data — a prototype that ships a real person's name alongside a
    # fabricated service record and a fabricated rank is the one mistake here
    # that would be genuinely hard to explain.
    real_names = [
        "Keppler", "Shaikh", "Debany", "LeCron",
        "Birckhead", "Juday", "LeCates",
    ]
    hits = {n: html.count(n) for n in real_names if html.count(n)}
    check("no serving officer's surname appears in the artifact", not hits, str(hits))

    # ------------------------------------------------------- no supply chain
    #
    # The build inlines everything. A `<script src>` or an external stylesheet
    # appearing here means the build changed shape and the published page has
    # started depending on somebody else's uptime and somebody else's integrity.
    external_script = re.findall(r"<script[^>]+\bsrc\s*=", html, re.I)
    external_style = re.findall(r'<link[^>]+href\s*=\s*["\']https?://', html, re.I)
    check("no externally loaded script", not external_script, f"{len(external_script)} found")
    check("no externally loaded stylesheet or font", not external_style,
          f"{len(external_style)} found")

    # ---------------------------------------------------------- no telemetry
    trackers = ["googletagmanager", "google-analytics", "gtag(", "sentry.io",
                "posthog", "mixpanel", "hotjar", "segment.com"]
    found = [t for t in trackers if t.lower() in html.lower()]
    check("no third-party analytics or telemetry", not found, str(found))

    # ------------------------------------------------------- no secret shapes
    #
    # Nothing in this project should ever produce one of these, which is
    # exactly why it is worth asserting: the interesting failure is the one
    # nobody predicted. `eyJ` alone is not enough — it is the base64 prefix of
    # `{"` and occurs by chance inside the embedded insignia images — so a JWT
    # is matched only in its three-part form.
    secrets = {
        "private key block": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
        "AWS access key id": r"\bAKIA[0-9A-Z]{16}\b",
        "GitHub token": r"\bgh[pousr]_[A-Za-z0-9]{36,}\b",
        "Slack token": r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b",
        "OpenAI-style key": r"\bsk-[A-Za-z0-9]{32,}\b",
        "JSON Web Token": r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b",
        "Supabase service key": r"\bservice_role\b",
    }
    for label, pattern in secrets.items():
        check(f"no {label}", not re.search(pattern, html), "")

    # --------------------------------------------------------- says what it is
    #
    # A page that looks like a real personnel system and does not say it is a
    # demonstration is the thing a member forwards to somebody who then treats
    # it as real. The banner is a security control, not decoration.
    check(
        "the artifact identifies itself as a prototype with synthetic data",
        "prototype" in html.lower() and "synthetic" in html.lower(),
    )

    print(f"\n{'=' * 62}")
    print(f"{checks - len(failures)}/{checks} checks passed.")
    if failures:
        print("\nFAILURES:")
        for f in failures:
            print("  -", f)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
