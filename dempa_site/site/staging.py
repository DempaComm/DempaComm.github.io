"""Transactional, independently testable stages for publishing the static site."""

from __future__ import annotations

import shutil
import tempfile
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

from dempa_site.catalog.metadata import (
    PaperSource,
    SiteCatalog,
    collect_metadata,
    rendered_keywords,
)
from dempa_site.config import MATH_SECTION_DETAILS, MATH_TOPICS, SITE_URL
from dempa_site.errors import PaperToolError
from dempa_site.files import write_json
from dempa_site.features import (
    FeatureResult,
    FunctionFeature,
    SiteFeature,
    configured_features,
    run_site_features,
)
from dempa_site.features.statements import indexed_statements
from dempa_site.features.proof_comparisons import proof_comparisons
from dempa_site.features.paper_capabilities import paper_capabilities
from dempa_site.features.reading_paths import paths_for_paper
from dempa_site.features.relations import related_by_paper, rendered_related
from dempa_site.features.citations import bibliography_links, rendered_citations
from dempa_site.features.base import FeatureGenerator
from dempa_site.paths import RepositoryPaths, safe_relative_path
from dempa_site.protection.hashes import protected_file_errors
from dempa_site.site.cards import has_pdf
from dempa_site.site.assets import copy_site_assets
from dempa_site.site.discovery import paper_summary_data
from dempa_site.site.feeds import rendered_feed
from dempa_site.site.links import local_link_errors
from dempa_site.site.html_view import rendered_public_html
from dempa_site.site.rendering import (
    papers_for_math_topic,
    rendered_archive_page,
    rendered_full_text_search_page,
    rendered_home_page,
    rendered_math_page,
    rendered_math_section_page,
    rendered_math_topic_page,
    rendered_not_found_page,
    rendered_paper_page,
    rendered_tag_page,
)
from dempa_site.site.pages.archive import grouped_archive_years, rendered_archive_year_page
from dempa_site.site.sitemap import rendered_sitemap
from dempa_site.site.revisions import revision_link





class StageFeature(FunctionFeature):
    """Compatibility adapter for the Phase 5 ``generate=`` constructor."""

    def __init__(
        self,
        name: str,
        generate: FeatureGenerator,
        required: bool = False,
        paper_slug: str = "",
    ) -> None:
        super().__init__(
            name=name,
            generator=generate,
            required=required,
            paper_slug=paper_slug,
        )


@dataclass
class StageContext:
    paths: RepositoryPaths
    destination: Path
    working_output: Path
    catalog: SiteCatalog
    feature_results: list[FeatureResult] = field(default_factory=list)


@dataclass(frozen=True)
class StageReport:
    destination: Path
    paper_count: int
    feature_results: tuple[FeatureResult, ...]


def validate_stage_sources(
    paths: RepositoryPaths, selected: list[PaperSource]
) -> None:
    """Reject changed protected files and stale generated catalog metadata."""
    errors: list[str] = []
    for manifest_path, paper in selected:
        errors.extend(protected_file_errors(manifest_path, paper, PaperToolError))
    if errors:
        details = "\n".join(f"ERR {error}" for error in errors)
        raise PaperToolError(
            "refusing to stage files that failed verification\n" + details
        )

    if rendered_home_page(selected) != paths.index.read_text(encoding="utf-8"):
        raise PaperToolError("refusing to stage a stale index.html")
    for manifest_path, paper in selected:
        keyword_path = manifest_path.parent / "keywords.txt"
        if (
            not keyword_path.is_file()
            or keyword_path.read_text(encoding="utf-8") != rendered_keywords(paper)
        ):
            raise PaperToolError(
                f"refusing to stage stale keywords.txt for {paper.slug}"
            )


def generate_static_pages(context: StageContext) -> None:
    """Generate the basic HTML pages without copying public source files."""
    output = context.working_output
    selected = context.catalog.selected
    shutil.copy2(context.paths.index, output / "index.html")

    archive_dir = output / "archive"
    archive_dir.mkdir()
    (archive_dir / "index.html").write_text(
        rendered_archive_page(selected), encoding="utf-8"
    )
    for year, papers in grouped_archive_years(selected).items():
        year_dir = archive_dir / str(year)
        year_dir.mkdir()
        (year_dir / "index.html").write_text(
            rendered_archive_year_page(year, papers), encoding="utf-8"
        )
    (output / "404.html").write_text(rendered_not_found_page(), encoding="utf-8")

    search_dir = output / "search"
    search_dir.mkdir()
    (search_dir / "index.html").write_text(
        rendered_full_text_search_page(selected), encoding="utf-8"
    )

    reading_paths = paths_for_paper(context.catalog)
    related = related_by_paper(context.catalog)
    citations = rendered_citations(context.catalog)
    capabilities = paper_capabilities(context.catalog)
    all_papers = [paper for _, paper in selected]
    for _, paper in selected:
        target_dir = output / "papers" / paper.slug
        target_dir.mkdir(parents=True)
        (target_dir / "index.html").write_text(
            rendered_paper_page(
                paper, reading_paths.get(paper.slug, ()), capabilities[paper.slug].statement_count,
                rendered_related(related[paper.slug], "../", "/"),
                citations.get(paper.slug, ""),
            ), encoding="utf-8"
        )

    for tag, papers in context.catalog.tags.items():
        if tag in {".", ".."} or "/" in tag or "\0" in tag:
            raise PaperToolError(f"tag cannot be used as a page path: {tag!r}")
        tag_dir = output / "tags" / tag
        tag_dir.mkdir(parents=True)
        (tag_dir / "index.html").write_text(
            rendered_tag_page(tag, papers), encoding="utf-8"
        )

    math_dir = output / "math"
    math_dir.mkdir()
    (math_dir / "index.html").write_text(
        rendered_math_page(selected), encoding="utf-8"
    )
    for section, papers in context.catalog.math_sections.items():
        section_dir = math_dir / str(MATH_SECTION_DETAILS[section]["slug"])
        section_dir.mkdir()
        (section_dir / "index.html").write_text(
            rendered_math_section_page(section, papers, all_papers), encoding="utf-8"
        )
    topic_dir = math_dir / "topics"
    topic_dir.mkdir()
    for topic in MATH_TOPICS:
        target = topic_dir / topic.slug
        target.mkdir()
        (target / "index.html").write_text(
            rendered_math_topic_page(
                topic, papers_for_math_topic(topic, all_papers)
            ),
            encoding="utf-8",
        )

    # Public navigation features are centrally registered and isolated from
    # one another. They are required, so a failure keeps the previous site.
    generate_additional_features(context, configured_features())


def copy_public_files(context: StageContext) -> None:
    """Copy site assets, protected public files, PDFs, and compatibility routes."""
    output = context.working_output
    root = context.paths.root
    copy_site_assets(root, output)
    comparisons = proof_comparisons(context.catalog, indexed_statements(context.catalog))
    references = bibliography_links(context.catalog)

    for manifest_path, paper in context.catalog.selected:
        source_dir = manifest_path.parent
        target_dir = output / "papers" / paper.slug
        shutil.copy2(manifest_path, target_dir / "paper.json")
        shutil.copy2(source_dir / "keywords.txt", target_dir / "keywords.txt")
        readme = source_dir / "README.md"
        if readme.is_file():
            shutil.copy2(readme, target_dir / "README.md")
        for entry in paper.files:
            if not entry.public:
                continue
            relative = safe_relative_path(entry.path, PaperToolError)
            target = target_dir / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source_dir / relative, target)
            if entry.role == "derived-html":
                main = paper.html_version and entry.path == paper.html_version.path
                prefix = "../" * (len(relative.parts) - 1)
                target.write_text(
                    rendered_public_html(
                        (source_dir / relative).read_text(encoding="utf-8"),
                        revision_link(paper, prefix),
                        comparisons.by_paper.get(paper.slug) if main else None,
                        references.get(paper.slug) if main else None,
                        pdf_href=prefix + "main.pdf" if has_pdf(paper) else "",
                    ),
                    encoding="utf-8",
                )
        if paper.build.enabled:
            pdf = source_dir / "main.pdf"
            if not pdf.is_file():
                raise PaperToolError(f"generated PDF is missing: {pdf}")
            shutil.copy2(pdf, target_dir / "main.pdf")
        elif has_pdf(paper):
            shutil.copy2(source_dir / "published.pdf", target_dir / "main.pdf")

        for legacy_slug in paper.legacy_slugs:
            legacy_dir = output / "papers" / legacy_slug
            if legacy_dir.exists():
                raise PaperToolError(f"legacy slug collision: {legacy_slug}")
            shutil.copytree(target_dir, legacy_dir)


def generate_discovery_files(context: StageContext) -> None:
    """Generate RSS, sitemap, and crawler instructions."""
    output = context.working_output
    selected = context.catalog.selected
    (output / "feed.xml").write_text(rendered_feed(selected), encoding="utf-8")
    (output / "sitemap.xml").write_text(
        rendered_sitemap(
            selected,
            sorted({item.paper_slug[:4] for item in indexed_statements(context.catalog)}),
        ),
        encoding="utf-8",
    )
    (output / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\n",
        encoding="utf-8",
    )
    write_json(output / "papers-summary.json", paper_summary_data(selected))


def generate_additional_features(
    context: StageContext, features: Iterable[SiteFeature]
) -> None:
    """Run each feature in isolation and record required/optional outcomes."""
    context.feature_results.extend(
        run_site_features(
            context.catalog,
            context.working_output,
            context.working_output.parent,
            features,
        )
    )


def check_generated_links(context: StageContext) -> None:
    errors = local_link_errors(context.working_output)
    if errors:
        details = "\n".join(f"ERR {error}" for error in errors)
        raise PaperToolError(
            f"refusing to publish a site with {len(errors)} broken link(s)\n{details}"
        )


def _remove_path(path: Path) -> None:
    if path.is_symlink() or path.is_file():
        path.unlink(missing_ok=True)
    elif path.exists():
        shutil.rmtree(path)


def promote_staged_site(working_output: Path, destination: Path) -> None:
    """Replace the completed destination, restoring the old site on failure."""
    backup = destination.with_name(
        f".{destination.name}.backup-{uuid.uuid4().hex}"
    )
    had_destination = destination.exists()
    if had_destination:
        destination.rename(backup)
    try:
        working_output.rename(destination)
    except Exception:
        if had_destination and backup.exists():
            backup.rename(destination)
        raise
    else:
        if backup.exists():
            try:
                _remove_path(backup)
            except OSError:
                # The completed destination is already active; a stale hidden
                # backup is safer than reporting a false publication failure.
                pass


def stage_site(
    paths: RepositoryPaths,
    selected: list[PaperSource],
    destination: Path,
    features: Iterable[SiteFeature] | None = None,
) -> StageReport:
    """Run the complete publication pipeline and adopt only a complete site."""
    destination = destination.resolve()
    root = paths.root.resolve()
    if destination == root or destination in root.parents:
        raise PaperToolError(
            "stage output must not be the repository or one of its parents"
        )
    destination.parent.mkdir(parents=True, exist_ok=True)

    validate_stage_sources(paths, selected)
    catalog = collect_metadata(selected)
    working_output = Path(
        tempfile.mkdtemp(
            prefix=f".{destination.name}.stage-", dir=destination.parent
        )
    )
    context = StageContext(paths, destination, working_output, catalog)
    selected_features = () if features is None else features
    try:
        generate_static_pages(context)
        copy_public_files(context)
        generate_discovery_files(context)
        generate_additional_features(context, selected_features)
        check_generated_links(context)
        promote_staged_site(working_output, destination)
    except Exception:
        shutil.rmtree(working_output, ignore_errors=True)
        raise
    return StageReport(
        destination=destination,
        paper_count=len(selected),
        feature_results=tuple(context.feature_results),
    )
