from playwright.sync_api import sync_playwright
import subprocess,sys,time,urllib.request,tempfile
from pathlib import Path
with tempfile.TemporaryDirectory() as temp:
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='msedge',headless=True)
        page=browser.new_page()
        errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.on('console',lambda e:errors.append(e.text) if e.type=='error' else None)
        process=subprocess.Popen([sys.executable,'-I','-m','uvicorn','datasurvive.web:api','--port','8876'],cwd=temp)
        try:
            url='http://127.0.0.1:8876'
            for _ in range(100):
                if process.poll()!=None: raise RuntimeError('server failed')
                try: urllib.request.urlopen(url);break
                except OSError:time.sleep(.25)
            page.goto(url)
            page.get_by_role('button',name='Run demo',exact=True).click()
            page.wait_for_selector('details',timeout=60000)
            page.wait_for_function("document.querySelector('#notice').textContent.startsWith('Completed')",timeout=60000)
            assert page.locator('details').count()==7
            for a in page.locator('nav a').all():a.click()
            page.locator('nav a').nth(6).click()
            page.locator('.issue button').first.click()
            page.locator('details[open]').first.wait_for()
            page.locator('nav a').nth(10).click()
            page.get_by_text('Test connection',exact=True).click()
            page.wait_for_function("document.querySelector('#context pre').textContent.includes('disabled')")
            page.get_by_text('Reports',exact=True).first.click()
            page.get_by_placeholder('Search runs or issues').fill('demo-B')
            assert page.locator('details').count()==1
            page.locator('summary').first.click()
            with page.expect_download() as dl:page.get_by_text('Download JSON').click()
            assert dl.value.suggested_filename=='demo-B.json'
            page.locator('nav a').nth(1).click()
            page.get_by_label('Project name').fill('Mood · smoke')
            p=Path('datasurvive/example')
            import shutil
            files=[]
            for original,name in [('1.json','1.json'),('2.json','2.json'),('B.sql','1-2.sql'),('rename.yml','datasurvive.yml')]:
                dest=Path(temp)/name
                shutil.copy(p/original,dest)
                files.append(str(dest))
            page.locator('input[type=file]').set_input_files(files)
            page.get_by_role('button',name='Import project').click()
            page.get_by_text('Start scan',exact=True).click()
            page.wait_for_selector('details',timeout=60000)
            page.locator('summary').first.click()
            page.get_by_text('Missing records',exact=False).first.wait_for()
            page.locator('nav a').nth(7).click()
            page.get_by_text('Generate and verify fix').click()
            page.wait_for_selector('details',timeout=60000)
            page.locator('summary').first.click()
            page.get_by_text('View SQL diff').click()
            page.get_by_text('Save patch').wait_for()
            page.locator('nav a').nth(4).click()
            page.get_by_text('Run timeline',exact=True).click()
            page.get_by_text('Cancel scan',exact=True).click()
            page.wait_for_function("document.querySelector('#notice').textContent.startsWith('Cancelled')")
            page.get_by_text('Run timeline',exact=True).click()
            page.wait_for_function("document.querySelectorAll('details').length===6",timeout=60000)
            page.locator('nav a').nth(1).click()
            page.get_by_text('Archive',exact=True).click()
            page.locator('nav a').nth(10).click()
            page.get_by_text('Show archived projects').click()
            page.get_by_text('Restore Mood · smoke').click()
            page.wait_for_function("document.querySelector('#scope').options.length===2")
            page.locator('nav a').nth(0).click()
            page.locator('.ring').wait_for()
            page.get_by_role('button',name='Toggle theme').click()
            assert page.locator('html.dark').count()==1
            page.get_by_role('button',name='Toggle theme').click()
            page.set_viewport_size({'width':390,'height':840})
            assert page.evaluate('document.documentElement.scrollWidth<=390')
            for i in range(11):
                page.locator('.mobile-nav').select_option(str(i))
                page.wait_for_function("i=>document.querySelector('h1').textContent===(i?document.querySelectorAll('nav a')[i].textContent:'Migration health')",arg=i)
                assert page.evaluate('document.documentElement.scrollWidth<=390'),i
            assert not errors,errors
            print('Edge PASS')
        finally:
            browser.close()
            process.terminate()
            process.wait()



