from html import escape
from pathlib import Path
from tempfile import NamedTemporaryFile
import re
import json
from urllib.parse import urlsplit
from .psb.parser import Product

CATEGORIES = ("Вклады", "Кредитные карты", "Кредиты", "Ипотека", "Накопительные счета")
PROFILES = {
    "Зарплатный клиент": r"зарплат|заработн",
    "Клиент без зарплаты в банке": r"без зарплат|не зарплат|незарплат|не получа.{0,15}зарплат",
    "Новый клиент": r"новых клиент|новым клиент|новый клиент|впервые|первом открытии",
    "Действующий клиент": r"действующи.{0,3} клиент|повторн|действовавш",
    "Пенсионер": r"пенси",
    "Военнослужащий": r"военн|военнослуж|силов",
}


def export(region, directory, stamp):
    records = {}
    for p, status in region["products"]:
        records[p.bank, p.source_url, p.title] = (p, "Подтверждено для ЛНР", status.source)
    for p, scope in region["reference_rates"]:
        records.setdefault((p.bank, p.source_url, p.title), (p, scope, ""))
    ledger = json.loads(Path(__file__).with_name("brief_tariffs_2026_12_09.json").read_text(encoding="utf-8"))
    def identity(url):
        parts = urlsplit(url)
        return parts.netloc.lower().removeprefix("www."), parts.path.rstrip("/")
    reviews = {identity(r["url"]): r for r in ledger}
    present = {identity(p.source_url) for p, _, _ in records.values()}
    for review in ledger:
        if identity(review["url"]) not in present:
            p = Product(bank=review["bank"], title=review["title"], category=review["category"],
                        source_url=review["url"], collected_at="2026-12-09")
            records[p.bank, p.source_url, p.title] = (p, review["scope"], review["geo"])
    wanted = {p.source_url.rstrip("/") for p, _, _ in records.values() if p.category in CATEGORIES}
    excerpts = {}
    pages = directory.parent / "pages-all"
    for path in pages.glob("*/*.txt"):
        with path.open(encoding="utf-8", errors="replace") as stream:
            url = stream.readline().removeprefix("URL: ").strip().rstrip("/")
            if url not in wanted or url in excerpts:
                continue
            body = stream.read().partition("ТЕКСТ:")[2].replace("\xa0", " ")
        lines = [line.strip() for line in body.splitlines() if line.strip()]
        fragments = []
        for index, line in enumerate(lines):
            if len(line) > 800 or not any(re.search(pattern, line, re.I) for pattern in PROFILES.values()):
                continue
            passage = line
            if index + 1 < len(lines) and re.fullmatch(r"[+−–\d., %]+%", lines[index+1]):
                passage += " — " + lines[index+1]
            if re.search(r"\d[\d,.]*\s*%", passage) and passage not in fragments:
                fragments.append(passage)
        if fragments:
            excerpts[url] = fragments
    options, cards = [], []
    for p, scope, geo in sorted(records.values(), key=lambda row: (row[0].category, row[0].bank, row[0].title)):
        if p.category not in CATEGORIES:
            continue
        def row(label, value):
            return f'<tr><th>{escape(label)}</th><td>{escape(str(value or "В источнике не выделено"))}</td></tr>'
        terms = [(str(k), str(v)) for k,v in (p.terms or {}).items() if v]
        lines = [p.title] + [f"{k}: {v}" for k,v in terms] + [str(p.rate_conditions or "")]
        rates = p.rate_raw or dict(terms).get("Показатель предложения")
        details = row("Годовая ставка по тарифу", rates) + row("ПСК", p.apr_raw) + row("Сумма", p.amount_raw) + row("Срок", p.term_raw)
        if p.rate_min is not None and p.rate_max is not None and p.rate_min < p.rate_max:
            details += row("Диапазон по карточке банка", f"{p.rate_min:g}–{p.rate_max:g}% годовых")
        segments = []
        sentences = [sentence.strip() for line in lines for sentence in re.split(r"\n|(?<=[.!?])\s+", line)]
        for salary in ("Зарплатный клиент", "Клиент без зарплаты в банке"):
            for tenure in ("Новый клиент", "Действующий клиент"):
                matching = []
                for sentence in sentences:
                    if not re.search(PROFILES[salary], sentence, re.I) or not re.search(PROFILES[tenure], sentence, re.I):
                        continue
                    if salary == "Зарплатный клиент" and re.search(PROFILES["Клиент без зарплаты в банке"], sentence, re.I):
                        continue
                    if re.search(r"\d[\d,.]*\s*%", sentence):
                        matching.append(sentence)
                segments.append(row(f"{salary} · {tenure.lower()}", " ".join(dict.fromkeys(matching))
                                    or "Отдельный диапазон для этого сочетания не подтверждён"))
        if p.rate_conditions:
            details += row("Условия ставки", p.rate_conditions)
        for label, pattern in PROFILES.items():
            fragments = [t.strip() for line in lines for t in re.split(r"\n|(?<=[.!?])\s+", line)
                         if re.search(pattern,t,re.I)]
            details += row(label, " ".join(dict.fromkeys(fragments)) or "Отдельные условия для этой группы не подтверждены")
        extra = "".join(row(k,v) for k,v in terms)
        idx = len(cards)
        name = escape(f"{p.category} · {p.bank} · {p.title}")
        options.append(f'<option value="{idx}">{name}</option>')
        link = f' · <a href="{escape(geo)}">Подтверждение территории</a>' if geo else ""
        review = reviews.get(identity(p.source_url))
        reviewed_table = ""
        if review:
            reviewed_table = ("<h2>Проверка условий от 09.12.2026</h2><table>"
                              + "".join(row(label, value) for label, value in review["terms"].items()) + "</table>")
            if "segments" in review:
                labels = [f"{salary} · {tenure.lower()}" for salary in ("Зарплатный клиент", "Клиент без зарплаты в банке")
                          for tenure in ("Новый клиент", "Действующий клиент")]
                segments = [row(label, value) for label, value in zip(labels, review["segments"])]
            if review["geo"]:
                link = f' · <a href="{escape(review["geo"])}">{escape(review["scope"])}</a>'
            for label, url in review.get("links", {}).items():
                link += f' · <a href="{escape(url)}">{escape(label)}</a>'
        passages = excerpts.get(p.source_url.rstrip("/"), [])
        if passages:
            reviewed_table += ("<details><summary>Фрагменты официальной страницы о ставках и клиентах</summary><ul>"
                               + "".join(f"<li>{escape(text)}</li>" for text in passages) + "</ul></details>")
        cards.append(f'<article id="p{idx}"' + (' hidden' if idx else '') + f'><h1>{name}</h1><p>{escape(scope)} · Дата данных {escape(p.collected_at[:10])}</p>'
                     f'{reviewed_table}<table>{details}</table><h2>Зарплата и статус клиента</h2><table>{"".join(segments)}</table><details><summary>Все сохранённые условия</summary><table>{extra}</table></details>'
                     f'<p><a href="{escape(p.source_url)}">Источник банка</a>{link}</p></article>')
    page = ('<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Карточки продуктов</title>'
            '<style>body{max-width:900px;margin:auto;padding:20px;font:16px/1.45 system-ui;color:#183d35}select{width:100%;padding:10px}table{border-collapse:collapse;width:100%}td,th{padding:7px;text-align:left;border-bottom:1px solid #ddd;overflow-wrap:anywhere}th{width:28%}summary,button{cursor:pointer}a{color:#006850}@media print{nav{display:none}body{padding:0}}</style>'
            '<nav><label>Продукт<select onchange="document.querySelectorAll(\'article\').forEach((a,i)=>a.hidden=i!=this.value)">' + ''.join(options) +
            '</select></label><p>Общий диапазон относится к тарифу. Индивидуальные условия приведены при наличии в источнике. Федеральная ставка помечена отдельно.</p><button onclick="print()">Печать выбранной карточки</button></nav>' +
            ''.join(cards) + ('<p>В этом сборе нет карточек.</p>' if not cards else '') + '</html>')
    directory.mkdir(parents=True,exist_ok=True)
    path=directory / f"Карточки_продуктов_{stamp}.html"
    with NamedTemporaryFile(mode="w",encoding="utf-8",dir=directory,delete=False) as f:
        f.write(page)
    Path(f.name).replace(path)
    return path
