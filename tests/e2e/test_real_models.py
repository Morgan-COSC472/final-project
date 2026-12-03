import os

import pytest
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from test_browser import browser


@pytest.mark.skipif(not os.environ.get('MLAA_REAL_URL'), reason='Set MLAA_REAL_URL to a --real stack')
def test_train_compare_deploy_predict(browser):
    d = browser; wait = WebDriverWait(d, 45)
    def visible(name):
        return wait.until(EC.visibility_of_element_located((By.CSS_SELECTOR, f'[data-testid="{name}"]')))
    def click(name):
        wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, f'[data-testid="{name}"]'))).click()
    d.get(os.environ['MLAA_REAL_URL']+'/registry')
    visible('compare-versions')
    wait.until(lambda _: 'SVM' in visible('compare-versions').text and 'XGBoost' in visible('compare-versions').text)
    before = {e.get_attribute('data-testid') for e in d.find_elements(By.CSS_SELECTOR, '[data-testid^="version-row-"]')}
    click('train-algorithm-svm')
    field = visible('train-field-C'); field.clear(); field.send_keys('2')
    click('train-submit'); visible('train-result')
    rows = wait.until(lambda _: [e.get_attribute('data-testid') for e in d.find_elements(By.CSS_SELECTOR, '[data-testid^="version-row-"]') if e.get_attribute('data-testid') not in before])
    version = rows[0].removeprefix('version-row-')
    click('nav-deployments'); click('deploy-button-'+version)
    wait.until(lambda _: visible('active-version').text == version)
    click('prediction-submit'); wait.until(lambda _: visible('prediction-version').text == version)
    age = visible('prediction-field-Age')
    modifier = Keys.COMMAND if 'mac' in d.capabilities.get('platformName', '').lower() else Keys.CONTROL
    age.send_keys(modifier, 'a'); age.send_keys(Keys.BACKSPACE); click('prediction-submit')
    assert 'every field' in visible('prediction-error').text
    age.send_keys('55'); click('prediction-submit'); visible('prediction-result')
    click('nav-monitoring'); visible('metrics-chart')
