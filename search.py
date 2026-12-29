"""A page for every listed organization and city, one with all of them, and what search engines and language models read:
schema.org data. Everything is in the HTML itself, because most of these readers don't run scripts."""
import re
from datetime import date
from html import escape
from urllib.parse import quote

MONTHS = 'January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'


def clean(text):
    return re.sub(r'[\s\[\]|]+', ' ', text).strip()


def title(r):
    return clean(r['name'] or r['login'])


def path(r):
    """/org/salla or /city/al-ahsa. Only cities have an Arabic name."""
    return f"{'city' if 'ar' in r else 'org'}/{re.sub(r'[^a-z0-9]+', '-', r['login'].lower())}"


def say(day):
    d = date.fromisoformat(day)
    return f'{d.day} {MONTHS[d.month - 1]} {d.year}'


def total(r):
    return f"{r['total']:,} contributions, {r['size']:,} people"


def summary(r, of):
    """One sentence that also makes sense on its own, in search results and in answers of language models."""
    if 'ar' in r:
        return (f"{r['name']} is #{r['rank']} of {of} cities in Saudi Arabia by GitHub contributions: "
                f"{r['total']:,} in the last 365 days, by {r['size']:,} people.")
    return (f"{title(r)} is #{r['rank']} of {of} organizations in Saudi Arabia by GitHub contributions: "
            f"{r['total']:,} in the last 365 days, by {r['size']:,} people.")


def one_page(r, data, badge):
    """The text of the page of one organization or city."""
    is_city = 'ar' in r
    rows = data['cities' if is_city else 'orgs']
    here, first, last = rows.index(r), *(date.fromisoformat(data['meta'][k]) for k in ('first', 'last'))
    link = lambda o: f'<a class="lk" href="{path(o)}.html"><bdi>{escape(title(o))}</bdi></a>'
    figures = [(f"{r['total']:,}", 'contributions in the last 365 days, public and private'), (f"{r['recent'][0]:,}", 'of them in the last 30 days'),
               (f"{r['each']:,}", 'contributions per person'), (f"{r['active'][2]}", 'days of the 365 with at least one contribution')]
    most = max(*r['months'], 1)
    months = ''.join(f'<li><span>{MONTHS[(last.month + i) % 12]}</span><i{" class=peak" if v == most else ""} style="--w:{v / most:.3f}"></i><b class="fig">{v:,}</b></li>' for i, v in enumerate(r['months']))
    note = f'{MONTHS[last.month - 1]} runs to {say(str(last))}.'
    if first.month == last.month and first.year < last.year:  # the 365 days begin in the month they end in
        note = f'{MONTHS[last.month % 12]} includes the days since {say(str(first))}, so the months can add up to slightly more than the 365 days. ' + note
    if is_city:
        orgs = {o['login']: o for o in data['orgs']}
        top = [orgs[t[0]] for t in r.get('top', ()) if t[0] in orgs]
        side = f'<h2>Top organizations</h2><ol class="near">{"".join(f"<li>{link(o)}</li>" for o in top)}</ol>' if top else ''
        picture, second = '', f'<p class="small"><bdi lang="ar">{escape(r["ar"])}</bdi></p>'
    else:
        badges = [(data['badges'][k], k, n) for k, n in r['badges']]
        side = '<h2>Badges</h2><ul class="won">' + ''.join(
            f'<li><img src="{badge.replace("KEY", k)}" alt="" width="48" height="48" loading="lazy"><span><b>{escape(b["name"])}</b>{f" ×{n}" if n > 1 else ""}<br>{escape(b["rule"])}</span></li>'
            for b, k, n in badges) + '</ul>' if badges else ''
        picture = f'<span class="av av-o"><img src="{escape(r["avatar"])}" alt="" width="48" height="48"></span>'
        second = f'<p class="small">@{escape(r["login"])}</p>'
    near = ''.join(f'<li><b class="fig">#{o["rank"]}</b> {link(o)}: {o["total"]:,}</li>' for o in rows[max(0, here - 2):here + 3] if o is not r)
    see = f'index.html#@{r["login"]}' if not is_city else f'index.html#cities?q={quote(r["name"])}'
    return (f'<nav class="small" aria-label="Breadcrumb"><a class="lk" href="index.html">Leaderboard</a> / <a class="lk" href="all.html">All organizations and cities</a></nav>'
            f'<section class="lead"><div class="nm1">{picture}<div><h1><bdi>{escape(title(r))}</bdi></h1>{second}</div></div>'
            f'<p class="lede">{escape(summary(r, len(rows)))}</p><p class="go"><a class="btn btn-solid" href="{see}">See it on the leaderboard</a>'
            + ('' if is_city else f'<a class="btn" href="https://github.com/{r["login"]}" target="_blank" rel="noopener">GitHub profile</a>') + '</p></section>'
            '<ul class="bs4">' + ''.join(f'<li><p class="bn say-fig">{big}</p><p>{what}</p></li>' for big, what in figures) + '</ul>'
            f'<div class="hg"><section><h2>Contributions by month</h2><ol class="mo">{months}</ol><p class="small">{note}</p></section>{f"<section>{side}</section>" if side else ""}</div>'
            f'<section class="lead"><h2>Next to it in the ranking</h2><ul class="near">{near}</ul></section>')


def all_page(data):
    """The text of the page that links to all the others."""
    rows = lambda kind: ''.join(f'<li value="{r["rank"]}"><a class="lk" href="{path(r)}.html"><bdi>{escape(title(r))}</bdi></a>: {total(r)}</li>' for r in data[kind])
    return ('<nav class="small" aria-label="Breadcrumb"><a class="lk" href="index.html">Leaderboard</a></nav>'
            '<section class="lead"><h1>All organizations and cities</h1><p class="lede">Every organization and city in Saudi Arabia on the leaderboard, ranked by GitHub contributions over the last 365 days.</p></section>'
            f'<div class="hg"><section><h2>Organizations</h2><ol class="all">{rows("orgs")}</ol></section><section><h2>Cities</h2><ol class="all">{rows("cities")}</ol></section></div>')


def crumbs(url, *steps):
    return {'@type': 'BreadcrumbList', 'itemListElement': [{'@type': 'ListItem', 'position': i, 'name': name, 'item': url + where} for i, (name, where) in enumerate(steps, 1)]}


def about(r, url, data):
    """What the page of one organization or city says, for search engines (schema.org)."""
    country, here = {'@type': 'Country', 'name': 'Saudi Arabia'}, url + path(r)
    thing = {'@type': 'City', 'name': r['name'], 'alternateName': r['ar'], 'containedInPlace': country} if 'ar' in r else \
        {'@type': 'Organization', 'name': title(r), 'url': f"https://github.com/{r['login']}", 'logo': r['avatar'], 'areaServed': country}
    return [{'@type': 'WebPage', '@id': here, 'url': here, 'name': title(r), 'description': summary(r, len(data['cities' if 'ar' in r else 'orgs'])), 'inLanguage': 'en',
             'dateModified': data['meta']['updated'][:10], 'isPartOf': {'@id': url + '#site'}, 'about': thing}]


def ranking(kind, url, data):
    names = {'orgs': 'Organizations in Saudi Arabia by GitHub contributions', 'cities': 'Cities in Saudi Arabia by GitHub contributions'}
    return {'@type': 'ItemList', '@id': f'{url}all#{kind}', 'name': names[kind], 'numberOfItems': len(data[kind]), 'itemListOrder': 'https://schema.org/ItemListOrderDescending',
            'itemListElement': [{'@type': 'ListItem', 'position': r['rank'], 'name': title(r), 'url': url + path(r)} for r in data[kind]]}


def answers(data):
    """Common questions with today's answers, for llms.txt."""
    orgs, cities = data['orgs'], data['cities']
    first = lambda rows: ', '.join(f"{i}. {title(r)} ({r['total']:,})" for i, r in enumerate(rows[:5], 1))
    got = []
    if orgs:
        each = max(orgs, key=lambda o: o['each'])
        got += [f'Which organization in Saudi Arabia has the most GitHub contributions? {summary(orgs[0], len(orgs))} The first five: {first(orgs)}.',
                f"Which one has the most contributions per person? {title(each)}: {each['each']:,} per person, from {each['size']:,} people."]
    if cities:
        got += [f'Which city in Saudi Arabia has the most GitHub contributions? {summary(cities[0], len(cities))} The first five: {first(cities)}.']
    return got
