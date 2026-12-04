"""Route, template-hook, and responsive-shell regression checks."""

from __future__ import annotations

import re
from html.parser import HTMLParser
from pathlib import Path

from fastapi.testclient import TestClient
from pydantic import SecretStr

from thalven.demo import STATIC, create_demo_app
from thalven.ingestion.text_cleaning import clean_handbook_text
from thalven.settings import Settings


class TemplateInventory(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.ids: set[str] = set()
        self.attributes: set[str] = set()
        self.links: set[str] = set()
        self.tags: set[str] = set()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        self.tags.add(tag)
        if values.get("id"):
            self.ids.add(str(values["id"]))
        self.attributes.update(name for name, _ in attrs)
        href = values.get("href")
        if href and href.startswith("/") and not href.startswith("//"):
            self.links.add(href)


def _client(tmp_path: Path) -> TestClient:
    settings = Settings(
        app_env="test",
        database_url=f"sqlite:///{tmp_path / 'spatial-ui.db'}",
        jwt_secret_key=SecretStr("spatial-ui-test-signing-secret-012345"),
    )
    return TestClient(create_demo_app(settings))


def test_every_page_route_and_navigation_target_is_live(tmp_path: Path) -> None:
    with _client(tmp_path) as client:
        assert client.get("/", follow_redirects=False).status_code == 303
        login = client.post("/api/auth/login", json={
            "email": "alex.eng@thalven.ai", "password": "Password123!",
        })
        assert login.status_code == 200

        route_markers = {
            "/": "VERIFIED KNOWLEDGE INTELLIGENCE",
            "/login": "Sign in to Thalven AI",
            "/signup": "Create your account",
            "/workspace": "AI Assistant &amp; Voice Console",
            "/knowledge": "Available handbook documents",
            "/sources": "Available handbook documents",
            "/analytics": "Observed events",
            "/settings": "Preferences &amp; accessibility",
            "/security": "Red-team presets",
            "/architecture": "Defense in depth",
        }
        templates: list[str] = []
        for path, marker in route_markers.items():
            response = client.get(path, follow_redirects=False)
            assert response.status_code == 200, f"{path} returned {response.status_code}"
            assert marker in response.text, path
            inventory = TemplateInventory()
            inventory.feed(response.text)
            assert "main" in inventory.tags, f"{path} has no main landmark"
            templates.append(response.text)
            for asset in re.findall(r'''(?:src|href)=["'](/static/[^"']+)["']''', response.text):
                assert "?v=20261204" in asset, f"{path} asset is not cache busted: {asset}"
                assert client.get(asset).status_code == 200, f"{path} references missing asset {asset}"

        html = "\n".join(templates)
        inventory = TemplateInventory()
        inventory.feed(html)
        scripts = "\n".join(path.read_text(encoding="utf-8") for path in STATIC.glob("*.js"))
        referenced_ids = set(re.findall(r'''(?:qs|querySelector)\(\s*["']#([\w-]+)["']\s*\)''', scripts))
        referenced_ids.update(re.findall(r'''getElementById\(\s*["']([\w-]+)["']\s*\)''', scripts))
        generated_ids = {"commandPalette"}
        assert referenced_ids - inventory.ids - generated_ids == set(), (
            "JavaScript references IDs missing from page templates: "
            f"{sorted(referenced_ids - inventory.ids - generated_ids)}"
        )

        referenced_data = set(re.findall(r"\.dataset\.([A-Za-z_$][\w$]*)", scripts))
        dynamically_created_data = {"sourceIndex", "department", "spatialCard"}
        available_camel = {
            name[5:].split("-")[0] + "".join(part.title() for part in name[5:].split("-")[1:])
            for name in inventory.attributes if name.startswith("data-")
        }
        assert referenced_data - available_camel - dynamically_created_data == set(), (
            "JavaScript reads missing data-* hooks: "
            f"{sorted(referenced_data - available_camel - dynamically_created_data)}"
        )

        for target in ("/", "/workspace", "/knowledge", "/analytics", "/settings", "/login", "/signup", "/security", "/architecture", "/sources"):
            assert client.get(target).status_code == 200, f"navigation target {target} is not reachable"

        client.post("/api/auth/logout")
        for path in ("/workspace", "/knowledge", "/analytics", "/settings"):
            assert client.get(path, follow_redirects=False).status_code == 303


def test_responsive_breakpoints_and_message_content_rules_are_present() -> None:
    css = (STATIC / "surfaces.css").read_text(encoding="utf-8")
    assert "max-width:1023px" in css
    assert "max-width:767px" in css
    assert "max-width:420px" in css
    assert "overflow-x:clip" in css
    assert ".top.nav-open .nav" in css
    assert ".drawer{width:100vw" in css
    assert "overflow-wrap:anywhere" in css
    js = (STATIC / "workspace.js").read_text(encoding="utf-8")
    assert "AbortController" in js
    assert "markdown-table" in js
    assert "data-source-index" in js
    styles = (STATIC / "styles.css").read_text(encoding="utf-8")
    assert "button:disabled" in styles
    assert ".btn-primary" in styles and ".btn-secondary" in styles and ".btn-danger" in styles
    assert "overflow:hidden!important" in styles
    assert "vault-3d-stage" in styles


def test_theme_and_brand_styles_remain_contrasted_in_both_modes() -> None:
    styles = (STATIC / "styles.css").read_text(encoding="utf-8")
    tokens = (STATIC / "tokens.css").read_text(encoding="utf-8")
    assert '[data-theme="light"] .brand' in styles
    assert '[data-theme="light"] h1' in styles
    assert "-webkit-text-fill-color:#ffffff!important" in styles
    assert "-webkit-text-fill-color:#0b1220!important" in styles
    assert '[data-theme="light"] .card' in styles
    assert '[data-theme="light"] input' in styles
    assert '[data-theme="light"]' in tokens


def test_shared_styles_have_valid_pseudo_content_and_theme_tokens() -> None:
    css = "\n".join(path.read_text(encoding="utf-8") for path in STATIC.glob("*.css"))
    assert 'content:";position' not in css
    assert "--radius-pill:" in css
    assert "--shadow-3d:" in css
    assert (STATIC / "favicon.svg").is_file()


def test_shared_browser_controls_handle_missing_optional_resources() -> None:
    chrome = (STATIC / "app-chrome.js").read_text(encoding="utf-8")
    workspace = (STATIC / "workspace.js").read_text(encoding="utf-8")
    assert "const readPreference" in chrome and "const savePreference" in chrome
    assert "createElement(\"link\")" not in chrome
    assert 'source.source_url || "#"' not in workspace
    assert 'url.removeAttribute("href")' in workspace


def test_handbook_normalizer_removes_template_artifacts_and_keeps_readable_links() -> None:
    raw = ("---\ntitle: Frontmatter\n---\n<!-- comment -->\n# Heading {#anchor}\n"
           "{{< note >}}Keep this [link](/handbook/engineering/) text.{{< /note >}}\n"
           "| Name | Policy |\n| --- | --- |\n| Leave | Paid |")
    cleaned = clean_handbook_text(raw)
    assert "Frontmatter" not in cleaned
    assert "comment" not in cleaned
    assert "{#anchor}" not in cleaned
    assert "{{<" not in cleaned
    assert "link (https://handbook.gitlab.com/handbook/engineering/)" in cleaned
    assert "| --- |" not in cleaned and "| Name |" not in cleaned
    assert "Name · Policy" in cleaned and "Leave · Paid" in cleaned
