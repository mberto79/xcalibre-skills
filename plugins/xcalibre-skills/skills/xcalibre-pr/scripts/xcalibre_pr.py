#!/usr/bin/env python3
"""Cross-platform preflight checks for XCALibre.jl pull requests."""

from __future__ import annotations

import argparse
from collections.abc import Callable
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


def command(arguments: list[str], root: Path, capture: bool = True) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            arguments,
            cwd=root,
            text=True,
            stdout=subprocess.PIPE if capture else None,
            stderr=subprocess.PIPE if capture else None,
            check=False,
        )
    except OSError as error:
        return subprocess.CompletedProcess(arguments, 127, "", str(error))


def git(root: Path, *arguments: str) -> str:
    result = command(["git", *arguments], root)
    if result.returncode != 0:
        message = (result.stderr or result.stdout or "Git command failed").strip()
        raise RuntimeError(message)
    return result.stdout.strip()


def repository_root(path: str) -> Path:
    candidate = Path(path).resolve()
    result = command(["git", "rev-parse", "--show-toplevel"], candidate)
    if result.returncode != 0:
        raise RuntimeError(f"Not a Git repository: {candidate}")
    return Path(result.stdout.strip()).resolve()


def remote_names(root: Path) -> list[str]:
    return [name for name in git(root, "remote").splitlines() if name]


def select_remote(root: Path, requested: str | None) -> str:
    names = remote_names(root)
    if requested:
        if requested not in names:
            raise RuntimeError(f"Git remote not found: {requested}")
        return requested
    if "upstream" in names:
        return "upstream"
    if "origin" in names:
        return "origin"
    raise RuntimeError("No Git remote is configured")


def select_base(root: Path, remote: str, requested: str | None) -> str:
    if requested:
        return requested
    result = command(
        ["git", "symbolic-ref", "--quiet", "--short", f"refs/remotes/{remote}/HEAD"],
        root,
    )
    if result.returncode == 0 and result.stdout.strip().startswith(f"{remote}/"):
        return result.stdout.strip().split("/", 1)[1]
    return "main"


def github_repository(remote_url: str) -> str:
    patterns = (
        r"^https?://github\.com/([^/]+/[^/]+?)(?:\.git)?$",
        r"^git@github\.com:([^/]+/[^/]+?)(?:\.git)?$",
        r"^ssh://git@github\.com/([^/]+/[^/]+?)(?:\.git)?$",
    )
    for pattern in patterns:
        match = re.match(pattern, remote_url.strip())
        if match:
            return match.group(1)
    raise RuntimeError(f"Cannot infer a GitHub repository from remote URL: {remote_url}")


def github_json(
    repository: str, endpoint: str, query: dict[str, str] | None = None
) -> object:
    url = f"https://api.github.com/repos/{repository}" + (f"/{endpoint}" if endpoint else "")
    if query:
        url = f"{url}?{urlencode(query)}"
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "xcalibre-pr-skill",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        with urlopen(Request(url, headers=headers), timeout=20) as response:
            return json.load(response)
    except HTTPError as error:
        raise RuntimeError(f"GitHub API returned HTTP {error.code}") from error
    except URLError as error:
        raise RuntimeError(f"GitHub API request failed: {error.reason}") from error


def predict_number(root: Path, remote: str, repository: str | None) -> tuple[str, int]:
    target = repository or github_repository(git(root, "remote", "get-url", remote))
    entries = github_json(
        target,
        "issues",
        {"state": "all", "sort": "created", "direction": "desc", "per_page": "1"},
    )
    if not isinstance(entries, list):
        raise RuntimeError("Unexpected GitHub API response")
    latest = int(entries[0]["number"]) if entries else 0
    return target, latest + 1


def changed_files(root: Path, base_ref: str) -> list[str]:
    output = git(root, "diff", "--name-only", f"{base_ref}...HEAD")
    return [line for line in output.splitlines() if line]


def added_files(root: Path, base_ref: str) -> list[str]:
    output = git(root, "diff", "--name-only", "--diff-filter=A", f"{base_ref}...HEAD")
    return [line for line in output.splitlines() if line]


def changed_line_numbers(root: Path, base_ref: str, *patterns: str) -> dict[str, set[int]]:
    output = git(root, "diff", "--unified=0", f"{base_ref}...HEAD", "--", *(patterns or ("*.jl",)))
    changed: dict[str, set[int]] = {}
    current: str | None = None
    for line in output.splitlines():
        if line.startswith("+++ b/"):
            current = line[6:]
            changed.setdefault(current, set())
        elif current and line.startswith("@@"):
            match = re.search(r"\+(\d+)(?:,(\d+))?", line)
            if match:
                start = int(match.group(1))
                count = int(match.group(2) or "1")
                changed[current].update(range(start, start + count))
    return changed


def long_changed_comment_blocks(
    root: Path, changed: dict[str, set[int]]
) -> list[tuple[str, int, int, int]]:
    violations = []
    for relative, changed_lines in changed.items():
        path = root / relative
        if not path.is_file():
            continue
        lines = path.read_text(encoding="utf-8").splitlines()
        index = 0
        while index < len(lines):
            if lines[index].lstrip().startswith("#") and not (
                index == 0 and lines[index].startswith("#!")
            ):
                start = index
                last_comment = index
                comment_count = 0
                cursor = index
                while cursor < len(lines):
                    stripped = lines[cursor].strip()
                    if stripped.startswith("#"):
                        last_comment = cursor
                        comment_count += 1
                    elif stripped:
                        break
                    cursor += 1
                line_range = set(range(start + 1, last_comment + 2))
                if comment_count > 3 and changed_lines.intersection(line_range):
                    violations.append((relative, start + 1, last_comment + 1, comment_count))
                index = max(cursor, index + 1)
            else:
                index += 1
    return violations


def added_docstring_locations(root: Path, changed: dict[str, set[int]]) -> list[str]:
    locations = []
    for relative, line_numbers in changed.items():
        path = root / relative
        if not path.is_file():
            continue
        lines = path.read_text(encoding="utf-8").splitlines()
        for line_number in sorted(line_numbers):
            if line_number <= len(lines) and '"""' in lines[line_number - 1]:
                locations.append(f"{relative}:{line_number}")
    return locations


def dependency_names(text: str) -> set[str]:
    names: set[str] = set()
    in_dependencies = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            in_dependencies = stripped in {"[deps]", "[weakdeps]", "[extras]"}
        elif in_dependencies:
            match = re.match(r"([A-Za-z][A-Za-z0-9_]*)\s*=", stripped)
            if match:
                names.add(match.group(1))
    return names


def added_dependencies(root: Path, base_ref: str) -> list[str]:
    project = root / "Project.toml"
    if not project.is_file():
        return []
    current = dependency_names(project.read_text(encoding="utf-8"))
    previous = command(["git", "show", f"{base_ref}:Project.toml"], root)
    base = dependency_names(previous.stdout) if previous.returncode == 0 else set()
    return sorted(current - base)


JULIA_KEYWORDS = {
    "begin", "end", "function", "struct", "mutable", "macro", "module", "return", "if", "else",
    "elseif", "for", "while", "let", "do", "try", "catch", "finally", "where", "const", "local",
    "global", "using", "import", "export", "abstract", "primitive", "type", "quote", "true", "false",
    "nothing", "in", "isa",
}
DEFINITION_PATTERNS = (
    re.compile(r"^\s*(?:@\w+\s+)*function\s+(?:[\w.]+\.)?([A-Za-z_]\w*!?)"),
    re.compile(r"^\s*(?:@\w+\s+)*(?:mutable\s+)?struct\s+([A-Za-z_]\w*)"),
    re.compile(r"^\s*(?:@\w+\s+)*abstract\s+type\s+([A-Za-z_]\w*)"),
    re.compile(r"^\s*macro\s+([A-Za-z_]\w*)"),
    re.compile(r"^\s*(?:@\w+\s+)*(?:[\w.]+\.)?([A-Za-z_]\w*!?)\s*\([^=]*\)\s*(?:where\s+.*)?=(?!=)"),
)
DISPATCH_PATTERN = re.compile(r"\{\s*([A-Z]\w*)\s*\}")
PROPAGATION_STATUSES = {"fixed", "not-affected", "staged"}
ISSUE_REFERENCE = re.compile(r"(?<![\w/&])#(\d+)\b")
MIGRATION_LABEL = "migration"
DEFERRAL_PATTERNS = (
    r"\bnot\s+(?:covered|fixed|changed|handled|addressed|updated|propagated)\s+(?:by|in|here)\b",
    r"\bnot\s+changed\s+here\b",
    r"\blimitations?\b",
    r"\bfollow[- ]?up\b",
    r"\bfuture\s+(?:pr|pull\s+request|work|change)\b",
    r"\bleft\s+(?:for|as)\s+(?:later|future|a\s+separate)\b",
    r"\bseparate\s+(?:pr|pull\s+request)\b",
    r"\bout\s+of\s+scope\b",
    r"\bnot\s+yet\s+(?:supported|fixed|handled|implemented)\b",
    r"\bstill\s+(?:uses|applies|has|lacks)\b",
    r"\bTODO\b",
)


def definition_name(line: str) -> str | None:
    for pattern in DEFINITION_PATTERNS:
        match = pattern.match(line)
        if match and match.group(1) not in JULIA_KEYWORDS:
            return match.group(1)
    return None


def enclosing_definition(lines: list[str], index: int) -> str | None:
    # nearest definition at or above the line whose indentation does not exceed the line's
    indent = len(lines[index]) - len(lines[index].lstrip())
    for cursor in range(index, -1, -1):
        text = lines[cursor]
        if not text.strip():
            continue
        name = definition_name(text)
        if name and len(text) - len(text.lstrip()) <= indent:
            return name
    return None


def changed_symbols(root: Path, base_ref: str) -> dict[str, set[str]]:
    """Functions, types and dispatch types that a source change touches, per changed file."""
    output = git(root, "diff", "--unified=0", f"{base_ref}...HEAD", "--", "src/*.jl", "src/**/*.jl")
    symbols: dict[str, set[str]] = {}
    current: str | None = None
    lines: list[str] = []
    for line in output.splitlines():
        if line.startswith("+++ "):
            current = line[6:] if line.startswith("+++ b/") else None
            path = root / current if current else None
            lines = path.read_text(encoding="utf-8").splitlines() if path and path.is_file() else []
            if current:
                symbols.setdefault(current, set())
        elif current and line.startswith("@@"):
            match = re.search(r"\+(\d+)(?:,(\d+))?", line)
            if match:
                start, count = int(match.group(1)), int(match.group(2) or "1")
                for number in range(start, start + count):
                    if 0 < number <= len(lines):
                        name = enclosing_definition(lines, number - 1)
                        if name:
                            symbols[current].add(name)
        elif current and line[:1] in "+-" and not line.startswith(("+++", "---")):
            text = line[1:]
            if text.lstrip().startswith("#"):
                continue
            name = definition_name(text)
            if name:
                symbols[current].add(name)
            if name or "::" in text or "where" in text:
                symbols[current].update(
                    m for m in DISPATCH_PATTERN.findall(text) if m not in JULIA_KEYWORDS
                )
    return symbols


def reference_sites(root: Path, symbols: set[str]) -> dict[str, set[str]]:
    """Files under src/, test/, docs/ and examples/ that reference any of the symbols."""
    sites: dict[str, set[str]] = {}
    for symbol in sorted(symbols):
        found = command(
            ["git", "grep", "-l", "-w", "-F", symbol, "--", "src", "test", "docs", "examples"], root
        )
        for path in found.stdout.splitlines():
            if path:
                sites.setdefault(path, set()).add(symbol)
    return sites


def sibling_sources(root: Path, files: list[str]) -> set[str]:
    """Other Julia sources next to each changed source file (parallel implementations)."""
    siblings: set[str] = set()
    for relative in files:
        path = Path(relative)
        if path.suffix != ".jl" or not relative.startswith("src/"):
            continue
        folder = root / path.parent
        if folder.is_dir():
            siblings.update(
                str((path.parent / other.name).as_posix())
                for other in folder.iterdir()
                if other.suffix == ".jl" and other.name != path.name
            )
    return siblings


def propagation_rows(path: Path) -> tuple[dict[str, tuple[str, str]], list[str]]:
    """Rows `| path[:line] | fixed, not-affected or staged | reason |` of a propagation manifest."""
    rows: dict[str, tuple[str, str]] = {}
    problems: list[str] = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        cells = [cell.strip().strip("`") for cell in line.strip().strip("|").split("|")]
        if len(cells) < 2 or not line.lstrip().startswith("|") or set(cells[0]) <= set("-: "):
            continue
        if cells[0].lower() in {"site", "file", "path"}:
            continue
        site = cells[0].split(":", 1)[0]
        status = cells[1].lower()
        reason = cells[2] if len(cells) > 2 else ""
        if status not in PROPAGATION_STATUSES:
            problems.append(f"line {number}: {site} has status '{cells[1]}' (only fixed, not-affected or staged)")
        elif status == "not-affected" and len(reason) < 15:
            problems.append(f"line {number}: {site} is not-affected without a reason")
        elif status == "staged" and not ISSUE_REFERENCE.search(reason):
            problems.append(f"line {number}: {site} is staged without a migration issue (#<number>) in its reason")
        rows[site] = (status, reason)
    return rows, problems


def upstream_repository(repository: str) -> str:
    """The parent of a GitHub fork, else the repository itself."""
    if not repository:
        return repository
    try:
        response = github_json(repository, "")
    except RuntimeError:
        return repository
    parent = response.get("parent") if isinstance(response, dict) else None
    return str(parent.get("full_name")) if isinstance(parent, dict) and parent.get("full_name") else repository


def migration_issue_problem(repository: str, number: int, cache: dict[int, str | None]) -> str | None:
    """None when #number is an open issue labelled `migration`, else why it is not."""
    if not repository:
        return f"#{number}: GitHub repository unknown; pass --github-repository"
    if number not in cache:
        try:
            issue = github_json(repository, f"issues/{number}")
        except RuntimeError as error:
            cache[number] = f"#{number}: {error}"
            return cache[number]
        if not isinstance(issue, dict):
            cache[number] = f"#{number}: unexpected GitHub response"
        elif "pull_request" in issue:
            cache[number] = f"#{number} is a pull request, not a migration issue"
        elif issue.get("state") != "open":
            cache[number] = f"#{number} is closed, so its staged exceptions have expired"
        elif MIGRATION_LABEL not in {
            str(label.get("name", "")).lower() for label in issue.get("labels", []) if isinstance(label, dict)
        }:
            cache[number] = f"#{number} is not labelled '{MIGRATION_LABEL}'"
        else:
            cache[number] = None
    return cache[number]


def deferral_hits(text: str, exempt: Callable[[str], bool] | None = None) -> list[str]:
    hits: list[tuple[int, str]] = []
    for pattern in DEFERRAL_PATTERNS:
        for match in re.finditer(pattern, text, flags=re.IGNORECASE):
            line_start = text.rfind("\n", 0, match.start()) + 1
            line_end = text.find("\n", match.end())
            if exempt and exempt(text[line_start:line_end if line_end >= 0 else len(text)]):
                continue
            start = max(0, match.start() - 40)
            hits.append((match.start(), "…" + " ".join(text[start:match.end() + 40].split()) + "…"))
    hits.sort()
    kept: list[str] = []
    last = -100
    for position, snippet in hits:
        if position - last > 40:
            kept.append(snippet)
            last = position
    return kept


def pull_request_description(
    root: Path,
    remote: str,
    repository: str | None,
    number: int | None,
    description_file: str | None,
) -> tuple[str, str, str | None] | None:
    if number is not None:
        target = repository or github_repository(git(root, "remote", "get-url", remote))
        response = github_json(target, f"pulls/{number}")
        if not isinstance(response, dict):
            raise RuntimeError("Unexpected GitHub pull-request response")
        user = response.get("user")
        author = user.get("login") if isinstance(user, dict) else None
        return f"{target}#{number}", str(response.get("body") or "").strip(), str(author or "")
    if description_file:
        path = Path(description_file)
        if not path.is_absolute():
            path = root / path
        if not path.is_file():
            raise RuntimeError(f"PR description file not found: {path}")
        return str(path), path.read_text(encoding="utf-8").strip(), None
    return None


def authenticated_github_user(root: Path) -> str | None:
    response = command(["gh", "api", "user", "--jq", ".login"], root)
    return response.stdout.strip() if response.returncode == 0 and response.stdout.strip() else None


def ai_disclosure(body: str) -> str | None:
    match = re.search(r"(?im)^\s*(?:[-*]\s*)?AI assistance:\s*(\S.*)\s*$", body)
    return match.group(1).strip() if match else None


OPENFOAM_TERMS = (
    re.compile(r"(?i:\bOpen-?FOAM\b)|\bOF-?v?\d{1,4}\b"),
    re.compile(r"\b(?:foam[A-Z]\w*|[a-z]+Foam)\b"),
    re.compile(
        r"\b(?:fvSchemes|fvSolution|fvOptions|fvConstraints|fvModels|controlDict|blockMeshDict|snappyHexMeshDict"
        r"|polyMesh|momentumTransport|physicalProperties|transportProperties|turbulenceProperties"
        r"|nCorrectors|nOuterCorrectors|nNonOrthogonalCorrectors|momentumPredictor|residualControl"
        r"|relaxationFactors|pRefCell|pRefValue|consistent\s+(?:yes|true|on))\b"
    ),
    re.compile(
        r"\b(?:[a-z]\w*WallFunction|zeroGradient|fixedValue|fixedGradient|inletOutlet|noSlip"
        r"|symmetryPlane|totalPressure|pressureInletOutletVelocity)\b"
    ),
    re.compile(r"\b(?:div|laplacian|grad|snGrad|interpolate)\((?:phi|U|p|k|omega|epsilon|nut)\b[^)]*\)"),
    re.compile(r"\bGauss\s+(?:linear|upwind|linearUpwind|limitedLinear|vanLeer|LUST)\b|\bbounded\s+Gauss\b"),
)


def openfoam_terms(body: str) -> list[str]:
    found: list[str] = []
    for pattern in OPENFOAM_TERMS:
        for match in pattern.finditer(body):
            if match.group(0) not in found:
                found.append(match.group(0))
    return found


# Other codes, and phrasing that justifies a change by what another code does rather than by its
# mathematics or measured performance.
EXTERNAL_CODE_TERMS = (
    re.compile(
        r"\b(?:Fluent|STAR-?CCM\+?|CFX|SU2|Code_Saturne|Nek5000|NekRS|PyFR|COMSOL|CONVERGE|Basilisk"
        r"|Gerris|FEniCS|Trixi(?:\.jl)?|WaterLily(?:\.jl)?|Oceananigans(?:\.jl)?|caffa3d|HiFiLES)\b"
    ),
    re.compile(
        r"(?i)\b(?:as (?:done|implemented|used) (?:in|by)|(?:the )?same (?:way|approach) as"
        r"|following (?:the )?(?:implementation|approach) (?:in|of)"
        r"|(?:other|commercial|established|reference|mature) (?:CFD )?(?:codes?|solvers?|packages?|software))\b"
    ),
)


def external_code_terms(body: str) -> list[str]:
    found: list[str] = []
    for pattern in EXTERNAL_CODE_TERMS:
        for match in pattern.finditer(body):
            if match.group(0) not in found:
                found.append(match.group(0))
    return found


# Detail that ties a change to how it was developed rather than to XCALibre.jl itself: named CPU or
# GPU models, cluster and scheduler details, local paths, and benchmark cases absent from the code base.
HARDWARE_TERMS = re.compile(
    r"\b(?:EPYC|Xeon|Ryzen|Threadripper|Opteron|Graviton|Altra|Core\s+i[3579]|Apple\s+M[1-9]"
    r"|[ABHLV]100|H200|A40|MI\d{3}X?|(?:RTX|GTX)\s*\d{3,4}|Tesla\s+[A-Z]\w*)\b"
)
CLUSTER_TERMS = re.compile(
    r"(?i)\b(?:sbatch|srun|squeue|salloc|slurm|qsub|bsub|job\s*(?:id\s*)?\d{5,})\b|--(?:partition|qos)\b"
    r"|\b(?:comp|node|gpu|cn)\d{2,4}\b"
)
PATH_TERMS = re.compile(r"(?:/home/|/Users/|/gpfs\w*/|/scratch/|/tmp/|~/|[A-Za-z]:\\Users\\)[^\s;,)]*")
CASE_NAMES = (
    "motorBike", "pitzDaily", "cavity", "damBreak", "elbow", "airFoil2D", "TJunction", "channel395",
    "periodicHill", "mixerVessel2D", "sloshingTank2D", "bubbleColumn", "windAroundBuildings",
    "turbineSiting", "propeller", "simpleCar", "ahmedBody", "drivAer",
)


def environment_terms(text: str, tracked: str) -> list[str]:
    found: list[str] = []
    for pattern in (HARDWARE_TERMS, CLUSTER_TERMS, PATH_TERMS):
        for match in pattern.finditer(text):
            if match.group(0) not in found:
                found.append(match.group(0))
    for name in CASE_NAMES:
        # a case is fine when the code base ships it (grid, example or test)
        if re.search(rf"(?i)\b{name}\b", text) and name.casefold() not in tracked and name not in found:
            found.append(name)
    return found


def changed_text_hits(
    root: Path, changed: dict[str, set[int]], tracked: str, base_terms: set[str]
) -> list[str]:
    hits = []
    for relative, line_numbers in changed.items():
        path = root / relative
        if not path.is_file():
            continue
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        for number in sorted(line_numbers):
            if number > len(lines):
                continue
            line = lines[number - 1]
            # OpenFOAM names the code base already uses (its mesh reader, writer, grids) are its own
            terms = [t for t in openfoam_terms(line) + external_code_terms(line) if t not in base_terms]
            terms += environment_terms(line, tracked)
            if terms:
                hits.append(f"{relative}:{number} ({', '.join(terms)})")
    return hits


def base_openfoam_terms(root: Path, base_ref: str) -> set[str]:
    listed = command(["git", "grep", "-h", "-I", "-E", "-o", r"[A-Za-z_][A-Za-z0-9_]*", base_ref, "--", "src"], root)
    words = set(listed.stdout.split()) if listed.returncode == 0 else set()
    return {term for term in words if openfoam_terms(term) or external_code_terms(term)}


CHANGELOG_CATEGORIES = ("added", "changed", "fixed", "breaking", "deprecated", "removed")
CHANGELOG_ENTRY = re.compile(r"^[*-]\s+(\w+):\s*\S")


def changelog_entries(root: Path, base_ref: str, directory: str) -> list[tuple[str, int, str]]:
    prefix = directory.rstrip("/") + "/"
    entries = []
    for path in changed_files(root, base_ref):
        if path.startswith(prefix) and path.endswith(".md") and (root / path).is_file():
            for line_number, line in enumerate((root / path).read_text(encoding="utf-8").splitlines(), 1):
                if line.strip():
                    entries.append((path, line_number, line.strip()))
    return entries


def bad_changelog_entry(text: str) -> bool:
    match = CHANGELOG_ENTRY.match(text)
    return match is None or match[1].lower() not in CHANGELOG_CATEGORIES


CHANGELOG_MAX_SENTENCES = 2
CHANGELOG_MAX_WORDS = 30
DESCRIPTION_MAX_WORDS = 200


def word_count(text: str) -> int:
    text = re.sub(r"`[^`]*`", "code", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    return len(re.findall(r"[A-Za-z0-9]\S*", text))


def description_prose(body: str) -> str:
    """Description text under the word limit: without the Mathematics section, code or equation blocks, or the AI line."""
    body = re.sub(r"```.*?```|~~~.*?~~~|\$\$.*?\$\$|\\\[.*?\\\]", " ", body, flags=re.DOTALL)
    kept: list[str] = []
    in_mathematics = False
    for line in body.splitlines():
        stripped = line.strip()
        heading = re.fullmatch(r"#{1,6}\s+(.+)|\*\*([^*]+)\*\*\s*:?", stripped)
        if heading:
            in_mathematics = (heading.group(1) or heading.group(2)).strip().lower().startswith("mathematics")
        if in_mathematics or re.match(r"(?i)(?:[-*]\s*)?AI assistance:", stripped):
            continue
        kept.append(line)
    return "\n".join(kept)


def sentence_count(text: str) -> int:
    text = re.sub(r"^[*+-]\s+", "", text.strip())
    text = re.sub(r"`[^`]*`", "code", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"\[#\d+\]", "", text)
    text = re.sub(r"\b(?:e\.g|i\.e|etc|vs|cf|approx|Fig|Eq)\.", "abbr", text, flags=re.IGNORECASE)
    text = text.strip()
    if not text:
        return 0
    count = len(re.findall(r"[.!?]+(?=\s|$)", text))
    return count if re.search(r"[.!?]$", text) else count + 1


def result(label: str, status: str, detail: str) -> bool:
    print(f"[{status}] {label}: {detail}")
    return status == "PASS"


def print_number(arguments: argparse.Namespace) -> int:
    try:
        root = repository_root(arguments.repository)
        remote = select_remote(root, arguments.remote)
        target, number = predict_number(root, remote, arguments.github_repository)
    except RuntimeError as error:
        print(f"[FAIL] PR number: {error}", file=sys.stderr)
        return 1
    print(f"repository={target}")
    print(f"predicted_number={number}")
    print("provisional=true")
    print("note=GitHub issues and pull requests share one sequence; this number is not reserved.")
    return 0


def preflight(arguments: argparse.Namespace) -> int:
    failures = 0
    reviews = 0
    open_items: list[str] = []
    confirmed = set(arguments.confirm)
    if "all" in confirmed:
        confirmed.update(
            {"theme", "description", "self-contained", "documentation", "example", "docstrings", "dependencies", "propagation-manifest", "grids", "identity", "changelog", "tests"}
        )

    def record(label: str, status: str, detail: str) -> None:
        nonlocal failures, reviews
        result(label, status, detail)
        if status == "FAIL":
            failures += 1
            open_items.append(f"{label}: {detail}")
        elif status in {"REVIEW", "SKIP"}:
            reviews += 1
            open_items.append(f"{label}: {detail}")

    def review(key: str, label: str, detail: str) -> None:
        record(label, "PASS" if key in confirmed else "REVIEW", detail)

    try:
        root = repository_root(arguments.repository)
        remote = select_remote(root, arguments.remote)
        base = select_base(root, remote, arguments.base)
        branch = git(root, "branch", "--show-current")
    except RuntimeError as error:
        print(f"[FAIL] Repository: {error}", file=sys.stderr)
        print("open_items:")
        print(f"  - Repository: {error}")
        print("[REMINDER] Confirm whether the pull request has already been discussed with the development team.")
        return 1

    try:
        target_repository = arguments.github_repository or github_repository(git(root, "remote", "get-url", remote))
    except RuntimeError:
        target_repository = ""
    # migration issues must come from the upstream repository: a fork owner can label issues on their fork
    migration_repository = upstream_repository(target_repository)
    issue_cache: dict[int, str | None] = {}

    if not branch:
        record("Feature branch", "FAIL", "detached HEAD")
    elif branch == base:
        record("Feature branch", "FAIL", f"current branch is the base branch {base}")
    else:
        record("Feature branch", "PASS", branch)

    if not arguments.no_fetch:
        fetched = command(["git", "fetch", "--quiet", remote], root)
        if fetched.returncode != 0:
            detail = (fetched.stderr or fetched.stdout or "fetch failed").strip()
            record("Fetch", "FAIL", detail)
    base_ref = f"{remote}/{base}"
    try:
        behind_text, ahead_text = git(
            root, "rev-list", "--left-right", "--count", f"{base_ref}...HEAD"
        ).split()
        behind, ahead = int(behind_text), int(ahead_text)
        status = "PASS" if behind == 0 else "FAIL"
        record("Base synchronisation", status, f"behind={behind}, ahead={ahead}, base={base_ref}")
    except (RuntimeError, ValueError) as error:
        record("Base synchronisation", "FAIL", str(error))

    tracking = command(
        ["git", "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}"], root
    )
    if tracking.returncode != 0:
        record("Remote branch", "FAIL", "no upstream tracking branch")
    else:
        tracking_ref = tracking.stdout.strip()
        tracking_remote = tracking_ref.split("/", 1)[0]
        if not arguments.no_fetch and tracking_remote != remote:
            fetched = command(["git", "fetch", "--quiet", tracking_remote], root)
            if fetched.returncode != 0:
                detail = (fetched.stderr or fetched.stdout or "fetch failed").strip()
                record("Feature remote fetch", "FAIL", detail)
        try:
            remote_only, local_only = map(
                int,
                git(root, "rev-list", "--left-right", "--count", f"{tracking_ref}...HEAD").split(),
            )
            status = "PASS" if remote_only == 0 and local_only == 0 else "FAIL"
            record(
                "Remote branch",
                status,
                f"remote_only={remote_only}, local_only={local_only}, upstream={tracking_ref}",
            )
        except (RuntimeError, ValueError) as error:
            record("Remote branch", "FAIL", str(error))

    try:
        files = changed_files(root, base_ref)
        new_files = added_files(root, base_ref)
        changed_lines = changed_line_numbers(root, base_ref)
        commits = git(root, "log", "--format=%s", f"{base_ref}..HEAD").splitlines()
        review("theme", "Single theme", "confirm that all listed changes serve one coherent purpose")
        print("  commits:")
        for subject in commits:
            print(f"    - {subject}")
        print("  files:")
        for path in files:
            print(f"    - {path}")
        vault_files = [path for path in files if path == "dev" or path.startswith("dev/")]
        if vault_files:
            record(
                "Development journal",
                "FAIL",
                f"{len(vault_files)} file(s) under dev/ differ from {base_ref}; untrack them with "
                "`git rm -r --cached dev`, commit, and keep dev/ in .git/info/exclude",
            )
        else:
            record("Development journal", "PASS", "no dev/ files in the pull request")
        new_tests = [path for path in new_files if path.startswith("test/") and path.endswith(".jl")]
        if new_tests:
            review(
                "tests",
                "New test files",
                "state in the description why no existing theme file or contract test fits: " + ", ".join(new_tests),
            )
        else:
            record("New test files", "PASS", "none added")
    except RuntimeError as error:
        record("Change inspection", "FAIL", str(error))
        files = []
        new_files = []
        changed_lines = {}

    try:
        tracked_paths = git(root, "ls-files").casefold()
        text_changes = changed_line_numbers(root, base_ref, "*.jl", "*.md")
        hits = changed_text_hits(root, text_changes, tracked_paths, base_openfoam_terms(root, base_ref))
        review(
            "self-contained",
            "Self-contained changes",
            "confirm added source, comments, docstrings, documentation and changelog entries use no OpenFOAM "
            "lingo, justify nothing by what another code does, name no case outside XCALibre.jl, and no "
            "specific machine, cluster or path"
            + (f"; flagged: {'; '.join(hits[:20])}" + (f" (+{len(hits) - 20} more)" if len(hits) > 20 else "") if hits else ""),
        )
    except RuntimeError as error:
        tracked_paths = ""
        record("Self-contained changes", "FAIL", str(error))

    actual_number = arguments.pr_number
    number = actual_number
    if number is None:
        try:
            target, number = predict_number(root, remote, arguments.github_repository)
            record("PR number", "REVIEW", f"predicted #{number} for {target}; not reserved")
        except RuntimeError as error:
            record("PR number", "FAIL", str(error))

    changelog_dir = arguments.changelog_dir
    entries: list[tuple[str, int, str]] = []
    try:
        entries = changelog_entries(root, base_ref, changelog_dir)
        if "CHANGELOG.md" in changed_files(root, base_ref):
            record("Changelog", "FAIL", f"CHANGELOG.md is edited; put entries in {changelog_dir}/<branch-name>.md instead")
    except RuntimeError as error:
        record("Changelog", "FAIL", str(error))
    if not entries:
        review(
            "changelog",
            "Changelog",
            f"no entry in {changelog_dir}/; add one unless users would not notice the change",
        )
    else:
        files_with_entries = sorted({path for path, _, _ in entries})
        for path, line_number, text in entries:
            print(f"  {path}:{line_number}: {text}")
        malformed = [f"{path}:{line_number}" for path, line_number, text in entries if bad_changelog_entry(text)]
        if malformed:
            record(
                "Changelog",
                "FAIL",
                "entries must read `* <category>: text` with category one of "
                + ", ".join(CHANGELOG_CATEGORIES) + ": " + ", ".join(malformed),
            )
        else:
            record("Changelog", "PASS", f"{len(entries)} entry(ies) in " + ", ".join(files_with_entries))
        if len(files_with_entries) > 1:
            record("Changelog", "REVIEW", "use one entry file per pull request: " + ", ".join(files_with_entries))
        long_items = []
        for path, line_number, text in entries:
            body = re.sub(r"^[*-]\s+\w+:\s*", "", text)
            sentences, words = sentence_count(body), word_count(body)
            if sentences > CHANGELOG_MAX_SENTENCES or words > CHANGELOG_MAX_WORDS:
                long_items.append(f"{path}:{line_number} ({sentences} sentences, {words} words)")
        limit = f"{CHANGELOG_MAX_SENTENCES} sentences and {CHANGELOG_MAX_WORDS} words"
        if long_items:
            record(
                "Changelog length",
                "FAIL",
                f"items exceed {limit}; the changelog is a ledger of changes, so state the change and move "
                "details to the pull-request description: " + ", ".join(long_items),
            )
        else:
            record("Changelog length", "PASS", f"every item is within {limit}")

    description_body = ""
    pr_author: str | None = None
    try:
        description = pull_request_description(
            root,
            remote,
            arguments.github_repository,
            actual_number,
            arguments.description_file,
        )
        if description is None:
            record("PR description", "FAIL", "provide --description-file or an assigned --pr-number")
        elif not description[1]:
            record("PR description", "FAIL", f"empty description at {description[0]}")
        else:
            description_body = description[1]
            pr_author = description[2]
            review(
                "description",
                "PR description",
                f"confirm {description[0]} follows the template (Summary, Changes, Mathematics only when the "
                "numerics change, Verification) and has no build history, repetition of the diff or changelog, "
                "or generic claims",
            )
            prose_words = word_count(description_prose(description_body))
            if prose_words > DESCRIPTION_MAX_WORDS:
                record(
                    "PR description length",
                    "FAIL",
                    f"{prose_words} words outside the Mathematics section and code or equation blocks (limit "
                    f"{DESCRIPTION_MAX_WORDS}); cut narrative, history and repetition of the diff or changelog",
                )
            else:
                record("PR description length", "PASS", f"{prose_words} words (limit {DESCRIPTION_MAX_WORDS})")
            terms = openfoam_terms(description_body)
            flagged = f"; possible OpenFOAM terms: {', '.join(terms)}" if terms else ""
            external = external_code_terms(description_body)
            flagged += f"; possible appeal to another code: {', '.join(external)}" if external else ""
            specific = environment_terms(description_body, tracked_paths)
            flagged += f"; possible environment-specific detail: {', '.join(specific)}" if specific else ""
            review(
                "self-contained",
                "Self-contained description",
                "confirm the description uses no OpenFOAM lingo, justifies changes by their mathematics or measured "
                "performance and never by what another code does, cites no case, run or data outside XCALibre.jl, "
                "and describes hardware generically (sockets, cores, NUMA domains, GPU class)" + flagged,
            )
    except RuntimeError as error:
        record("PR description", "FAIL", str(error))

    if not arguments.expected_author:
        record("PR author", "FAIL", "provide the contributor's GitHub login with --expected-author")
    elif actual_number is not None:
        if not pr_author:
            record("PR author", "FAIL", "could not read the pull-request author from GitHub")
        elif pr_author.casefold() == arguments.expected_author.casefold():
            record("PR author", "PASS", f"opened by {pr_author}")
        else:
            record(
                "PR author",
                "FAIL",
                f"opened by {pr_author}; expected the user's account {arguments.expected_author}",
            )
    else:
        authenticated = authenticated_github_user(root)
        if authenticated and authenticated.casefold() == arguments.expected_author.casefold():
            record("GitHub identity", "PASS", f"authenticated as {authenticated}")
        elif authenticated:
            record(
                "GitHub identity",
                "FAIL",
                f"authenticated as {authenticated}; expected {arguments.expected_author}",
            )
        else:
            review(
                "identity",
                "GitHub identity",
                f"confirm the PR will be opened by the user's account {arguments.expected_author}",
            )

    if not arguments.ai_vendor or not arguments.ai_model:
        record("AI disclosure", "FAIL", "provide both --ai-vendor and --ai-model")
    elif not description_body:
        record("AI disclosure", "FAIL", "a PR description is required before disclosure can be checked")
    else:
        disclosure = ai_disclosure(description_body)
        expected = f"AI assistance: {arguments.ai_vendor}, {arguments.ai_model}."
        if (
            disclosure
            and arguments.ai_vendor.casefold() in disclosure.casefold()
            and arguments.ai_model.casefold() in disclosure.casefold()
        ):
            record("AI disclosure", "PASS", expected)
        else:
            record("AI disclosure", "FAIL", f"add this one-line note to the PR description: {expected}")

    if arguments.feature:
        test_paths = [path for path in files if Path(path).parts[0].lower() in {"test", "tests"}]
        documentation_paths = [
            path
            for path in files
            if Path(path).parts[0].lower() in {"doc", "docs"}
            or Path(path).name.lower().startswith("readme")
        ]
        example_paths = [
            path for path in files if Path(path).parts[0].lower() in {"example", "examples"}
        ]
        record("Feature tests", "PASS" if test_paths else "FAIL", ", ".join(test_paths) or "none")
        record(
            "Feature documentation",
            "PASS" if documentation_paths else "FAIL",
            ", ".join(documentation_paths) or "none",
        )
        if documentation_paths:
            review(
                "documentation",
                "Documentation convention",
                "confirm the feature documentation follows the existing project convention",
            )
        record("Minimal example", "PASS" if example_paths else "FAIL", ", ".join(example_paths) or "none")
        if example_paths:
            review(
                "example",
                "Example quality",
                "confirm the example is minimal and uses an existing grid where practical",
            )

        grid_suffixes = {".cgns", ".foam", ".msh", ".obj", ".stl", ".unv", ".vtk", ".vtu"}
        new_grids = [path for path in new_files if Path(path).suffix.lower() in grid_suffixes]
        if new_grids:
            details = []
            for relative in new_grids:
                path = root / relative
                size = path.stat().st_size if path.is_file() else 0
                details.append(f"{relative} ({size} bytes)")
            review(
                "grids",
                "New example grids",
                "confirm each new grid is necessary and very small: " + ", ".join(details),
            )
        else:
            record("New example grids", "PASS", "no new grid files detected")

        code_paths = [path for path in files if Path(path).suffix.lower() == ".jl"]
        if code_paths:
            docstrings = added_docstring_locations(root, changed_lines)
            detail = ", ".join(docstrings) if docstrings else "no added docstring delimiters detected"
            review(
                "docstrings",
                "User API docstrings",
                f"confirm docstrings are limited to user-level API functions; {detail}",
            )

    comment_violations = long_changed_comment_blocks(root, changed_lines)
    if comment_violations:
        detail = ", ".join(
            f"{path}:{start}-{end} ({count} comment lines)"
            for path, start, end, count in comment_violations
        )
        record("Comment length", "FAIL", detail)
    else:
        record("Comment length", "PASS", "no changed comment block exceeds three lines")

    dependencies = added_dependencies(root, base_ref)
    if dependencies:
        review(
            "dependencies",
            "Added dependencies",
            "confirm each dependency and its licence are explicitly listed in the PR description: "
            + ", ".join(dependencies),
        )
    else:
        record("Added dependencies", "PASS", "none")

    source_changes = [path for path in files if path.startswith("src/") and path.endswith(".jl")]
    if confirmed & {"propagation"}:
        print("[NOTE] --confirm propagation is no longer accepted; the propagation gate needs --propagation-file")
    if not source_changes:
        record("Propagation", "PASS", "no source changes under src/")
    else:
        try:
            symbols_by_file = changed_symbols(root, base_ref)
            symbols = set().union(*symbols_by_file.values()) if symbols_by_file else set()
            references = reference_sites(root, symbols)
            siblings = sibling_sources(root, source_changes)
            candidates = (set(references) | siblings) - set(files)
            print("  changed symbols: " + (", ".join(sorted(symbols)) or "none detected"))
            if not arguments.propagation_file:
                record(
                    "Propagation",
                    "FAIL",
                    f"{len(candidates)} candidate site(s) outside the diff; write a propagation manifest and pass "
                    "--propagation-file (rows `| path[:line] | fixed, not-affected or staged | reason |`)",
                )
                for path in sorted(candidates):
                    via = ", ".join(sorted(references.get(path, set()))) or "sibling of a changed source"
                    print(f"    - {path} ({via})")
            else:
                manifest = Path(arguments.propagation_file)
                if not manifest.is_absolute():
                    manifest = root / manifest
                if not manifest.is_file():
                    raise RuntimeError(f"propagation manifest not found: {manifest}")
                if manifest.resolve().is_relative_to(root.resolve()) and str(
                    manifest.resolve().relative_to(root.resolve()).as_posix()
                ) in files:
                    record("Propagation", "FAIL", "the propagation manifest is committed; keep it out of the PR")
                rows, problems = propagation_rows(manifest)
                for site, (status, reason) in rows.items():
                    if status == "staged":
                        issue_problems = [
                            migration_issue_problem(migration_repository, int(n), issue_cache)
                            for n in ISSUE_REFERENCE.findall(reason)
                        ]
                        if all(issue_problems):
                            problems.append(f"{site} is staged but cites no open migration issue: "
                                            + "; ".join(p for p in issue_problems if p))
                missing = sorted(path for path in candidates if path not in rows)
                fixed_elsewhere = sorted(
                    path for path, (status, _) in rows.items() if status == "fixed" and path not in files
                )
                if problems or missing or fixed_elsewhere:
                    detail = []
                    if missing:
                        detail.append(f"{len(missing)} candidate site(s) not in the manifest: " + ", ".join(missing[:25])
                                      + (f" (+{len(missing) - 25} more)" if len(missing) > 25 else ""))
                    if fixed_elsewhere:
                        detail.append("marked fixed but unchanged in the diff: " + ", ".join(fixed_elsewhere))
                    detail.extend(problems)
                    record("Propagation", "FAIL", "; ".join(detail))
                else:
                    review(
                        "propagation-manifest",
                        "Propagation",
                        f"{len(candidates)} candidate site(s) all accounted for in {manifest.name}; confirm each "
                        "not-affected reason holds, that each staged site is a planned exception of its migration issue, and that parallel paths the search cannot see (other solvers, "
                        "equations, backends, distributed and restart paths, docs, examples) are covered",
                    )
        except RuntimeError as error:
            record("Propagation", "FAIL", str(error))

    def cites_migration_issue(line: str) -> bool:
        return any(
            migration_issue_problem(migration_repository, int(n), issue_cache) is None
            for n in ISSUE_REFERENCE.findall(line)
        )

    deferrals = deferral_hits(description_body, cites_migration_issue)
    deferrals += deferral_hits("\n".join(text for _, _, text in entries), cites_migration_issue)
    if deferrals:
        record(
            "Deferred work",
            "FAIL",
            "the description or changelog entries defer affected work instead of propagating it: " + " | ".join(deferrals[:10]),
        )
    else:
        record("Deferred work", "PASS", "no affected work is deferred in the description or changelog entries")

    if arguments.skip_tests:
        record("Package tests", "SKIP", "explicitly skipped")
    else:
        print("[RUN] Package tests: julia --project=. -e 'using Pkg; Pkg.test()'")
        tested = command(
            ["julia", "--project=.", "-e", "using Pkg; Pkg.test()"], root, capture=False
        )
        if tested.returncode == 0:
            record("Package tests", "PASS", "completed successfully")
        else:
            record("Package tests", "FAIL", f"exit code {tested.returncode}")

    print("[REMINDER] Confirm whether the pull request has already been discussed with the development team.")
    if open_items:
        print("open_items:")
        for item in open_items:
            print(f"  - {item}")
    summary = "FAIL" if failures else "REVIEW" if reviews else "PASS"
    print(f"summary={summary} failures={failures} reviews={reviews}")
    return 1 if failures else 2 if reviews else 0


def parser() -> argparse.ArgumentParser:
    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument("--repository", default=".", help="path inside the Git checkout")
    shared.add_argument("--remote", help="base remote; defaults to upstream, then origin")
    shared.add_argument("--github-repository", help="GitHub owner/name when it cannot be inferred")

    root = argparse.ArgumentParser(description=__doc__)
    subcommands = root.add_subparsers(dest="command", required=True)

    number = subcommands.add_parser("next-number", parents=[shared])
    number.set_defaults(handler=print_number)

    check = subcommands.add_parser("preflight", parents=[shared])
    check.add_argument("--base", help="base branch; defaults to the remote default or main")
    check.add_argument("--no-fetch", action="store_true", help="use existing remote-tracking refs")
    check.add_argument("--pr-number", type=int, help="actual assigned pull-request number")
    check.add_argument("--description-file", help="draft PR description relative to the repository")
    check.add_argument("--expected-author", help="GitHub login of the human contributor")
    check.add_argument("--ai-vendor", help="AI vendor disclosed in the PR description")
    check.add_argument("--ai-model", help="AI model disclosed in the PR description")
    check.add_argument("--changelog-dir", default="changelog/unreleased", help="directory of per-PR changelog entry files")
    check.add_argument("--feature", action="store_true", help="require changed tests and documentation")
    check.add_argument(
        "--propagation-file",
        help="propagation manifest listing every candidate site as fixed, not-affected or staged (kept out of the PR)",
    )
    check.add_argument(
        "--confirm",
        action="append",
        default=[],
        choices=("theme", "description", "self-contained", "documentation", "example", "docstrings", "dependencies", "propagation", "propagation-manifest", "grids", "identity", "changelog", "tests", "all"),
        help="record a completed judgement-based review; repeat as needed",
    )
    check.add_argument("--skip-tests", action="store_true", help="skip the local Julia package test")
    check.set_defaults(handler=preflight)
    return root


def main() -> int:
    arguments = parser().parse_args()
    return arguments.handler(arguments)


if __name__ == "__main__":
    raise SystemExit(main())
