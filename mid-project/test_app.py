from selenium import webdriver
from selenium.webdriver.common.by import By

URL = "http://devops-alb-278770834.us-east-1.elb.amazonaws.com"

driver = webdriver.Chrome()
try:
    driver.get(URL)
    title = driver.find_element(By.ID, "title")
    assert "DevOps Mid Exam" in title.text, "Title not found!"
    print("PASS: title element found ->", title.text)

    hosts = set()
    for _ in range(8):
        driver.refresh()
        hosts.add(driver.find_element(By.ID, "host").text)
    print("Servers that responded:", hosts)

    driver.save_screenshot("selenium_result.png")
    print("TEST COMPLETED SUCCESSFULLY")
finally:
    driver.quit()
