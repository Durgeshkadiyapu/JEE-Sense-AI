"""
JEE SENSE AI — MathonGo Paper Crawler & Downloader.
Crawls https://www.mathongo.com/iit-jee/jee-main-previous-year-question-paper
and downloads question paper PDFs directly from Google Drive into data/papers/.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import time
import urllib.request
import urllib.parse
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PAPERS_DIR = PROJECT_ROOT / "data" / "papers"
CATALOG_URL = "https://www.mathongo.com/iit-jee/jee-main-previous-year-question-paper"
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"


def clean_title_to_canonical(title: str, year: str) -> str:
    """Converts a MathonGo title to a clean canonical filename.
    
    Handles multiple formats:
    - 2019+: "22 Jan Shift 1" -> JEEMAIN_2025_01_22_S1.pdf
    - 2012-2018 with date: "(08 Apr)" -> JEEMAIN_2018_04_08.pdf
    - 2012-2018 Online with date: "(15 Apr Shift 1 Online)" -> JEEMAIN_2018_04_15_S1.pdf
    - 2012-2018 Online with date but no shift: "(09 Apr Online)" -> JEEMAIN_2017_04_09_ONLINE.pdf
    - 2012-2018 Offline only: "(Offline)" -> JEEMAIN_2012_OFFLINE.pdf
    - Year only: "JEE Main 2010" -> JEEMAIN_2010.pdf
    """
    months = {
        "jan": "01", "january": "01",
        "feb": "02", "february": "02",
        "mar": "03", "march": "03",
        "apr": "04", "april": "04",
        "may": "05",
        "jun": "06", "june": "06",
        "jul": "07", "july": "07",
        "aug": "08", "august": "08",
        "sep": "09", "september": "09",
        "oct": "10", "october": "10",
        "nov": "11", "november": "11",
        "dec": "12", "december": "12"
    }
    
    t_lower = title.lower()
    
    # Pattern 1: Date + Shift (2019+ format): "22 Jan Shift 1" or "15 Apr Shift 1 Online"
    match = re.search(r'(\d{1,2})\s*([a-z]+).*?shift\s*([12])', t_lower)
    if match:
        day = match.group(1).zfill(2)
        mon_str = match.group(2)
        shift = match.group(3)
        month = months.get(mon_str, "01")
        return f"JEEMAIN_{year}_{month}_{day}_S{shift}.pdf"
    
    # Pattern 2: Date + Online (pre-2019): "(09 Apr Online)"
    match = re.search(r'(\d{1,2})\s+([a-z]+)\s+online', t_lower)
    if match:
        day = match.group(1).zfill(2)
        mon_str = match.group(2)
        month = months.get(mon_str, "01")
        return f"JEEMAIN_{year}_{month}_{day}_ONLINE.pdf"
    
    # Pattern 3: Date only (pre-2019 offline): "(08 Apr)"
    match = re.search(r'\((\d{1,2})\s+([a-z]+)\)', t_lower)
    if match:
        day = match.group(1).zfill(2)
        mon_str = match.group(2)
        month = months.get(mon_str, "01")
        return f"JEEMAIN_{year}_{month}_{day}.pdf"
    
    # Pattern 4: Offline only
    if 'offline' in t_lower:
        return f"JEEMAIN_{year}_OFFLINE.pdf"
    
    # Fallback: year only
    return f"JEEMAIN_{year}.pdf"


def fetch_catalog() -> list[dict]:
    """Fetches and parses the MathonGo PYQ index page."""
    req = urllib.request.Request(CATALOG_URL, headers={'User-Agent': USER_AGENT})
    with urllib.request.urlopen(req, timeout=25) as resp:
        html = resp.read().decode('utf-8', errors='replace')
        
    rows = re.findall(r'<tr[^>]*>(.*?)</tr>', html, re.DOTALL | re.IGNORECASE)
    papers = []
    
    for r in rows:
        if 'links.mathongo.com' in r:
            cols = re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>', r, re.DOTALL | re.IGNORECASE)
            clean_cols = [re.sub(r'<[^>]+>', ' ', c).strip() for c in cols]
            pdf_match = re.search(r'href=["\'](https://links\.mathongo\.com/[^"\']+)["\']', r)
            short_url = pdf_match.group(1) if pdf_match else None
            
            title = clean_cols[1] if len(clean_cols) > 1 else clean_cols[0]
            ym = re.search(r'20\d\d', title)
            year = ym.group(0) if ym else "Unknown"
            
            canonical_name = clean_title_to_canonical(title, year)
            papers.append({
                'year': year,
                'title': title,
                'short_url': short_url,
                'filename': canonical_name
            })
            
    return papers


def download_paper(short_url: str, dest_path: Path) -> bool:
    """Follows the redirect to Google Drive and streams the PDF with retry and confirmation handling."""
    for attempt in range(2):
        try:
            # Step 1: Follow redirect to get Google Drive URL
            req1 = urllib.request.Request(short_url, headers={'User-Agent': USER_AGENT})
            with urllib.request.urlopen(req1, timeout=25) as resp1:
                final_url = resp1.geturl()
                
            file_id_match = re.search(r'/d/([a-zA-Z0-9_-]+)', final_url)
            if not file_id_match:
                print(f"    [WARN] Could not find Google Drive ID in: {final_url}")
                return False
                
            file_id = file_id_match.group(1)
            direct_url = f"https://drive.google.com/uc?export=download&id={file_id}"
            
            # Step 2: Download the binary PDF
            req2 = urllib.request.Request(direct_url, headers={'User-Agent': USER_AGENT})
            with urllib.request.urlopen(req2, timeout=35) as resp2:
                data = resp2.read()
                
                # Check if Google Drive returned a virus scan confirmation page
                if not data.startswith(b'%PDF') and b'confirm=' in data:
                    token_match = re.search(rb'confirm=([0-9A-Za-z_]+)', data)
                    if token_match:
                        confirm_token = token_match.group(1).decode('utf-8')
                        direct_url_confirm = f"https://drive.google.com/uc?export=download&id={file_id}&confirm={confirm_token}"
                        req3 = urllib.request.Request(direct_url_confirm, headers={'User-Agent': USER_AGENT})
                        with urllib.request.urlopen(req3, timeout=35) as resp3:
                            data = resp3.read()
                            
                if not data.startswith(b'%PDF'):
                    print(f"    [WARN] Content did not begin with %PDF header ({len(data)} bytes received)")
                    return False
                    
                dest_path.write_bytes(data)
                return True
        except Exception as e:
            if attempt == 0:
                time.sleep(2)
                continue
            print(f"    [ERROR] Download failed: {e}")
            return False
    return False


def main():
    parser = argparse.ArgumentParser(description="Download MathonGo JEE Main Papers")
    parser.add_argument("--year", type=str, help="Download only a specific year (e.g. 2024)")
    parser.add_argument("--all", action="store_true", help="Download all available papers")
    parser.add_argument("--list", action="store_true", help="List all papers without downloading")
    parser.add_argument("--limit", type=int, default=0, help="Limit number of papers to download")
    args = parser.parse_args()
    
    print("=" * 80)
    print("JEE SENSE AI — MathonGo Paper Crawler & Downloader")
    print("=" * 80)
    print("Fetching MathonGo catalog...")
    papers = fetch_catalog()
    print(f"Total papers found on MathonGo: {len(papers)}\n")
    
    if args.year:
        papers = [p for p in papers if p['year'] == args.year]
        print(f"Filtered for year {args.year}: {len(papers)} papers found.\n")
        
    if args.list:
        for idx, p in enumerate(papers, 1):
            exists = (PAPERS_DIR / p['filename']).exists()
            status = "[ALREADY ON DISK]" if exists else "[NEW]"
            print(f"{idx:>3}. {p['filename']:<30} | {p['year']} | {status} | {p['title']}")
        return
        
    PAPERS_DIR.mkdir(parents=True, exist_ok=True)
    downloaded = 0
    skipped = 0
    failed = 0
    
    to_process = papers[:args.limit] if args.limit > 0 else papers
    
    for idx, p in enumerate(to_process, 1):
        target_file = PAPERS_DIR / p['filename']
        if target_file.exists():
            print(f"[{idx}/{len(to_process)}] SKIPPED (already exists): {p['filename']}")
            skipped += 1
            continue
            
        print(f"[{idx}/{len(to_process)}] Downloading {p['filename']} ...")
        success = download_paper(p['short_url'], target_file)
        if success:
            downloaded += 1
            sz_mb = target_file.stat().st_size / (1024 * 1024)
            print(f"    -> Saved {sz_mb:.2f} MB")
        else:
            failed += 1
            
        time.sleep(0.5)  # respectful delay
        
    print("\n" + "=" * 80)
    print(f"SUMMARY: {downloaded} downloaded, {skipped} skipped, {failed} failed.")
    print("=" * 80)


if __name__ == "__main__":
    main()
