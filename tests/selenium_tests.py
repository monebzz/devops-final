import os
import re
import time
import pytest
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

BASE_URL = os.getenv("BASE_URL", "http://localhost:30080")
SCREENSHOT_DIR = os.path.join(os.path.dirname(__file__), "screenshots")
os.makedirs(SCREENSHOT_DIR, exist_ok=True)


@pytest.fixture
def driver():
    options = webdriver.ChromeOptions()
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    drv = webdriver.Chrome(options=options)
    drv.implicitly_wait(5)
    yield drv
    drv.quit()


def _parse_visits(text):
    match = re.search(r"(\d+)", text)
    assert match, f"Could not find visit count in: {text}"
    return int(match.group(1))


def test_homepage_loads(driver):
    driver.get(BASE_URL)
    assert "DevOps Final" in driver.title
    title = WebDriverWait(driver, 10).until(
        EC.visibility_of_element_located((By.ID, "title"))
    )
    assert title.is_displayed()
    driver.save_screenshot(os.path.join(SCREENSHOT_DIR, "test_homepage_loads.png"))


def test_frontend_to_backend_api(driver):
    driver.get(BASE_URL)
    WebDriverWait(driver, 15).until(
        EC.text_to_be_present_in_element((By.ID, "api-status"), "Backend OK")
    )
    driver.save_screenshot(
        os.path.join(SCREENSHOT_DIR, "test_frontend_to_backend_api.png")
    )


def test_visits_from_database(driver):
    driver.get(BASE_URL)
    WebDriverWait(driver, 15).until(
        lambda d: re.search(r"\d+", d.find_element(By.ID, "visits").text)
    )
    before = _parse_visits(driver.find_element(By.ID, "visits").text)
    driver.find_element(By.ID, "refresh-btn").click()
    WebDriverWait(driver, 15).until(
        lambda d: _parse_visits(d.find_element(By.ID, "visits").text) > before
    )
    after = _parse_visits(driver.find_element(By.ID, "visits").text)
    assert after > before
    driver.save_screenshot(
        os.path.join(SCREENSHOT_DIR, "test_visits_from_database.png")
    )


def test_guestbook_form(driver):
    driver.get(BASE_URL)
    unique_msg = f"Selenium test message {int(time.time())}"
    msg_input = WebDriverWait(driver, 10).until(
        EC.visibility_of_element_located((By.ID, "msg-input"))
    )
    msg_input.send_keys(unique_msg)
    driver.find_element(By.ID, "send-btn").click()
    WebDriverWait(driver, 15).until(
        EC.text_to_be_present_in_element((By.ID, "msg-list"), unique_msg)
    )
    assert unique_msg in driver.find_element(By.ID, "msg-list").text
    driver.save_screenshot(os.path.join(SCREENSHOT_DIR, "test_guestbook_form.png"))
