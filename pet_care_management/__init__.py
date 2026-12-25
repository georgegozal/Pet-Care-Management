from odoo.tools.translate import TranslationImporter, get_po_paths

from . import models


def _post_init(env):
    # Odoo keeps the translations it already has. In a database that already has
    # another language, the records we rename would keep their old name in it.
    importer = TranslationImporter(env.cr, verbose=False)
    for lang, _name in env["res.lang"].get_installed():
        for path in get_po_paths("pet_care_management", lang):
            importer.load_file(path, lang)
    importer.save(force_overwrite=True)
