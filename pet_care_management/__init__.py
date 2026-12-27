from odoo.tools.translate import TranslationImporter, get_po_paths

from . import models


def _post_init(env):
    # Managers also rename the records of the OCA module, which would get their
    # old name back when it is updated.
    env["ir.model.data"].search(
        [
            ("module", "=", "animal"),
            ("model", "in", ("animal.species", "animal.breed", "animal.color")),
        ]
    ).noupdate = True
    # Odoo keeps the translations it already has. In a database that already has
    # another language, the records we rename would keep their old name in it.
    importer = TranslationImporter(env.cr, verbose=False)
    for lang, _name in env["res.lang"].get_installed():
        for path in get_po_paths("pet_care_management", lang):
            importer.load_file(path, lang)
    importer.save(force_overwrite=True)
