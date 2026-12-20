"""Build the public research CV from the approved homepage; stdlib, no network.

The homepage is the only factual inventory. Explicit field extraction keeps its
navigation, scripts, images, review tallies and citation controls out of the CV.
Run with --check to detect missing or stale output without writing anything.
"""
from __future__ import annotations

import argparse
import re
import sys
from ipaddress import ip_address
from html import escape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://shivamnegi92.github.io/"
EMAIL = "shivamnegi92@gmail.com"
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
OMIT = {"script", "style", "button", "svg", "img", "nav", "iframe", "template"}
PRIVATE = re.compile(
    r"eb-?1a?|uscis|petition|immigration|green card|evidence ledger|manuscript id|"
    r"negi\.sh@(?:northeastern\.edu|husky\.neu\.edu)|squiggly|mgps|global tech|"
    r"\b(?:BDR-D-\d|TNNLS-20\d\d|TCSVT-\d|CSUR-20\d\d|TII-\d\d-|Access-20\d\d-\d)",
    re.IGNORECASE,
)


class Node:
    """Small read-only-after-parse tree, not a general DOM implementation."""

    def __init__(self, tag="root", attrs=()):
        self.tag = tag
        self.attrs = dict(attrs)
        self.children = []

    def has_class(self, value):
        return value in self.attrs.get("class", "").split()

    def find(self, *, tag=None, cls=None, id=None):
        found = []
        for child in self.children:
            if isinstance(child, Node) and child.tag not in OMIT:
                if ((tag is None or child.tag == tag)
                        and (cls is None or child.has_class(cls))
                        and (id is None or child.attrs.get("id") == id)):
                    found.append(child)
                found.extend(child.find(tag=tag, cls=cls, id=id))
        return found

    def one(self, **selector):
        found = self.find(**selector)
        if len(found) != 1:
            raise ValueError(f"Expected one source field {selector}; found {len(found)}")
        if not found[0].text():
            raise ValueError(f"Empty source field {selector}")
        return found[0]

    def text(self):
        if self.tag in OMIT:
            return ""
        if self.tag == "br":
            return " "
        return " ".join("".join(
            child.text() if isinstance(child, Node) else child
            for child in self.children
        ).split())


class SourceParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node()
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs)
        self.stack[-1].children.append(node)
        if tag not in VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                break

    def handle_data(self, data):
        self.stack[-1].children.append(data)


def normalize_href(value):
    """Resolve homepage-relative public links; reject active/local/credential URLs."""
    if not value or value != value.strip() or re.search(r"[\x00-\x20\\\x7f]", value):
        raise ValueError("Unsafe source link")
    if value.startswith("//"):
        raise ValueError("Protocol-relative source links are not allowed")
    parsed = urlsplit(value)
    if parsed.scheme == "mailto" and value == f"mailto:{EMAIL}":
        return value
    absolute = urljoin(SITE, value)
    parsed = urlsplit(absolute)
    if (parsed.scheme != "https" or not parsed.hostname
            or parsed.username is not None or parsed.password is not None):
        raise ValueError("Only public HTTPS links and the approved email are allowed")
    if parsed.port == 0:  # Access also rejects malformed and out-of-range ports.
        raise ValueError("Invalid public HTTPS port")
    hostname = parsed.hostname.rstrip(".").lower()
    try:
        address = ip_address(hostname)
    except ValueError:
        labels = hostname.split(".")
        internal_suffixes = {"localhost", "local", "internal", "localdomain", "lan",
                             "home", "corp", "test", "invalid", "example", "onion"}
        if (len(hostname) > 253 or len(labels) < 2 or labels[-1] in internal_suffixes
                or not labels[-1][0:1].isalpha()
                or any(not re.fullmatch(r"(?!-)[a-z0-9-]{1,63}(?<!-)", label)
                       for label in labels)):
            raise ValueError("A public hostname is required")
    else:
        if not address.is_global or address.is_multicast:
            raise ValueError("Non-public IP destinations are not allowed")
    return absolute


def link(label, href):
    return f'<a href="{escape(normalize_href(href), quote=True)}">{escape(label)}</a>'


def inline(node):
    """Rebuild a tiny safe inline subset; never copy source attributes or markup."""
    if isinstance(node, str):
        return escape(node)
    if node.tag in OMIT:
        return ""
    children = "".join(inline(child) for child in node.children)
    if node.tag == "a":
        return link(node.text(), node.attrs.get("href", ""))
    if node.tag in {"em", "i", "strong", "b"}:
        return f"<{node.tag}>{children}</{node.tag}>"
    return children


def section(id, title, body):
    return f'<section id="{id}" aria-labelledby="{id}-title">\n<h2 id="{id}-title">{title}</h2>\n{body}\n</section>'


def publications(group, published):
    items = group.find(cls="pub")
    if not items:
        raise ValueError("No source publications")
    output = []
    for item in items:
        title = item.one(cls="pub-title")
        authors = item.one(cls="authors").text()
        venue = item.one(cls="venue").text()
        if published:
            status = "Published paper"
        elif "preprint" in venue.lower():
            status = "Preprint; not peer-reviewed"
        elif "dataset" in venue.lower():
            status = "Dataset; not peer-reviewed"
        else:
            raise ValueError("Unrecognized preprint/dataset status")
        heading = link(title.text(), title.attrs["href"]) if "href" in title.attrs else escape(title.text())
        output.append(f'<li class="publication"><p class="entry-title">{heading}</p>'
                      f'<p>{escape(authors)}</p><p>{escape(venue.rstrip("."))}. '
                      f'<span class="status">{status}.</span></p></li>')
    return '<ol class="publications">\n' + "\n".join(output) + "\n</ol>"


def render_cv(source):
    """Return deterministic HTML or raise ValueError if the source contract drifts."""
    parser = SourceParser()
    parser.feed(source)
    root = parser.root
    profile = root.one(id="profile")
    name = profile.one(tag="h1").text()
    role = " ".join("".join(
        " · " if isinstance(child, Node) and child.tag == "br"
        else child.text() if isinstance(child, Node) else child
        for child in profile.one(cls="role").children
    ).split())
    email = profile.one(cls="email").one(tag="a")
    if email.text() != EMAIL or email.attrs.get("href") != f"mailto:{EMAIL}":
        raise ValueError("Homepage must use the approved public email")
    interests_heading = [node for node in profile.find(tag="h2") if node.text() == "Research interests"]
    if len(interests_heading) != 1:
        raise ValueError("Missing research interests heading")
    siblings = profile.children
    after_heading = siblings[siblings.index(interests_heading[0]) + 1:]
    interests = next((node for node in after_heading if isinstance(node, Node)), None)
    if interests is None or interests.tag != "ul" or not interests.find(tag="li"):
        raise ValueError("Missing research interests list")

    pubs = root.one(id="publications")
    published = publications(pubs.one(id="published"), True)
    preprints = publications(pubs.one(id="preprints"), False)
    review = root.one(id="review")
    # Venue cards have their own paragraphs: the aggregate is a direct child.
    aggregates = [node for node in review.children if isinstance(node, Node) and node.tag == "p"]
    if len(aggregates) != 1 or not aggregates[0].text():
        raise ValueError("Missing peer-review aggregate")
    aggregate = aggregates[0].text()
    venues = review.find(cls="card-title")
    if not venues:
        raise ValueError("Missing peer-review venues")
    service = f'<p>{escape(aggregate)}</p><p>' + "; ".join(escape(node.text()) for node in venues) + ".</p>"

    talks = root.one(id="speaking").find(cls="talk-card")
    if not talks:
        raise ValueError("Missing delivered talks")
    engagements = []
    for talk in talks:
        title = talk.one(tag="h3")
        date = talk.one(cls="when")
        metadata = talk.find(cls="meta")
        if not metadata or not metadata[0].text():
            raise ValueError("Missing talk host")
        details = " ".join(node.text() for node in metadata)
        sources = talk.find(tag="a")
        references = " · ".join(link(node.text() or "Public source", node.attrs.get("href", "")) for node in sources)
        engagements.append('<li class="talk"><p class="entry-title">' + escape(title.text())
                           + '</p><p>' + escape(date.text()) + ". " + escape(details)
                           + (" " + references if references else "") + "</p></li>")

    career = root.one(id="career")
    jobs = career.one(cls="career").find(tag="li")
    if not jobs or jobs[0].one(tag="b").text() != "Walmart":
        raise ValueError("Expected current employer Walmart")
    for job in jobs:
        job.one(cls="when")
    education_note = career.one(cls="note").text()
    education = re.search(r"Education:\s*(.+?)(?:\s*Tools:|$)", education_note)
    if education is None:
        raise ValueError("Missing source education")
    experience = '<ul class="experience">' + "\n".join('<li>' + inline(job) + '</li>' for job in jobs) + '</ul>'
    body = [section("interests", "Research interests", '<p>' + "; ".join(escape(node.text()) for node in interests.find(tag="li")) + '.</p>'),
            section("published", "Published papers", published),
            section("preprints", "Preprints and datasets", preprints),
            section("review", "Peer review", service),
            section("speaking", "Completed speaking engagements", '<ul class="talks">' + "\n".join(engagements) + '</ul>'),
            section("career", "Experience", experience),
            section("education", "Education", '<p>' + escape(education.group(1).strip()) + '</p>')]
    press = root.find(id="press")
    if press:
        if len(press) != 1 or press[0].tag != "section":
            raise ValueError("Expected one Press section")
        blocks = [node for node in press[0].find() if node.tag in {"p", "h3", "h4"}]
        if not blocks:
            blocks = press[0].find(tag="li")
        if not blocks:
            raise ValueError("Empty Press section")
        body.append(section("press", "Press", "\n".join(
            ('<p class="entry-title">' if node.tag in {"h3", "h4"} else '<p>')
            + inline(node) + '</p>' for node in blocks)))
    output = '\n'.join([
        '<!doctype html>',
        '<!-- Generated by tools/build_cv.py from index.html. DO NOT EDIT. -->',
        '<html lang="en">', '<head>', '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f'<title>{escape(name)} — Research CV</title>',
        f'<link rel="canonical" href="{SITE}cv/">',
        '<link rel="stylesheet" href="/css/tokens.css">',
        '<link rel="stylesheet" href="/css/cv.css">',
        '</head>', '<body>', '<a class="skip-link" href="#main">Skip to content</a>',
        '<main id="main">', '<header>', f'<h1>{escape(name)}</h1>',
        '<p class="subtitle">Research curriculum vitae</p>',
        f'<p>{escape(role)} · {escape(jobs[0].one(tag="b").text())}</p>',
        '<p class="contact">' + link(EMAIL, email.attrs['href']) + ' · '
        + link('shivamnegi92.github.io', SITE) + '</p>',
        '<p class="download">' + link('Download research CV (PDF)', 'files/Shivam-Negi-Research-CV.pdf') + '</p>',
        '</header>', *body, '</main>', '</body>', '</html>', '',
    ])
    if PRIVATE.search(output):
        raise ValueError("Non-public or obsolete content detected in selected source fields")
    return output


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail if generated CV is missing or stale")
    parser.add_argument("--source", type=Path, default=ROOT / "index.html")
    parser.add_argument("--output", type=Path, default=ROOT / "cv/index.html")
    args = parser.parse_args(argv)
    try:
        output = render_cv(args.source.read_text(encoding="utf-8"))
        if args.check:
            if not args.output.exists() or args.output.read_text(encoding="utf-8") != output:
                print(f"Stale or missing generated CV: {args.output}", file=sys.stderr)
                return 1
            print(f"CV is current: {args.output}")
        else:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(output, encoding="utf-8")
            print(f"Built {args.output}")
    except (OSError, ValueError) as error:
        print(f"CV build failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
