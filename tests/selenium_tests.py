import os
import time
import pytest
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

BASE_URL = os.getenv("BASE_URL", "http://localhost:30080")
SCREENSHOT_DIR = os.path.join(os.path.dirname(__file__), "screenshots")
os.makedirs(SCREENSHOT_DIR, exist_ok=True)

RUN_USER = f"user_{int(time.time())}"
RUN_PASS = "TestPass123!"
NOTE_TITLE = f"Selenium Note {int(time.time())}"
NOTE_CONTENT = "Created by automated Selenium test."
SECOND_NOTE_TITLE = f"Pinned Note {int(time.time())}"


@pytest.fixture(scope="module")
def driver():
    options = webdriver.ChromeOptions()
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    drv = webdriver.Chrome(options=options)
    drv.implicitly_wait(5)
    yield drv
    drv.quit()


def _save(driver, name):
    driver.save_screenshot(os.path.join(SCREENSHOT_DIR, f"{name}.png"))


def test_1_homepage_loads(driver):
    driver.get(BASE_URL)
    assert "DevOps Final" in driver.title
    title = WebDriverWait(driver, 10).until(
        EC.visibility_of_element_located((By.ID, "title"))
    )
    assert title.is_displayed()
    _save(driver, "1_homepage_loads")


def test_2_backend_status_ok(driver):
    driver.get(BASE_URL)
    WebDriverWait(driver, 15).until(
        EC.text_to_be_present_in_element((By.ID, "api-status"), "Backend OK")
    )
    _save(driver, "2_backend_status_ok")


def test_3_register_user(driver):
    driver.get(BASE_URL)
    driver.find_element(By.ID, "username").send_keys(RUN_USER)
    driver.find_element(By.ID, "password").send_keys(RUN_PASS)
    driver.find_element(By.ID, "register-btn").click()
    WebDriverWait(driver, 15).until(
        EC.visibility_of_element_located((By.ID, "logout-btn"))
    )
    _save(driver, "3_register_user")


def test_4_login_user(driver):
    driver.find_element(By.ID, "logout-btn").click()
    WebDriverWait(driver, 10).until(
        EC.visibility_of_element_located((By.ID, "login-btn"))
    )
    driver.find_element(By.ID, "username").clear()
    driver.find_element(By.ID, "password").clear()
    driver.find_element(By.ID, "username").send_keys(RUN_USER)
    driver.find_element(By.ID, "password").send_keys(RUN_PASS)
    driver.find_element(By.ID, "login-btn").click()
    WebDriverWait(driver, 15).until(
        EC.visibility_of_element_located((By.ID, "logout-btn"))
    )
    _save(driver, "4_login_user")


def test_5_add_note(driver):
    driver.find_element(By.ID, "note-title").send_keys(NOTE_TITLE)
    driver.find_element(By.ID, "note-content").send_keys(NOTE_CONTENT)
    driver.find_element(By.ID, "add-note-btn").click()
    WebDriverWait(driver, 15).until(
        EC.text_to_be_present_in_element((By.ID, "notes-list"), NOTE_TITLE)
    )
    _save(driver, "5_add_note")


def test_6_search_note(driver):
    search = driver.find_element(By.ID, "search-input")
    search.clear()
    search.send_keys(NOTE_TITLE)
    WebDriverWait(driver, 15).until(
        EC.text_to_be_present_in_element((By.ID, "notes-list"), NOTE_TITLE)
    )
    _save(driver, "6_search_note")


def test_7_delete_note(driver):
    delete_btn = WebDriverWait(driver, 10).until(
        EC.element_to_be_clickable((By.CSS_SELECTOR, "#notes-list .note-item .delete-btn"))
    )
    delete_btn.click()
    WebDriverWait(driver, 15).until(
        lambda d: NOTE_TITLE not in d.find_element(By.ID, "notes-list").text
    )
    driver.find_element(By.ID, "search-input").clear()
    _save(driver, "7_delete_note")


def test_8_pin_note_shown_first(driver):
    driver.find_element(By.ID, "note-title").send_keys("Regular Note")
    driver.find_element(By.ID, "note-content").send_keys("Regular body")
    driver.find_element(By.ID, "add-note-btn").click()
    WebDriverWait(driver, 15).until(
        EC.text_to_be_present_in_element((By.ID, "notes-list"), "Regular Note")
    )

    driver.find_element(By.ID, "note-title").send_keys(SECOND_NOTE_TITLE)
    driver.find_element(By.ID, "note-content").send_keys("Pinned body")
    driver.find_element(By.ID, "add-note-btn").click()
    WebDriverWait(driver, 15).until(
        EC.text_to_be_present_in_element((By.ID, "notes-list"), SECOND_NOTE_TITLE)
    )

    first_pin = WebDriverWait(driver, 10).until(
        EC.element_to_be_clickable((By.CSS_SELECTOR, "#notes-list .note-item .pin-btn"))
    )
    first_pin.click()
    WebDriverWait(driver, 15).until(
        lambda d: SECOND_NOTE_TITLE
        in d.find_element(By.CSS_SELECTOR, "#notes-list .note-item h4").text
    )
    _save(driver, "8_pin_note_shown_first")


def test_9_toggle_theme(driver):
    html = driver.find_element(By.TAG_NAME, "html")
    before = html.get_attribute("data-theme")
    driver.find_element(By.ID, "theme-btn").click()
    after = html.get_attribute("data-theme")
    assert after != before
    _save(driver, "9_toggle_theme")


def test_10_logout_shows_login(driver):
    driver.find_element(By.ID, "logout-btn").click()
    login_btn = WebDriverWait(driver, 10).until(
        EC.visibility_of_element_located((By.ID, "login-btn"))
    )
    assert login_btn.is_displayed()
    _save(driver, "10_logout_shows_login")
