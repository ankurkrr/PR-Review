import pytest
from app.analyzers.static_analyzer import detect_missing_tests

def test_detect_missing_tests_triggered():
    filename = "app/core/logic.py"
    all_files = ["app/core/logic.py", "app/utils/helpers.py"]
    
    issues = detect_missing_tests(filename, all_files)
    assert len(issues) == 1
    assert issues[0]["severity"] == "MEDIUM"
    assert "no accompanying tests were found" in issues[0]["comment"]

def test_detect_missing_tests_passed():
    filename = "app/core/logic.py"
    all_files = ["app/core/logic.py", "tests/test_logic.py"]
    
    issues = detect_missing_tests(filename, all_files)
    assert len(issues) == 0

def test_detect_missing_tests_ignored_for_non_app():
    filename = "docs/readme.md"
    all_files = ["docs/readme.md"]
    
    issues = detect_missing_tests(filename, all_files)
    assert len(issues) == 0
