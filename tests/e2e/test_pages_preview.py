"""Exercise the exact static build intended for GitHub Pages."""
import os

import pytest
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from test_browser import browser


@pytest.mark.skipif(not os.environ.get('MLAA_PREVIEW_URL'), reason='Set MLAA_PREVIEW_URL to the static preview build')
def test_static_preview(browser):
    d = browser; wait = WebDriverWait(d, 15)
    d.get(os.environ['MLAA_PREVIEW_URL'])
    def visible(name):
        return wait.until(EC.visibility_of_element_located((By.CSS_SELECTOR, f'[data-testid="{name}"]')))
    def click(name):
        wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, f'[data-testid="{name}"]'))).click()
    assert 'Interactive preview' in visible('mock-mode').text
    click('nav-registry'); visible('versions-table')
    assert not visible('train-submit').is_enabled()
    click('nav-deployments'); visible('active-version')
    assert not d.find_elements(By.CSS_SELECTOR, '[data-testid="prediction-submit"]')
    click('deploy-button-v1'); wait.until(lambda _: visible('active-version').text == 'v1')
    click('rollback-button'); wait.until(lambda _: visible('active-version').text == 'v2')
    click('nav-monitoring'); visible('metrics-chart')
    d.find_element(By.CSS_SELECTOR, '[data-testid="insights-question"]').send_keys('Explain this preview')
    click('insights-submit')
    assert 'no OpenAI request was made' in visible('insights-answer').text
    d.refresh(); visible('metrics-chart')
    assert '#/monitoring' in d.current_url
