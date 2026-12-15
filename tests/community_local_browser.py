"""Optional actual-browser smoke. Start the disposable launcher first."""
import argparse
from pathlib import Path
from playwright.sync_api import sync_playwright


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('fixture', type=Path)
    parser.add_argument('--browser')
    args = parser.parse_args()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=args.browser)
        page = browser.new_page(accept_downloads=True, viewport={'width': 390, 'height': 850})
        page.goto('http://127.0.0.1:8766/')
        page.get_by_label('Imagen').set_input_files(args.fixture)
        page.get_by_role('button', name='Escanear').click()
        code = page.get_by_label('Código')
        code.wait_for()
        assert code.input_value() == 'OP05-119'
        code.fill('OP09-119')
        page.get_by_label('Cantidad', exact=True).fill('2')
        page.get_by_role('button', name='Aplicar corrección').click()
        page.get_by_text('Corrección aplicada.').wait_for()
        with page.expect_download() as downloaded:
            page.get_by_role('button', name='Descargar TXT corregido').click()
        assert downloaded.value.path().read_bytes() == b'2xOP09-119\n'
        browser.close()


if __name__ == '__main__':
    main()
