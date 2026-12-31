"""Build the merged-PR section of the profile. Print a preview unless --publish is set."""

import argparse
import base64
import json
import os
import re
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from html import escape
from pathlib import Path
from urllib.parse import quote_plus
from urllib.request import Request, urlopen


CONFIG = Path(__file__).resolve().parents[1] / "config" / "contributions.json"
START = "<!-- contributions:start -->"
END = "<!-- contributions:end -->"


def api(path, payload=None):
    request = Request(
        "https://api.github.com/" + path,
        method="GET" if payload is None else "PUT",
        data=None if payload is None else json.dumps(payload).encode(),
        headers={
            "Authorization": "Bearer " + os.environ["GH_TOKEN"],
            "Accept": "application/vnd.github+json",
            "Content-Type": "application/json",
        },
    )
    with urlopen(request, timeout=30) as response:
        return json.load(response)


def merged_prs(username, first, last):
    query = quote_plus(f"author:{username} is:public is:pr is:merged created:{first}..{last}")
    results = {}
    for page in range(1, 11):
        data = api(f"search/issues?sort=created&order=asc&per_page=100&page={page}&q={query}")
        if data["incomplete_results"]:
            break
        # GitHub only exposes the first 1,000 matches for any single search.
        if data["total_count"] > 1000 and first < last:
            mid = first + timedelta(days=(last - first).days // 2)
            return merged_prs(username, first, mid) + merged_prs(
                username, mid + timedelta(days=1), last
            )
        results.update((pr["id"], pr) for pr in data["items"])
        if len(results) == data["total_count"]:
            return list(results.values())
        if len(data["items"]) < 100:
            break
    raise RuntimeError("Incomplete GitHub search, keeping the previous README")


def discover(config):
    username = config["username"]
    owner = username.casefold()
    featured = {repo.casefold(): settings for repo, settings in config["featured_projects"].items()}
    excluded = set(config["excluded_repo_ids"])
    candidates = {}
    for pr in merged_prs(username, date(2008, 1, 1), datetime.now(timezone.utc).date()):
        repo = pr["repository_url"].removeprefix("https://api.github.com/repos/")
        if not re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+", repo):
            raise RuntimeError("Invalid repository path")
        if pr["user"]["login"].casefold() != owner:
            continue
        if config["exclude_own_repositories"] and repo.split("/")[0].casefold() == owner:
            continue
        n = pr["number"]
        merged_at = pr["pull_request"].get("merged_at")
        if not merged_at or pr["html_url"] != f"https://github.com/{repo}/pull/{n}":
            raise RuntimeError("Cannot verify merged PR")
        summaries = featured.get(repo.casefold(), {}).get("summaries", {})
        change = summaries.get(str(n), pr["title"])
        candidates.setdefault(repo, []).append((merged_at, n, change))

    projects = {}
    for repo, prs in candidates.items():
        info = api("repos/" + repo)
        key = repo.casefold()
        if info["full_name"].casefold() != key:
            raise RuntimeError("Repository mismatch")
        if info["private"] or info["visibility"] != "public" or info["id"] in excluded:
            continue
        if config["exclude_own_repositories"] and info["owner"]["login"].casefold() == owner:
            continue
        if key not in featured and info["stargazers_count"] <= config["min_stars_exclusive"]:
            continue
        projects[repo] = {
            "name": featured.get(key, {}).get("name", info["name"]),
            "stars": info["stargazers_count"],
            "id": info["id"],
            "topics": info.get("topics") or [],
            "prs": sorted(prs, reverse=True),
        }
    if not projects:
        raise RuntimeError("No verified merges, keeping the previous README")
    return projects


def assign_icons(projects, config):
    overrides = {repo.casefold(): icon for repo, icon in config["icons"].items()}
    themes = {icon: set(tags) for icon, tags in config["themes"].items()}
    # Reserve visible projects' own artwork before allocating the shared pool.
    chosen = {r: overrides[r.casefold()] for r in projects if r.casefold() in overrides}
    usage = Counter(chosen.values())
    pool = list(themes)
    reserved = set(overrides.values())

    # Give older contributions first choice, independent of stars and search order.
    def first_merge(repo):
        return projects[repo]["prs"][-1][0], projects[repo]["id"]

    for repo in sorted(projects.keys() - chosen.keys(), key=first_merge):
        info = projects[repo]
        tags = set(info["topics"]) | set(re.split(r"[-_./]+", repo.casefold()))
        offset = info["id"] % len(pool)

        # Minimize reuse, then match topics. Use the repo ID to break ties.
        icon = min(
            pool[offset:] + pool[:offset],
            key=lambda name: (usage[name], -len(themes[name] & tags), name in reserved),
        )
        chosen[repo] = icon
        usage[icon] += 1
    return chosen


def pixel(name, width):
    return f'<picture><img src="./assets/pixel/{name}.svg" width="{width}" align="absmiddle" alt="" /></picture>'


def render(projects, config):
    artwork = assign_icons(projects, config)
    total = sum(len(project["prs"]) for project in projects.values())
    username = config["username"]
    print(f"Displaying {total} merged PRs in {len(projects)} public projects")
    order = {
        "stars": lambda r: (-projects[r]["stars"], projects[r]["name"]),
        "name": lambda r: projects[r]["name"].casefold(),
    }[config["sort_by"]]
    lines = [
        START, "",
        '<p align="center">',
        f'  <strong>{total} merged PRs</strong> · {len(projects)} projects · '
        f'<a href="https://github.com/{username}?tab=repositories&amp;type=source">Repositories</a>',
        '</p>', "",
        f'## {pixel("chest", 36)} Open source', "",
        '<table>',
        '  <thead><tr>',
        '    <th align="left" width="210">Project</th>',
        '    <th align="right" width="135">Stars</th>',
        '    <th align="left" width="515">Pull requests &amp; status</th>',
        '  </tr></thead>',
        '  <tbody>',
    ]
    for repo in sorted(projects, key=order):
        url = "https://github.com/" + repo
        project = projects[repo]
        prs = project["prs"]
        count = len(prs)
        label = "PR" if count == 1 else "PRs"
        icon = artwork[repo]
        project_name = escape(project["name"]).replace("CC Switch", "CC&#160;Switch")
        gem = pixel("gem-" + icon, 14)
        gems = " ".join("".join([gem] * min(5, count - i)) for i in range(0, count, 5))
        lines.extend([
            '    <tr>',
            f'      <td valign="middle"><a href="{url}">{pixel(icon, 32)} <strong>{project_name}</strong></a></td>',
            f'      <td valign="middle" align="right">{pixel("star", 18)} <strong>{project["stars"]:,}</strong></td>',
            '      <td valign="middle">',
        ])
        entries = []
        for _, n, change in prs:
            link = f"{url}/pull/{n}"
            text = re.sub(r"`([^`]+)`", r"<code>\1</code>", escape(change))
            entries.append(f'<a href="{link}">#{n}</a> {text}')
        summary = (f'<strong>{count}&#160;{label}</strong> <kbd>{gems}</kbd> &#160;'
                   f'{pixel("merged", 16)}&#160;<strong>Merged</strong><br>{entries[0]}')
        if count == 1:
            lines.append(f'        {summary}')
        else:
            lines.extend(['        <details>', f'          <summary>{summary}</summary>'])
            lines.extend(f'          <div>{entry}</div>' for entry in entries[1:])
            lines.append('        </details>')
        lines.extend(['      </td>', '    </tr>'])
    lines.extend(['  </tbody>', '</table>', '', END])
    return "\n".join(lines)


def replace_section(readme, section):
    if readme.count(START) != 1 or readme.count(END) != 1 or readme.index(END) < readme.index(START):
        raise RuntimeError("Check the contribution markers in README.md")
    return readme.split(START)[0] + section + readme.split(END)[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publish", action="store_true", help="Update the profile README on GitHub")
    args = parser.parse_args()
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    username = config["username"]
    if not re.fullmatch(r"[A-Za-z0-9-]+", username):
        raise ValueError("Invalid GitHub username")
    section = render(discover(config), config)
    if not args.publish:
        print(section)
        return

    endpoint = f"repos/{username}/{username}/contents/README.md"
    file = api(endpoint)
    readme = base64.b64decode(file["content"]).decode()
    updated = replace_section(readme, section)
    if updated == readme:
        print("README is up to date")
        return
    api(endpoint, {
        "message": "docs: refresh contribution stats",
        "content": base64.b64encode(updated.encode()).decode(),
        "sha": file["sha"],
    })


if __name__ == "__main__":
    main()
