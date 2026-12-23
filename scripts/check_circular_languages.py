"""Compare synthetic school notices with the actual upload parser, offline."""
import argparse
import os
import unicodedata

from playwright.sync_api import sync_playwright

from app.circular_extract import extract, review_draft, suggestions

SAMPLES = {
    "Kannada": ("Kannada", "ಕ್ರೀಡಾ ದಿನ\nದಿನಾಂಕ 12/01/2027\nನೀರಿನ ಬಾಟಲಿ ತನ್ನಿ"),
    "Telugu": ("Telugu", "క్రీడా దినోత్సవం\nతేదీ 12/01/2027\nనీటి సీసా తీసుకురండి"),
    "Hindi": ("Devanagari", "खेल दिवस\nदिनांक 12/01/2027\nपानी की बोतल लाएँ"),
}


def normalized(text):
    return " ".join(unicodedata.normalize("NFC", text).split())


def check_model():
    if os.getenv("SCHOOL_CIRCULAR_OLLAMA") != "1":
        raise SystemExit("Enable SCHOOL_CIRCULAR_OLLAMA=1 to check a local model.")
    source = "Sports Day on 12/01/2027. Bring a water bottle. No payment required."
    print("Source", source)
    missing = []
    for language in SAMPLES:
        draft = review_draft(source, language)
        if not draft["translation"]:
            missing.append(language)
            print(language, draft.get("translation_warning", "No model translation returned"))
        else:
            print(draft["translation"])
    if missing:
        raise SystemExit("Missing or rejected drafts for " + ", ".join(missing))
    print("Manual review required. Verify the event, date, water bottle and absence of payment.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", action="store_true", help="Check local model drafts instead of OCR")
    if parser.parse_args().model:
        return check_model()
    failures = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        page = browser.new_page(viewport={"width": 800, "height": 360})
        for language, (font, expected) in SAMPLES.items():
            page.set_content(f"<body style='padding:36px;white-space:pre;font:48px/1.7 Noto Sans {font}'>{expected}</body>")
            actual = extract("notice.png", page.screenshot(), language)
            draft = suggestions(actual)
            checks = {"text": normalized(actual) == normalized(expected),
                      "date": draft["dates"] == ["12/01/2027"],
                      "task": list(map(normalized, draft["tasks"])) == [normalized(expected.splitlines()[-1])]}
            print(language, checks)
            if not all(checks.values()):
                failures.append((language, actual))
        browser.close()
    if failures:
        raise SystemExit(f"OCR review needed for these fictional fixtures: {failures}")


if __name__ == "__main__":
    main()
