"""A control inside some part of a page: it reads itself, writes itself and checks the result."""
from abc import ABC, abstractmethod

from selenium.webdriver.chrome.webdriver import WebDriver
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support.ui import WebDriverWait


class Control[V](ABC):
    @abstractmethod
    def read(self, scope: WebElement) -> V: ...

    @abstractmethod
    def write(self, value: V, scope: WebElement, driver: WebDriver, wait: WebDriverWait) -> None: ...

    def set_value(self, value: V, scope: WebElement, driver: WebDriver, wait: WebDriverWait) -> bool:
        """True if the page had to be changed."""
        if self.read(scope) == value:
            return False

        self.write(value, scope, driver, wait)
        self.verify(value, scope)

        return True

    def verify(self, value: V, scope: WebElement) -> None:
        actual = self.read(scope)

        if actual != value:
            raise ValueError(f"{self} holds {actual!r}, expected {value!r}")
