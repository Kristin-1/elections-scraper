import sys
from typing import List
import requests
from bs4 import BeautifulSoup

def download_html(url: str) -> str:
    """
    Stáhne HTML obsah z dané URL.
    Pokud nastane chyba, vypíše upozornění a ukončí program.
    """
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        return response.text

    except requests.exceptions.RequestException:
        print("Chyba: Nepodařilo se stáhnout data z dané URL.")
        sys.exit(1)

def parse_municipalities(html: str) -> list[dict]:
    """
    Najde tabulku obcí a vrátí seznam slovníků:
    [
        {"code": "...", "name": "...", "link": "..."},
        ...
    ]
    """
    soup = BeautifulSoup(html, "html.parser")
    table = soup.find("table", {"class": "table"})

    if table is None:
        raise ValueError("Na stránce nebyla nalezena tabulka obcí.")

    rows = table.find_all("tr")
    if len(rows) < 3:
        raise ValueError("Tabulka obcí neobsahuje žádná data.")

    municipalities: list[dict] = []

    for row in rows[2:]:  # přeskočíme hlavičku
        cells = row.find_all("td")
        if len(cells) < 3:
            continue

        code = cells[0].text.strip()
        name = cells[1].text.strip()

        link_tag = cells[0].find("a")
        if not link_tag:
            continue

        link = "https://www.volby.cz/pls/ps2017nss/" + link_tag["href"]

        municipalities.append({
            "code": code,
            "name": name,
            "link": link
        })

    return municipalities

def parse_municipality_detail(html: str) -> dict:
    """
    Z HTML detailu obce vytáhne:
    - registered (voliči v seznamu)
    - envelopes (vydané obálky)
    - valid (platné hlasy)
    - hlasy pro všechny strany
    """
    soup = BeautifulSoup(html, "html.parser")

    tables = soup.find_all("table", {"class": "table"})
    if len(tables) < 2:
        raise ValueError("Detail obce neobsahuje očekávané tabulky.")

    stats_table = tables[0]
    stats_cells = stats_table.find_all("td")

    if len(stats_cells) < 8:
        raise ValueError("Tabulka s počty hlasů má nečekaný formát.")

    def clean(cell):
        return cell.text.strip().replace("\xa0", "")

    registered = clean(stats_cells[3])
    envelopes = clean(stats_cells[4])
    valid = clean(stats_cells[7])

    parties_table = tables[1]
    rows = parties_table.find_all("tr")[2:]

    party_results = {}

    for row in rows:
        cells = row.find_all("td")
        if len(cells) < 3:
            continue

        party_name = cells[1].text.strip()
        votes = clean(cells[2])

        party_results[party_name] = votes

    return {
        "registered": registered,
        "envelopes": envelopes,
        "valid": valid,
        "parties": party_results
    }


def scrape_region(municipalities: list[dict]) -> list[dict]:
    """
    Projde všechny obce v daném celku,
    stáhne jejich detail a vrátí seznam výsledků.
    """
    results = []

    for m in municipalities:
        html = download_html(m["link"])
        detail = parse_municipality_detail(html)

        row = {
            "code": m["code"],
            "name": m["name"],
            "registered": detail["registered"],
            "envelopes": detail["envelopes"],
            "valid": detail["valid"],
        }

        # přidáme všechny strany dynamicky
        for party, votes in detail["parties"].items():
            row[party] = votes

        results.append(row)

    return results

import csv

def save_to_csv(results: list[dict], filename: str) -> None:
    """
    Uloží výsledky do CSV souboru.
    """
    # všechny klíče z první obce = hlavička
    header = list(results[0].keys())

    with open(filename, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=header)
        writer.writeheader()
        writer.writerows(results)


def main() -> None:
    if len(sys.argv) != 3:
        print("Chyba: Program musí být spuštěn se dvěma argumenty:")
        print("1) URL územního celku")
        print("2) název výstupního CSV souboru")
        sys.exit(1)

    url = sys.argv[1]
    output_file = sys.argv[2]

    html = download_html(url)
    municipalities = parse_municipalities(html)

    results = scrape_region(municipalities)

    save_to_csv(results, output_file)
    print(f"Výsledky uloženy do souboru: {output_file}")

if __name__ == "__main__":
    main()
