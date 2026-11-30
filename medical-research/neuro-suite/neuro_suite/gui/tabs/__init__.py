"""Lazy Sister tab registry and dynamic loader for the Neuro-Suite Workbench."""

from __future__ import annotations

import importlib
from dataclasses import dataclass

from PyQt6.QtWidgets import QWidget

from neuro_suite.builds import SISTERS_BUILD_REGISTRY
from neuro_suite.core.validation import ValidationError
from neuro_suite.gui.tabs.base import BaseSisterTab, PlaceholderSisterTab


@dataclass(frozen=True)
class TabSpec:
    """Metadata mapping one of the 8 Sister builds to its GUI tab class."""

    build_id: int
    slug: str
    sister: str
    coords: tuple[int, int]
    subcommand: str
    aliases: tuple[str, ...]
    module_path: str
    class_name: str
    title: str
    role: str
    privacy_profile: str


_TAB_MODULE_BY_SUBCOMMAND: dict[str, tuple[str, str]] = {
    "trials": ("neuro_suite.gui.tabs.tab_trials", "TrialsTab"),
    "timeline": ("neuro_suite.gui.tabs.tab_timeline", "TimelineTab"),
    "biobert-bench": ("neuro_suite.gui.tabs.tab_biobert", "BiobertTab"),
    "dossier": ("neuro_suite.gui.tabs.tab_dossier", "DossierTab"),
    "clash-audit": ("neuro_suite.gui.tabs.tab_clash", "ClashAuditorTab"),
    "bbb-miner": ("neuro_suite.gui.tabs.tab_bbb", "BbbMinerTab"),
    "mri-diff": ("neuro_suite.gui.tabs.tab_mri", "MriDiffTab"),
    "shield": ("neuro_suite.gui.tabs.tab_shield", "ShieldTab"),
}


def _build_tab_specs() -> tuple[TabSpec, ...]:
    specs: list[TabSpec] = []
    for entry in SISTERS_BUILD_REGISTRY:
        subcmd = str(entry["subcommand"])
        mod_path, cls_name = _TAB_MODULE_BY_SUBCOMMAND[subcmd]
        raw_coords = entry["coords"]
        coords = (int(raw_coords[0]), int(raw_coords[1]))
        specs.append(
            TabSpec(
                build_id=int(entry["build_id"]),
                slug=str(entry["sister"]).lower(),
                sister=str(entry["sister"]),
                coords=coords,
                subcommand=subcmd,
                aliases=tuple(str(a) for a in entry.get("aliases", ())),
                module_path=mod_path,
                class_name=cls_name,
                title=str(entry["title"]),
                role=str(entry["role"]),
                privacy_profile=str(entry["privacy_profile"]),
            )
        )
    return tuple(specs)


TAB_SPECS: tuple[TabSpec, ...] = _build_tab_specs()

_SLUG_LOOKUP: dict[str, str] = {"zoe": "zoe"}
for _spec in TAB_SPECS:
    _SLUG_LOOKUP[_spec.slug] = _spec.slug
    _SLUG_LOOKUP[_spec.subcommand] = _spec.slug
    for _alias in _spec.aliases:
        _SLUG_LOOKUP[_alias] = _spec.slug


def register_tab_specs() -> tuple[TabSpec, ...]:
    """Return the canonical ordered tuple of 8 Sister tab specifications."""
    return TAB_SPECS


def resolve_tab_slug(name: str) -> str:
    """Resolve a Sister slug, CLI subcommand, or alias to its canonical tab slug."""
    if not isinstance(name, str) or not name.strip():
        raise ValidationError("Tab name must not be empty.")
    key = name.strip().lower()
    if key in _SLUG_LOOKUP:
        return _SLUG_LOOKUP[key]
    valid = ", ".join(["zoe"] + [s.slug for s in TAB_SPECS])
    raise ValidationError(f"Unknown tab {name!r}. Valid tabs: {valid}.")


def get_tab_spec(slug_or_subcommand: str) -> TabSpec | None:
    """Return the TabSpec matching a Sister slug, subcommand, or alias."""
    if not isinstance(slug_or_subcommand, str) or not slug_or_subcommand.strip():
        return None
    key = slug_or_subcommand.strip().lower()
    resolved = _SLUG_LOOKUP.get(key)
    if resolved is None or resolved == "zoe":
        return None
    for spec in TAB_SPECS:
        if spec.slug == resolved:
            return spec
    return None


def _is_missing_tab_module(exc: ModuleNotFoundError, module_path: str) -> bool:
    missing = exc.name or ""
    if not missing:
        return True
    return missing == module_path or module_path.startswith(f"{missing}.")


def create_tab(
    slug: str,
    *,
    dry_run_shield: bool = False,
    parent: QWidget | None = None,
) -> BaseSisterTab:
    """Dynamically import and instantiate a Sister tab, falling back to PlaceholderSisterTab."""
    resolved = resolve_tab_slug(slug)
    spec = get_tab_spec(resolved)
    if spec is None:
        raise ValidationError(
            f"Tab {slug!r} does not correspond to one of the 8 Sister build tabs."
        )

    try:
        module = importlib.import_module(spec.module_path)
    except ModuleNotFoundError as exc:
        if _is_missing_tab_module(exc, spec.module_path):
            return PlaceholderSisterTab(
                build_id=spec.build_id,
                sister=spec.sister,
                slug=spec.slug,
                coords=spec.coords,
                subcommand=spec.subcommand,
                title=spec.title,
                role=spec.role,
                privacy_profile=spec.privacy_profile,
                dry_run_shield=dry_run_shield,
                parent=parent,
            )
        raise

    tab_cls = getattr(module, spec.class_name, None)
    if tab_cls is None or not isinstance(tab_cls, type) or not issubclass(tab_cls, BaseSisterTab):
        return PlaceholderSisterTab(
            build_id=spec.build_id,
            sister=spec.sister,
            slug=spec.slug,
            coords=spec.coords,
            subcommand=spec.subcommand,
            title=spec.title,
            role=spec.role,
            privacy_profile=spec.privacy_profile,
            dry_run_shield=dry_run_shield,
            parent=parent,
        )

    return tab_cls(dry_run_shield=dry_run_shield, parent=parent)


__all__ = [
    "TAB_SPECS",
    "TabSpec",
    "create_tab",
    "get_tab_spec",
    "register_tab_specs",
    "resolve_tab_slug",
]
