"""Optional browser smoke tests for the built, self-contained dashboard."""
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
        page=browser.new_page(viewport={'width':width,'height':970},offline=True)
        page.on('pageerror',lambda exc:errors.append(str(exc)))
        page.set_content(Path('output/Preview.html' if preview else 'output/RiskScope.html').read_text(encoding='utf8'))
        for i in range(4):
            page.locator('nav button').nth(i).click(timeout=2500)
            if width in (1440,390,1024):
                page.screenshot(path=Path(tempfile.gettempdir())/f'{width}-{i}.png',full_page=True)
            assert page.evaluate("document.body.scrollWidth<=innerWidth"), (width,i)
            print(width,i,errors)
            if width!=1440: continue
            if i==0:
                assert '9.02%' in page.locator('.num').first.text_content()
                page.locator('#timeline').hover()
                assert page.locator('#tip').is_visible()
                for v in range(6):
                    page.select_option('select',str(v))
                    for j in range(3):
                        page.locator('.segment button').nth(j).click()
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
            assert item.value.path().read_bytes()==Path('output/brief.pdf').read_bytes()
        page.close()
    browser.close()
    assert not errors,errors
