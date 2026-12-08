#!/usr/bin/env python3
"""Refresh Seattle Renting Dashboard with a newly downloaded Zillow CSV of the same ZORI series.

Usage: python3 refresh_data.py /path/to/Zip_zori_uc_sfrcondomfr_sm_month.csv
Uses Python standard library only. Does not download data or scrape Zillow.
"""
import argparse
import csv
import json
import pathlib
import re

METRO='Seattle-Tacoma-Bellevue, WA'
ROOT=pathlib.Path(__file__).resolve().parent


def main(source=None, root=None):
    ap=argparse.ArgumentParser(description='Update local Greater Seattle ZORI subset from the matching Zillow CSV.')
    ap.add_argument('source',type=pathlib.Path)
    if source is None:
        source = ap.parse_args().source
    source = pathlib.Path(source)
    if 'sfrcondomfr' not in source.name.lower():
        ap.error('Expected a matching ZIP-level single-family / condo ZORI series CSV (sfrcondomfr).')
    with source.open(newline='',encoding='utf-8-sig') as f:
        reader=csv.DictReader(f)
        names=reader.fieldnames or []
        required=['RegionID','RegionName','State','City','Metro','CountyName']
        missing=[x for x in required if x not in names]
        if missing:ap.error('Missing required CSV fields: '+', '.join(missing))
        dates=sorted(x for x in names if re.fullmatch(r'20\d{2}-\d{2}-\d{2}',x))
        if not dates:ap.error('Could not find any monthly date columns.')
        items=[]
        for r in reader:
            if r.get('State')!='WA' or r.get('Metro')!=METRO:continue
            z=r.get('RegionName','').strip()
            if not z.isdigit():continue
            values=[]
            for dt in dates:
                raw=(r.get(dt) or '').strip()
                try: v=round(float(raw),2) if raw else None
                except ValueError: v=None
                values.append(v)
            if not any(v is not None for v in values):continue
            items.append({'zip':z.zfill(5), 'city':r.get('City') or '', 'county':(r.get('CountyName') or '').removesuffix(' County'), 'metro':METRO, 'regionId':int(r.get('RegionID') or 0), 'rents':values})
    items.sort(key=lambda r:(r['city'],r['zip']))
    if not items:ap.error('No Greater Seattle ZIP codes with values found.')
    payload={
        'title':'Greater Seattle ZIP-level Zillow Observed Rent Index',
        'metric':'ZORI — single-family residence and condominium rental series (smoothed, monthly)',
        'sourceFile':source.name,
        'sourceUrl':'https://www.zillow.com/research/data/',
        'scope':f'ZIP codes whose Zillow Metro field is {METRO}',
        'dates':dates,
        'locations':items
    }
    if root is None:
        root = ROOT
    out = pathlib.Path(root) / 'data'
    out.mkdir(exist_ok=True)
    txt=json.dumps(payload,separators=(',',':'))
    (out/'zori_seattle.json').write_text(txt,encoding='utf-8')
    (out/'zori_seattle.js').write_text('window.ZORI_DATA = '+txt+';\n',encoding='utf-8')
    print(f'Updated {len(items)} ZIP codes, {len(dates)} monthly periods ({dates[0]} to {dates[-1]}).')
    print('If you also distribute a standalone HTML version, regenerate it from the updated JS data file.')

if __name__=='__main__':main()
