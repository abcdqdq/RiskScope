"""Optional browser smoke tests for the built, self-contained dashboard."""
import csv
import shutil
import sys
preview = "--preview" in sys.argv
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=shutil.which('chromium'))
    errors=[]
    for width in (1440,390,1024,768,350):
        page=browser.new_page(locale='zh-CN',viewport={'width':width,'height':970},offline=True)
        page.on('pageerror',lambda exc:errors.append(str(exc)))
        page.set_content(Path('output/Preview.html' if preview else 'output/RiskScope.html').read_text(encoding='utf8'))
        for i in range(4):
            page.locator('nav button').nth(i).click(timeout=2500)
            if width in (1440,390,1024):
                page.screenshot(path=Path(tempfile.gettempdir())/f'{width}-{i}.png',full_page=True)
            assert page.evaluate("document.body.scrollWidth<=innerWidth"), (width,i)
            print(width,i,errors)
            if width==1440 and preview and i==0:
                page.screenshot(path=Path(tempfile.gettempdir())/'zh-final-0.png',full_page=True)
            if width!=1440: continue
            if i==0:
                assert '9.02%' in page.locator('.num').first.text_content()
                page.locator('#timeline').hover()
                assert page.locator('#tip').is_visible()
                for v in range(6):
                    page.select_option('select',str(v))
                    for j in range(3):
                        page.locator('.segment button').nth(j).click()
                page.select_option('select','0')
                page.locator('.segment button').first.click()
                page.get_by_text('+ 美股基准').click()
                page.get_by_text('尾损',exact=True).click()
                page.get_by_text('研究说明').click()
                page.keyboard.press('Escape')
            elif i==1:
                assert '+5.44' in page.locator('.insight').text_content()
                page.get_by_text('利率上行',exact=True).click()
                assert '+3.78' in page.locator('.insight').text_content()
                page.get_by_text('利率下行',exact=True).click()
                assert '+6.07' in page.locator('.insight').text_content()
            elif i==2:
                page.get_by_text('B 三行业等权',exact=True).click()
                page.get_by_text('高压',exact=True).click()
                assert '36.15%' in page.locator('.strip').first.text_content()
            else:
                assert page.locator('#scatter circle').count()==220
                assert page.locator('tbody tr').count()==80
                page.locator('.segment button').first.click()
                assert page.locator('tbody tr').count()==38
            if preview and i!=3:
                assert not page.get_by_text('导出数据').count()
                continue
            with page.expect_download(timeout=3000) as item:
                page.get_by_text('导出数据').click()
            assert item.value.path().stat().st_size>5000
        if width==1440 and Path('output/brief.pdf').exists():
            with page.expect_download(timeout=3000) as item:
                page.get_by_text('下载简报').click()
            assert item.value.path().read_bytes()==(Path('output')/('brief'+Path(item.value.suggested_filename).suffix)).read_bytes()
        page.locator('#language').click()
        if width==1440:
            page.get_by_text('Methods',exact=True).click()
            assert 'Limitations' in page.locator('#about').inner_text()
            page.keyboard.press('Escape')
        for i in range(4):
            page.locator('nav button').nth(i).click(timeout=3000)
            assert page.evaluate('document.body.scrollWidth <= innerWidth')
            assert page.evaluate('document.documentElement.lang')=='en'
            assert not page.evaluate("document.querySelector('main').innerText.match(/[一-龥]/)")
            if width==1440 and preview:
                page.screenshot(path=Path(tempfile.gettempdir())/f'en-final-{i}.png',full_page=True)
            if width!=1440:
                continue
            if i==0:
                assert '53 dates' in page.locator('.insight').inner_text()
                if preview:
                    page.locator('.segment button').nth(1).click()
                    assert 'mid-month trough' in page.locator('#timeline + .note').inner_text()
                    page.select_option('select','4')
                    assert '−36.90%' in page.locator('.kpi').nth(2).inner_text()
                    page.locator('#language').click()
                    assert '月中谷底' in page.locator('#timeline + .note').inner_text()
                    page.locator('#language').click()
                with page.expect_download(timeout=3000) as item:
                    page.get_by_text('Report',exact=True).click()
                assert item.value.path().read_bytes()==(Path('output')/('research-en'+Path(item.value.suggested_filename).suffix)).read_bytes()
            elif i==3:
                for j,(size,rise,wider) in enumerate([(38,21,33),(80,40,68),(136,69,115)]):
                    page.locator('.title .segment button').nth(j).click()
                    numbers=page.locator('.three .big').all_text_contents()
                    assert numbers[1:]==[f'{rise} / {size}',f'{wider} / {size}']
                    page.get_by_text('Distance',exact=True).click()
                    assert 'distance' in page.locator('#scrollTable').locator('xpath=..').locator('.desc').inner_text()
                    with page.expect_download(timeout=3000) as item:
                        page.get_by_text('Export CSV').click()
                    with item.value.path().open(encoding='utf-8-sig') as f:
                        export=list(csv.DictReader(f))
                    assert len(export)==220
                    matches=[r for r in export if r['matched']=='1']
                    assert len(matches)==size
                    assert sum(float(x['magnitude_change'])>0 for x in matches)==wider
                    assert sum(float(x['gap_change'])>0 for x in matches)==rise
                    page.get_by_text('Signed gap',exact=True).click()
        page.close()
    browser.close()
    assert not errors,errors
