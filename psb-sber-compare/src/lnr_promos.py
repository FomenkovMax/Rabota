from html import escape
from datetime import datetime
from pathlib import Path
from tempfile import NamedTemporaryFile
from zoneinfo import ZoneInfo

# Региональная публикация должна прямо называть акцию и территорию участия.
EVIDENCE = {
    ("ПСБ", "https://www.psbank.ru/qpstorage/psb/images/personal/saving/vklad-v-pobedu/usl.pdf"): (
        "Вклад", "https://lug-info.ru/news/psb-zapustil-blagotvoritelnuju-akciju-vklad-v-pobedu-dlja-zhitelej-lnr/"),
    ("ПСБ", "https://www.psbank.ru/qpstorage/psb/images/personal/pensioncards/bonus_k_pens.pdf"): (
        "Перевод пенсии СФР", "https://lug-info.ru/news/v-psb-dlja-pensionerov-lnr-dejstvuet-akcija-bonus-k-pensii/"),
    ("Генбанк", "https://www.genbank.ru/upload/iblock/ee6/t10uxt7m63fekup0t1anl6tcequgtawg/Akciya_pensionery.pdf"): (
        "Перевод пенсии СФР", "https://www.genbank.ru/upload/iblock/ee6/t10uxt7m63fekup0t1anl6tcequgtawg/Akciya_pensionery.pdf"),
}


def export(region, directory):
    groups = {}
    represented = set()
    for promo in region.get("promos", []):
        evidence = EVIDENCE.get((promo.bank, promo.source_url))
        if evidence:
            group, geography = evidence
            groups.setdefault(group, []).append((promo, geography))
            represented.add(promo.bank)
    now = datetime.now(ZoneInfo("Europe/Moscow"))
    parts = ['<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Акции в ЛНР</title>'
             '<style>body{max-width:980px;margin:auto;padding:28px;font:17px/1.5 system-ui;color:#203530;background:#f5f7f5}article{background:white;border-left:4px solid #197052;padding:16px;margin:12px 0}a{color:#00634c}h3{margin:0}small{color:#475951}</style>'
             f'<h1>Подтверждённые акции в ЛНР</h1><p>Отчёт на {now:%d.%m.%Y %H:%M} МСК. Включены предложения с открытым сроком участия и прямым подтверждением территории.</p>']
    for group, entries in groups.items():
        parts.append(f'<h2>{escape(group)}</h2>')
        for promo, geo in entries:
            parts.append(f'<article><h3>{escape(promo.bank)} · {escape(promo.title)}</h3><p>{escape(promo.text)}</p>'
                         f'<a href="{escape(promo.source_url)}">Правила акции</a> · <a href="{escape(geo)}">Подтверждение по ЛНР</a>'
                         f'<br><small>Проверено {escape(promo.checked_at[:10])}</small></article>')
        if len({p.bank for p, _ in entries}) == 1:
            parts.append('<p>Аналоги отсутствуют среди подтверждённых акций других банков в этой подборке.</p>')
        elif group == "Перевод пенсии СФР":
            parts.append('<p>ПСБ начисляет до 4 000 баллов при выполнении условий по выплатам и покупкам. Генбанк начисляет 2 000 баллов после двух зачислений. Для сравнения учитывайте сумму пенсии, историю поступлений и требования к покупкам.</p>')
    missing = sorted(set(region["banks"]) - represented)
    if missing:
        parts.append('<h2>Нет подтверждённых акций на территории ЛНР</h2><p>' + escape(', '.join(missing)) + '</p>')
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / f"Акции_ЛНР_{now:%Y-%m-%d}.html"
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=directory, delete=False) as f:
        f.write("".join(parts) + "</html>")
    Path(f.name).replace(target)
    return target
