"""Selenium flow against a running `infra/dev.py --demo` stack."""
import json
import os
import subprocess
from pathlib import Path

import pytest
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait

ROOT = Path(__file__).resolve().parents[2]
BASE = os.environ.get('MLAA_URL', 'http://127.0.0.1:5173')


@pytest.fixture
def browser():
    name = os.environ.get('SELENIUM_BROWSER', 'chrome')
    if name == 'firefox':
        options = webdriver.FirefoxOptions(); options.add_argument('-headless')
        if os.environ.get('FIREFOX_BINARY'): options.binary_location = os.environ['FIREFOX_BINARY']
        driver = webdriver.Firefox(options=options)
    else:
        options = webdriver.ChromeOptions()
        for arg in ['--headless=new', '--no-sandbox', '--disable-dev-shm-usage']:
            options.add_argument(arg)
        if os.environ.get('CHROME_BINARY'): options.binary_location = os.environ['CHROME_BINARY']
        driver = webdriver.Chrome(options=options)
    driver.set_window_size(1440, 1000)
    yield driver
    driver.quit()


def test_complete_demo(browser):
    d = browser
    wait = WebDriverWait(d, 20)
    def element(testid):
        return d.find_element(By.CSS_SELECTOR, f'[data-testid="{testid}"]')
    def visible(testid):
        return wait.until(EC.visibility_of_element_located((By.CSS_SELECTOR, f'[data-testid="{testid}"]')))
    def click(testid):
        wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, f'[data-testid="{testid}"]'))).click()
    d.get(BASE + '/registry')
    visible('versions-table')
    assert not d.find_elements(By.CSS_SELECTOR, '[data-testid="mock-mode"]')
    sha = subprocess.check_output(['git', '-C', str(ROOT), 'rev-parse', 'HEAD'], text=True).strip()
    element('register-commit-sha').send_keys(sha)
    element('register-artifact-uri').send_keys('artifact:///demo-v1.joblib')
    click('register-submit')
    version = visible('register-success').text.split()[-1]
    click('nav-deployments')
    original = visible('active-version').text
    click('deploy-button-' + version)
    wait.until(lambda _: element('active-version').text == version)
    click('prediction-submit')
    wait.until(lambda _: visible('prediction-version').text == version)
    assert 'Predictions:' in element('prediction-result').text
    Select(element('rollback-select')).select_by_value(original)
    click('rollback-button')
    wait.until(lambda _: element('active-version').text == original)
    click('prediction-submit')
    wait.until(lambda _: visible('prediction-version').text == original)
    click('nav-monitoring')
    visible('metrics-chart')
    wait.until(lambda _: len(d.find_elements(By.CSS_SELECTOR, '[data-testid="metrics-chart"] svg circle')) > 1)
    Select(element('metric-name-select')).select_by_value('latency_ms')
    wait.until(lambda _: d.find_element(By.CSS_SELECTOR, '[data-testid="metrics-chart"] svg').get_attribute('aria-label') == 'latency_ms over time')
    d.find_element(By.CSS_SELECTOR, 'details summary').click()
    element('insights-context').clear()
    element('insights-context').send_keys(json.dumps({'algorithm': 'SVM', 'hyperparameters': {'C': 1.0}, 'errors': ['Expected 5 input features, received 4']}))
    element('insights-question').send_keys('Explain the latest performance metrics')
    click('insights-submit')
    assert 'no OpenAI request was made' in visible('insights-answer').text
    assert original in element('insights-answer').text
    assert 'accuracy' in visible('insights-forecasts').text
    click('nav-board')
    element('new-task-input').send_keys('Selenium integration check')
    click('add-task-button')
    card = wait.until(lambda _: next((e for e in d.find_elements(By.CSS_SELECTOR, '[data-testid^="board-card-"]')
                                      if e.text == 'Selenium integration check'), None))
    card_id = card.get_attribute('data-testid')
    d.execute_script("""
      const data = new DataTransfer();
      arguments[0].dispatchEvent(new DragEvent('dragstart', {bubbles:true, dataTransfer:data}));
      arguments[1].dispatchEvent(new DragEvent('dragover', {bubbles:true, cancelable:true, dataTransfer:data}));
      arguments[1].dispatchEvent(new DragEvent('drop', {bubbles:true, cancelable:true, dataTransfer:data}));
    """, card, element('board-column-training'))
    wait.until(lambda _: element(card_id).find_element(By.XPATH, './ancestor::section').get_attribute('data-testid') == 'board-column-training')
    d.refresh()
    assert visible(card_id).find_element(By.XPATH, './ancestor::section').get_attribute('data-testid') == 'board-column-training'
    for width in [390, 1440]:
        d.set_window_size(width, 1000)
        if os.environ.get('SELENIUM_BROWSER', 'chrome') == 'chrome':
            d.execute_cdp_cmd('Emulation.setDeviceMetricsOverride', {'width': width, 'height': 1000, 'deviceScaleFactor': 1, 'mobile': False})
        for page in ['board', 'registry', 'deployments', 'monitoring']:
            click('nav-' + page)
            wait.until(lambda _: d.execute_script('return document.readyState') == 'complete')
            wait.until(lambda _: d.execute_script('return document.documentElement.scrollWidth <= window.innerWidth + 1'), f'{page} overflows at {width}px')
    output = Path(os.environ.get('MLAA_SCREENSHOT_DIR', str(ROOT/'var/screenshots')))
    output.mkdir(parents=True, exist_ok=True)
    d.save_screenshot(str(output / (os.environ.get('SELENIUM_BROWSER', 'chrome') + '-monitoring.png')))
